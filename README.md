# 📄 PDF Content Extractor with GUI (PyQt5)

A powerful and user-friendly desktop application to **extract text, images, and tables** from PDF documents — including scanned files — using a graphical interface built with **PyQt5**.

---

## ✨ Features

- 📁 **PDF Viewer Interface**: Preview PDF pages with easy navigation (Next/Previous).
- 🧠 **Smart Text Extraction**:
  - Uses PyMuPDF for embedded text.
  - Falls back to Tesseract OCR for scanned documents.
- 🖼️ **Image Detection**: Automatically detects and extracts visual elements using OpenCV.
- 📊 **Table Extraction**: Parses structured tables using Tabula (Java-based).
- 💬 **Live Progress & Status Logs**: See real-time updates during PDF processing.
- 📦 **Download Results**:
  - Text, tables, and image metadata in a JSON file.
  - Extracted images saved as PNGs in a ZIP archive.

---

## 🛠 Tech Stack

| Component     | Technology                        |
|--------------|------------------------------------|
| GUI          | PyQt5                              |
| Text Parsing | PyMuPDF (`fitz`) + Tesseract OCR   |
| Image Processing | OpenCV, PIL                    |
| Table Extraction | Tabula (requires Java)         |
| PDF Rendering | pdf2image (with Poppler)          |

---

## 🚀 Getting Started

### 1. Install Dependencies

Make sure you have **Python 3.8+** and **Java** installed.

Install required Python packages:

```bash
pip install -r requirements.txt
```

Sample `requirements.txt`:
```
PyQt5
pytesseract
opencv-python
numpy
Pillow
PyMuPDF
pdf2image
tabula-py
```

### 2. External Tools

- **Tesseract-OCR**: [Install Guide](https://github.com/tesseract-ocr/tesseract)
- **Poppler**: Required for `pdf2image`  
  Windows users: [Download here](https://github.com/oschwartz10612/poppler-windows)
- **Java**: Required for `tabula-py`

### 3. Run the App

```bash
python main_extractor.py
```

---

## 📂 Output Format

When processing is complete, you can download a ZIP file containing:

```
/extracted_data.json
/images/
    image_1.png
    image_2.png
    ...
```

The `extracted_data.json` contains:
```json
{
  "extracted_text": "...",
  "images": [
    {"filename": "image_1.png", "size": [w, h]},
    ...
  ],
  "tables": [
    {
      "table_id": "table_1",
      "headers": [...],
      "data": [...]
    }
  ]
}
```

---

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first.

---

## 📝 License

This project is open-source and available under the [MIT License](LICENSE).

---

## 🔗 Credits

- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
- [Poppler](https://poppler.freedesktop.org/)
- [Tabula](https://tabula.technology/)
- [PyMuPDF](https://github.com/pymupdf/PyMuPDF)