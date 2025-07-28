import sys
import os
import zipfile
import io
import json
from PyQt5.QtCore import QThread, pyqtSignal, Qt, QRectF, QEvent
from PyQt5.QtGui import QFont, QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (QApplication, QMainWindow, QPushButton, QFileDialog, QTextEdit, 
                             QVBoxLayout, QHBoxLayout, QWidget, QProgressBar, QLabel, QStyleFactory,
                             QSplitter, QGraphicsView, QGraphicsScene, QMessageBox)
import fitz  # PyMuPDF
import cv2
import numpy as np
import pytesseract
from PIL import Image
import tabula
from pdf2image import convert_from_path
import re

POPPLER_PATH = r'C:\poppler-24.07.0\Library\bin'

class PDFProcessingThread(QThread):
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    finished = pyqtSignal(dict)

    def __init__(self, pdf_path):
        super().__init__()
        self.pdf_path = pdf_path
        self.results = {}

    def run(self):
        try:
            tesseract_cmd = self.find_tesseract()
            if tesseract_cmd:
                pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            else:
                self.finished.emit({"error": "Tesseract not found. Please install Tesseract-OCR and update the path."})
                return
            os.environ['PATH'] = POPPLER_PATH + os.pathsep + os.environ['PATH']

            self.status.emit("Extracting text...")
            extracted_text = self.extract_text_from_pdf(self.pdf_path)
            self.status.emit(f"Extracted text length: {len(extracted_text)} characters")
            self.progress.emit(25)

            self.status.emit("Extracting images...")
            doc = fitz.open(self.pdf_path)
            images = [page.get_pixmap().tobytes("png") for page in doc]
            images = [cv2.imdecode(np.frombuffer(img, np.uint8), cv2.IMREAD_COLOR) for img in images]
            extracted_images = self.detect_and_extract_images(images)
            self.status.emit(f"Extracted {len(extracted_images)} images")
            self.progress.emit(50)

            self.status.emit("Extracting tables...")
            tables = self.extract_tables(self.pdf_path)
            self.status.emit(f"Extracted {len(tables)} tables")
            self.progress.emit(75)

            self.status.emit("Post-processing...")
            output = self.post_process(extracted_text, extracted_images, tables)
            self.results = output

            self.progress.emit(100)
            self.finished.emit(self.results)

        except Exception as e:
            self.finished.emit({"error": str(e)})

    def find_tesseract(self):
        common_paths = [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
            r'C:\Users\AHMED ANSARI\AppData\Local\Programs\Tesseract-OCR\tesseract.exe'
        ]
        for path in common_paths:
            if os.path.isfile(path):
                return path
        return None

    def preprocess_image(self, image):
        gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2,2))
        dilate = cv2.dilate(thresh, kernel, iterations=1)
        invert = 255 - dilate
        return Image.fromarray(invert)

    def extract_text_from_pdf(self, pdf_path):
        try:
            doc = fitz.open(pdf_path)
            text = ""
            for page in doc:
                text += page.get_text()
            
            if len(text.strip()) < 100:
                self.status.emit("Using OCR for text extraction...")
                text = self.extract_text_using_ocr(pdf_path)
            
            return text
        except Exception as e:
            self.status.emit(f"Error in text extraction: {str(e)}")
            return ""

    def extract_text_using_ocr(self, pdf_path):
        try:
            self.status.emit(f"Current PATH: {os.environ['PATH']}")
            self.status.emit(f"Poppler path being used: {POPPLER_PATH}")
            self.status.emit(f"Tesseract path being used: {pytesseract.pytesseract.tesseract_cmd}")
            
            images = convert_from_path(pdf_path, poppler_path=POPPLER_PATH)
            
            text = ""
            for image in images:
                preprocessed_image = self.preprocess_image(image)
                
                custom_config = r'--oem 1 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 '
                text += pytesseract.image_to_string(preprocessed_image, config=custom_config)
            
            return text
        except Exception as e:
            self.status.emit(f"Error in OCR process: {str(e)}")
            self.status.emit(f"Python version: {sys.version}")
            return ""

    def detect_and_extract_images(self, images):
        extracted_images = []
        for i, img in enumerate(images):
            gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for j, contour in enumerate(contours):
                if cv2.contourArea(contour) > 1000:
                    x, y, w, h = cv2.boundingRect(contour)
                    roi = img[y:y+h, x:x+w]
                    extracted_images.append({"data": roi, "size": (w, h)})
        
        return extracted_images

    def extract_tables(self, pdf_path):
        try:
            tables = tabula.read_pdf(pdf_path, pages='all', multiple_tables=True)
            return tables
        except Exception as e:
            self.status.emit(f"Error extracting tables: {str(e)}")
            return []

    def format_text(self, text):
        lines = text.split('\n')
        lines = [line for line in lines if line.strip()]
        formatted_text = '\n'.join(lines)
        paragraphs = re.split(r'\n{2,}', formatted_text)
        formatted_paragraphs = [f"    {p.strip()}" for p in paragraphs]
        return '\n\n'.join(formatted_paragraphs)

    def post_process(self, text, extracted_images, tables):
        formatted_text = self.format_text(text)
        output = {
            "text": formatted_text,
            "images": extracted_images,
            "tables": [table.to_dict(orient='records') for table in tables]
        }
        return output

class PDFViewer(QGraphicsView):
    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.current_page = 0
        self.pdf_document = None

    def load_pdf(self, pdf_path):
        self.pdf_document = fitz.open(pdf_path)
        self.show_page(0)

    def show_page(self, page_number):
        if not self.pdf_document:
            return

        self.scene.clear()
        page = self.pdf_document[page_number]
        image = page.get_pixmap()
        img = QImage(image.samples, image.width, image.height, image.stride, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(img)
        self.scene.addPixmap(pixmap)
        self.setSceneRect(QRectF(pixmap.rect()))
        self.current_page = page_number

    def next_page(self):
        if self.pdf_document and self.current_page < len(self.pdf_document) - 1:
            self.show_page(self.current_page + 1)

    def prev_page(self):
        if self.pdf_document and self.current_page > 0:
            self.show_page(self.current_page - 1)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Processor")
        self.setGeometry(100, 100, 1200, 800)
        
        self.setStyleSheet("""
    QMainWindow, QWidget {
        background-color: #AEEEEE;  
        color: #008B8B;              
    }
    QPushButton {
        background-color: #00CED1;   
        color: #FFFFFF;              
        border: 2px solid #008B8B;   
        border-radius: 10px;
        padding: 10px;
        min-width: 120px;
        max-width: 150px;
        height: 40px;
        font-size: 16px;             
        font-weight: bold;
        margin: 5px;
    }
    QPushButton:hover {
        background-color: #008B8B;   
        color: #FFFFFF;
        border-color: #00CED1;       
    }
    QPushButton:disabled {
        background-color: #B0E0E6;   
        border-color: #008B8B;
        color: #FFFFFF;
    }
    QProgressBar {
        border: 3px solid #008B8B;   
        border-radius: 5px;
        text-align: center;
        color: #008B8B;              
        background-color: #E0FFFF;  
    }
    QProgressBar::chunk {
        background-color: #00CED1;    
    }
    QTextEdit, QLabel {
        background-color: #E0FFFF;   
        color: #008B8B;              
        border: 1px solid #008B8B;  
        border-radius: 5px;
        padding: 5px;
    }
    QGraphicsView {
        border: 4px solid #00CED1;  
        border-radius: 10px;
    }
""")

        self.splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(self.splitter)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        file_process_layout = QHBoxLayout()
        self.btn_select = QPushButton("Select PDF")
        self.btn_select.setIcon(QIcon.fromTheme("document-open"))
        self.btn_select.clicked.connect(self.select_pdf)
        self.btn_process = QPushButton("Process PDF")
        self.btn_process.setIcon(QIcon.fromTheme("system-run"))
        self.btn_process.clicked.connect(self.process_pdf)
        file_process_layout.addWidget(self.btn_select)
        file_process_layout.addWidget(self.btn_process)
        left_layout.addLayout(file_process_layout)

        self.file_label = QLabel("No file selected")
        self.file_label.setStyleSheet("color: #A349A4; font-style: italic; margin-right: 10px;")
        left_layout.addWidget(self.file_label)

        progress_layout = QHBoxLayout()
        self.progress_percentage = QLabel("0%")
        self.progress_percentage.setStyleSheet("""
            color: #008B8B;
            font-weight: bold;
            margin-right: 10px;
        """)
        progress_layout.addWidget(self.progress_percentage)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        progress_layout.addWidget(self.progress_bar)
        left_layout.addLayout(progress_layout)

        self.status_display = QTextEdit()
        self.status_display.setReadOnly(True)
        self.status_display.setFont(QFont("Courier", 8))
        left_layout.addWidget(self.status_display)

        self.btn_download = QPushButton("Download")
        self.btn_download.setIcon(QIcon.fromTheme("document-save"))
        self.btn_download.clicked.connect(self.download_results)
        self.btn_download.setEnabled(False)
        left_layout.addWidget(self.btn_download)

        left_layout.addStretch(1) 

        left_widget.setLayout(left_layout)
        self.splitter.addWidget(left_widget)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        self.pdf_viewer = PDFViewer()
        right_layout.addWidget(self.pdf_viewer)
        
        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(10)
        
        self.btn_prev = QPushButton("Previous")
        self.btn_prev.clicked.connect(self.prev_page)
        
        self.btn_next = QPushButton("Next")
        self.btn_next.clicked.connect(self.next_page)
        
        nav_layout.addWidget(self.btn_prev)
        nav_layout.addWidget(self.btn_next)
        right_layout.addLayout(nav_layout)
        
        right_widget.setLayout(right_layout)
        self.splitter.addWidget(right_widget)

        self.splitter.setSizes([400, 800])

        self.pdf_path = None
        self.results = None

        self.setFocusPolicy(Qt.StrongFocus)
        self.setFocus()
        self.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Left:
                self.prev_page()
                return True
            elif event.key() == Qt.Key_Right:
                self.next_page()
                return True
        return super().eventFilter(obj, event)

    def prev_page(self):
        if self.pdf_viewer:
            self.pdf_viewer.prev_page()

    def next_page(self):
        if self.pdf_viewer:
            self.pdf_viewer.next_page()

    def showEvent(self, event):
        self.setFocus()
        super().showEvent(event)

    def show_error(self, message):
        error_box = QMessageBox(self)
        error_box.setIcon(QMessageBox.Critical)
        error_box.setText(message)
        error_box.setWindowTitle("Error")
        error_box.setStyleSheet("""
            QMessageBox {
                background-color: #1A1A2E;
                color: #E94560;
            }
            QPushButton {
                background-color: #0F3460;
                color: #16213E;
                border: 2px solid #E94560;
                border-radius: 5px;
                padding: 5px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E94560;
                color: #16213E;
            }
        """)
        error_box.exec_()

    def show_success(self, message):
        success_box = QMessageBox(self)
        success_box.setIcon(QMessageBox.Information)
        success_box.setText(message)
        success_box.setWindowTitle("Success")
        success_box.setStyleSheet("""
            QMessageBox {
                background-color: #1A1A2E;
                color: #E94560;
            }
            QPushButton {
                background-color: #0F3460;
                color: #16213E;
                border: 2px solid #E94560;
                border-radius: 5px;
                padding: 5px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #E94560;
                color: #16213E;
            }
        """)
        success_box.exec_()
        
    def select_pdf(self):
        file_dialog = QFileDialog()
        self.pdf_path, _ = file_dialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if self.pdf_path:
            self.file_label.setText(os.path.basename(self.pdf_path))
            self.btn_process.setEnabled(True)
            self.pdf_viewer.load_pdf(self.pdf_path)

    def process_pdf(self):
        if not self.pdf_path:
            self.status_display.append("Please select a PDF file first.")
            return

        self.btn_process.setEnabled(False)
        self.btn_download.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_percentage.setText("0%")
        self.status_display.clear()

        self.processing_thread = PDFProcessingThread(self.pdf_path)
        self.processing_thread.progress.connect(self.update_progress)
        self.processing_thread.status.connect(self.update_status)
        self.processing_thread.finished.connect(self.processing_finished)
        self.processing_thread.start()

    def update_progress(self, value):
        self.progress_bar.setValue(value)
        self.progress_percentage.setText(f"{value}%")

    def update_status(self, message):
        self.status_display.append(message)

    def processing_finished(self, results):
        if "error" in results:
            self.show_error(results["error"])
        else:
            self.results = results
            self.status_display.append("Processing complete. You can now download the results.")
        self.btn_process.setEnabled(True)
        self.btn_download.setEnabled(True)

    def download_results(self):
        if not self.results:
            self.status_display.append("No results available for download.")
            return

        save_path, _ = QFileDialog.getSaveFileName(self, "Save Results", "", "Zip Files (*.zip)")
        if save_path:
            if not save_path.endswith('.zip'):
                save_path += '.zip'
            
            with zipfile.ZipFile(save_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Prepare JSON content
                json_output = {
                    "extracted_text": self.format_text(self.results["text"]),
                    "tables": self.format_tables(self.results["tables"]),
                    "images": []
                }

                # Save images
                for i, img_data in enumerate(self.results["images"]):
                    img_array = np.array(img_data["data"], dtype=np.uint8)
                    img = Image.fromarray(img_array)
                    img_byte_arr = io.BytesIO()
                    img.save(img_byte_arr, format='PNG')
                    img_byte_arr = img_byte_arr.getvalue()
                    
                    # Save image to zip
                    image_filename = f"image_{i+1}.png"
                    zipf.writestr(f"images/{image_filename}", img_byte_arr)
                    
                    # Add image info to JSON
                    json_output["images"].append({
                        "filename": image_filename,
                        "size": img_data["size"]
                    })

                # Write JSON file
                zipf.writestr("extracted_data.json", json.dumps(json_output, ensure_ascii=False, indent=4))

            self.show_success(f"Results downloaded as {save_path}")

    def format_text(self, text):
        # Split text into paragraphs
        paragraphs = text.split('\n\n')
        # Remove extra whitespace and add indentation
        formatted_paragraphs = [f"    {p.strip()}" for p in paragraphs if p.strip()]
        return '\n\n'.join(formatted_paragraphs)

    def format_tables(self, tables):
        formatted_tables = []
        for i, table in enumerate(tables):
            formatted_table = {
                "table_id": f"table_{i+1}",
                "headers": table[0] if table else [],
                "data": table[1:] if len(table) > 1 else []
            }
            formatted_tables.append(formatted_table)
        return formatted_tables
    
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create('Fusion'))
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())