"""
Shadow Convert — Universal File Converter
Shadows Company — ADA System
Port: 8106
"""

import io
import uuid
import time
import threading
from pathlib import Path

from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS

app = Flask(__name__, static_folder="static")
CORS(app)

UPLOAD_DIR = Path(__file__).parent / "uploads"
OUTPUT_DIR = Path(__file__).parent / "output"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
AUTO_DELETE_SECONDS = 3600  # 1 hour

ALLOWED_EXTENSIONS = {
    "pdf", "jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff",
    "docx", "txt", "svg",
}

CONVERSIONS = {
    "pdf": ["jpg", "png", "docx", "txt"],
    "jpg": ["pdf", "png", "webp"],
    "jpeg": ["pdf", "png", "webp"],
    "png": ["pdf", "jpg", "webp"],
    "webp": ["pdf", "jpg", "png"],
    "gif": ["pdf", "jpg", "png"],
    "bmp": ["pdf", "jpg", "png"],
    "tiff": ["pdf", "jpg", "png"],
    "docx": ["pdf", "txt"],
    "txt": ["pdf"],
}

DPI_PRESETS = {
    "web": 72,
    "screen": 150,
    "print": 300,
}

SEAL_TEXT = "Shadow Convert — Shadows Company"
SHOP_URL = "https://nakedo.ai/shop/shadow-convert"
GITHUB_URL = "https://github.com/NakedoShadow/ShadowConvert"


def cleanup_old_files():
    """Remove files older than AUTO_DELETE_SECONDS."""
    now = time.time()
    for folder in [UPLOAD_DIR, OUTPUT_DIR]:
        for f in folder.iterdir():
            if f.is_file() and (now - f.stat().st_mtime) > AUTO_DELETE_SECONDS:
                f.unlink(missing_ok=True)
    threading.Timer(300, cleanup_old_files).start()


def get_ext(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


# ── Gutenberg Seal — Sceau de la Reine ──────────────────────────

def generate_qr_code(url, size=120):
    """Generate QR code image for Gutenberg seal."""
    try:
        import qrcode
        qr = qrcode.QRCode(version=1, box_size=4, border=1,
                           error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(url)
        qr.make(fit=True)
        return qr.make_image(fill_color="white", back_color="#0A0A0F").resize((size, size))
    except ImportError:
        return None


def apply_seal_to_image(img_path, seal_enabled=True, source_url=""):
    """Apply Gutenberg seal (QR codes + watermark) to output image.

    Source QR top-left (original source), Nakedo QR bottom-right, text bottom-left.
    """
    if not seal_enabled:
        return
    from PIL import Image, ImageDraw, ImageFont
    img = Image.open(str(img_path))
    draw = ImageDraw.Draw(img)
    w, h = img.size

    # Subtle watermark text bottom-left
    font_size = max(10, w // 60)
    try:
        font = ImageFont.truetype("consola.ttf", font_size)
    except (OSError, IOError):
        font = ImageFont.load_default()

    text = f"◆ {SEAL_TEXT}"
    tx, ty = 12, h - font_size - 12
    # Shadow
    draw.text((tx + 1, ty + 1), text, fill=(0, 0, 0, 120), font=font)
    draw.text((tx, ty), text, fill=(255, 255, 255, 100), font=font)

    qr_size = max(36, min(64, w // 10))

    # Source QR — top-left (irrevocable source identification)
    if source_url and source_url.strip():
        src_qr_img = generate_qr_code(source_url, qr_size)
        if src_qr_img:
            src_qr_img = src_qr_img.convert("RGBA")
            img.paste(src_qr_img, (10, 10),
                      src_qr_img if src_qr_img.mode == "RGBA" else None)

    # Nakedo QR — bottom-right
    qr_img = generate_qr_code(SHOP_URL, qr_size)
    if qr_img:
        qr_img = qr_img.convert("RGBA")
        qr_pos = (w - qr_size - 10, h - qr_size - 10)
        img.paste(qr_img, qr_pos, qr_img if qr_img.mode == "RGBA" else None)

    img.save(str(img_path), quality=90)


def apply_seal_to_pdf(pdf_path, seal_enabled=True, source_url=""):
    """Apply Gutenberg seal watermark to PDF pages.

    Source QR top-left (original source), Nakedo QR bottom-right, text bottom-left.
    """
    if not seal_enabled:
        return
    import fitz
    doc = fitz.open(str(pdf_path))
    for page in doc:
        rect = page.rect
        # Subtle text bottom-left
        text_point = fitz.Point(12, rect.height - 12)
        page.insert_text(text_point, f"◆ {SEAL_TEXT}",
                         fontsize=7, color=(0.5, 0.5, 0.5), fontname="helv")

        # Source QR — top-left (irrevocable source identification)
        if source_url and source_url.strip():
            src_qr_img = generate_qr_code(source_url, 80)
            if src_qr_img:
                src_bytes = io.BytesIO()
                src_qr_img.save(src_bytes, format="PNG")
                src_bytes.seek(0)
                src_rect = fitz.Rect(8, 8, 52, 52)
                page.insert_image(src_rect, stream=src_bytes.read())

        # Nakedo QR — bottom-right
        qr_img = generate_qr_code(SHOP_URL, 80)
        if qr_img:
            qr_bytes = io.BytesIO()
            qr_img.save(qr_bytes, format="PNG")
            qr_bytes.seek(0)
            qr_rect = fitz.Rect(rect.width - 52, rect.height - 52,
                                rect.width - 8, rect.height - 8)
            page.insert_image(qr_rect, stream=qr_bytes.read())
    doc.saveIncr()
    doc.close()


# ── PDF conversions ──────────────────────────────────────────────

def pdf_to_images(pdf_path, output_dir, fmt="jpg", dpi=150):
    """Convert PDF pages to images using PyMuPDF."""
    import fitz
    doc = fitz.open(str(pdf_path))
    paths = []
    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(matrix=matrix)
        ext = "jpeg" if fmt == "jpg" else fmt
        img_name = f"page_{i + 1}.{fmt}"
        img_path = output_dir / img_name
        if fmt == "png":
            pix.save(str(img_path))
        else:
            from PIL import Image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img.save(str(img_path), ext.upper(), quality=90)
        paths.append(img_path)
    doc.close()
    return paths


def pdf_to_text(pdf_path):
    """Extract text from PDF using PyMuPDF."""
    import fitz
    doc = fitz.open(str(pdf_path))
    text = ""
    for page in doc:
        text += page.get_text() + "\n\n"
    doc.close()
    return text.strip()


def pdf_to_docx(pdf_path, output_path):
    """Convert PDF to DOCX — text extraction with formatting."""
    import fitz
    from docx import Document
    doc_pdf = fitz.open(str(pdf_path))
    doc_word = Document()
    for page in doc_pdf:
        blocks = page.get_text("blocks")
        for block in blocks:
            text = block[4].strip()
            if text:
                doc_word.add_paragraph(text)
        doc_word.add_page_break()
    doc_pdf.close()
    doc_word.save(str(output_path))
    return output_path


# ── Image conversions ────────────────────────────────────────────

def image_to_image(input_path, output_path, target_fmt):
    """Convert between image formats using Pillow."""
    from PIL import Image
    img = Image.open(str(input_path))
    if img.mode == "RGBA" and target_fmt in ("jpg", "jpeg"):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        img = bg
    elif img.mode != "RGB" and target_fmt in ("jpg", "jpeg"):
        img = img.convert("RGB")
    save_fmt = "JPEG" if target_fmt in ("jpg", "jpeg") else target_fmt.upper()
    img.save(str(output_path), save_fmt, quality=90)
    return output_path


def images_to_pdf(input_path, output_path):
    """Convert image to PDF using Pillow."""
    from PIL import Image
    img = Image.open(str(input_path))
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        img = bg
    elif img.mode != "RGB":
        img = img.convert("RGB")
    img.save(str(output_path), "PDF", resolution=150)
    return output_path


# ── DOCX conversions ─────────────────────────────────────────────

def docx_to_text(docx_path):
    """Extract text from DOCX."""
    from docx import Document
    doc = Document(str(docx_path))
    return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())


def docx_to_pdf(docx_path, output_path):
    """Convert DOCX to PDF using fpdf2 with text extraction."""
    from docx import Document
    from fpdf import FPDF
    doc = Document(str(docx_path))
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            pdf.ln(4)
            continue
        style = para.style.name.lower()
        if "heading 1" in style:
            pdf.set_font("Helvetica", "B", 18)
            pdf.ln(6)
        elif "heading 2" in style:
            pdf.set_font("Helvetica", "B", 14)
            pdf.ln(4)
        elif "heading" in style:
            pdf.set_font("Helvetica", "B", 12)
            pdf.ln(3)
        else:
            pdf.set_font("Helvetica", size=11)
        pdf.multi_cell(0, 6, text)
        pdf.ln(2)
    pdf.output(str(output_path))
    return output_path


def txt_to_pdf(txt_path, output_path):
    """Convert TXT to PDF."""
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    with open(str(txt_path), "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            pdf.multi_cell(0, 6, line.rstrip())
    pdf.output(str(output_path))
    return output_path


# ── Merge PDF ────────────────────────────────────────────────────

def merge_pdfs(pdf_paths, output_path):
    """Merge multiple PDFs into one."""
    import fitz
    merged = fitz.open()
    for p in pdf_paths:
        doc = fitz.open(str(p))
        merged.insert_pdf(doc)
        doc.close()
    merged.save(str(output_path))
    merged.close()
    return output_path


# ── Routes ───────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/conversions")
def get_conversions():
    return jsonify(CONVERSIONS)


@app.route("/api/convert", methods=["POST"])
def convert():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "No file uploaded"}), 400

    file = request.files["file"]
    target = request.form.get("target", "").lower()
    quality = request.form.get("quality", "screen")
    seal = request.form.get("seal", "true").lower() == "true"
    source_url = request.form.get("source_url", "").strip()

    if not file.filename:
        return jsonify({"ok": False, "error": "Empty filename"}), 400

    ext = get_ext(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"ok": False, "error": f"Format .{ext} not supported"}), 400

    if ext not in CONVERSIONS or target not in CONVERSIONS.get(ext, []):
        return jsonify({"ok": False, "error": f"Cannot convert .{ext} to .{target}"}), 400

    job_id = str(uuid.uuid4())[:8]
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(exist_ok=True)

    # Save uploaded file
    safe_name = f"input.{ext}"
    input_path = UPLOAD_DIR / f"{job_id}_{safe_name}"
    file.save(str(input_path))

    # Check file size
    if input_path.stat().st_size > MAX_FILE_SIZE:
        input_path.unlink()
        return jsonify({"ok": False, "error": "File too large (max 50MB)"}), 400

    dpi = DPI_PRESETS.get(quality, 150)
    results = []

    try:
        # PDF → Image
        if ext == "pdf" and target in ("jpg", "png"):
            paths = pdf_to_images(input_path, job_dir, fmt=target, dpi=dpi)
            for p in paths:
                apply_seal_to_image(p, seal, source_url)
            results = [p.name for p in paths]

        # PDF → TXT
        elif ext == "pdf" and target == "txt":
            text = pdf_to_text(input_path)
            out = job_dir / "extracted.txt"
            out.write_text(text, encoding="utf-8")
            results = [out.name]

        # PDF → DOCX
        elif ext == "pdf" and target == "docx":
            out = job_dir / "converted.docx"
            pdf_to_docx(input_path, out)
            results = [out.name]

        # Image → PDF
        elif ext in ("jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff") and target == "pdf":
            out = job_dir / "converted.pdf"
            images_to_pdf(input_path, out)
            apply_seal_to_pdf(out, seal, source_url)
            results = [out.name]

        # Image → Image
        elif ext in ("jpg", "jpeg", "png", "webp", "gif", "bmp", "tiff") and target in ("jpg", "png", "webp"):
            out = job_dir / f"converted.{target}"
            image_to_image(input_path, out, target)
            apply_seal_to_image(out, seal, source_url)
            results = [out.name]

        # DOCX → PDF
        elif ext == "docx" and target == "pdf":
            out = job_dir / "converted.pdf"
            docx_to_pdf(input_path, out)
            apply_seal_to_pdf(out, seal, source_url)
            results = [out.name]

        # DOCX → TXT
        elif ext == "docx" and target == "txt":
            text = docx_to_text(input_path)
            out = job_dir / "extracted.txt"
            out.write_text(text, encoding="utf-8")
            results = [out.name]

        # TXT → PDF
        elif ext == "txt" and target == "pdf":
            out = job_dir / "converted.pdf"
            txt_to_pdf(input_path, out)
            apply_seal_to_pdf(out, seal, source_url)
            results = [out.name]

        else:
            return jsonify({"ok": False, "error": "Conversion not implemented"}), 400

    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    return jsonify({
        "ok": True,
        "job_id": job_id,
        "files": results,
        "count": len(results),
    })


@app.route("/api/merge", methods=["POST"])
def merge():
    files = request.files.getlist("files")
    if len(files) < 2:
        return jsonify({"ok": False, "error": "Need at least 2 PDF files"}), 400

    job_id = str(uuid.uuid4())[:8]
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(exist_ok=True)

    pdf_paths = []
    for i, f in enumerate(files):
        if get_ext(f.filename) != "pdf":
            return jsonify({"ok": False, "error": f"File {f.filename} is not a PDF"}), 400
        p = UPLOAD_DIR / f"{job_id}_merge_{i}.pdf"
        f.save(str(p))
        pdf_paths.append(p)

    try:
        out = job_dir / "merged.pdf"
        merge_pdfs(pdf_paths, out)
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    return jsonify({
        "ok": True,
        "job_id": job_id,
        "files": ["merged.pdf"],
        "count": 1,
    })


@app.route("/api/download/<job_id>/<filename>")
def download(job_id, filename):
    job_dir = OUTPUT_DIR / job_id
    if not job_dir.exists():
        return jsonify({"ok": False, "error": "Job not found"}), 404
    safe_filename = Path(filename).name  # prevent path traversal
    file_path = job_dir / safe_filename
    if not file_path.exists():
        return jsonify({"ok": False, "error": "File not found"}), 404
    return send_file(str(file_path), as_attachment=True, download_name=safe_filename)


@app.route("/api/download-all/<job_id>")
def download_all(job_id):
    """Download all files as ZIP."""
    import zipfile
    job_dir = OUTPUT_DIR / job_id
    if not job_dir.exists():
        return jsonify({"ok": False, "error": "Job not found"}), 404

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in job_dir.iterdir():
            if f.is_file():
                zf.write(str(f), f.name)
    zip_buffer.seek(0)
    return send_file(
        zip_buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"shadow_convert_{job_id}.zip",
    )


@app.route("/<path:path>")
def static_files(path):
    return send_from_directory("static", path)


if __name__ == "__main__":
    cleanup_old_files()
    print("[*] Shadow Convert -- Port 8106")
    print("    Shadows Company -- ADA System")
    app.run(host="0.0.0.0", port=8106, debug=True)
