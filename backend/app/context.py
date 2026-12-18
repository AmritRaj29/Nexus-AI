"""Read a single attachment in memory. Never execute uploaded content."""

import base64
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from urllib.parse import urlsplit


def extract(name, encoded):
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("File too large")
    ext = Path(name).suffix.lower()
    stream = BytesIO(raw)
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        from PIL import Image

        with Image.open(stream) as im:
            if im.width * im.height > 16000000:
                raise ValueError("Image too large")
            im.thumbnail((1280, 1280))
            out = BytesIO()
            im.convert("RGB").save(out, "JPEG", quality=88)
            return "", base64.b64encode(out.getvalue()).decode()
    if ext in {".docx", ".xlsx"}:
        with ZipFile(stream) as z:
            if sum(i.file_size for i in z.infolist()) > 30_000_000:
                raise ValueError("Archive too large")
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(stream)
        pages = []
        for i, page in enumerate(reader.pages):
            if i >= 30:
                break
            pages.append((page.extract_text() or "")[:30000])
        text = "\n".join(pages)
    elif ext == ".docx":
        from docx import Document

        doc = Document(stream)
        text = "\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables[:10]:
            for row in table.rows[:100]:
                text += "\n" + " | ".join(c.text for c in row.cells[:30])
    elif ext == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(stream, read_only=True, data_only=True)
        lines = []
        for ws in book.worksheets[:5]:
            lines.append(ws.title)
            for row in ws.iter_rows(max_row=200, max_col=30, values_only=True):
                lines.append(
                    " | ".join("" if v is None else str(v)[:300] for v in row).rstrip(
                        " |"
                    )
                )
        book.close()
        text = "\n".join(lines)
    elif (
        ext
        in ".txt .md .csv .json .py .java .js .jsx .ts .tsx .cpp .c .html .css .sql .xml .log".split()
    ):
        text = raw.decode("utf-8-sig")
    else:
        raise ValueError("Unsupported format")
    if not text.strip():
        raise ValueError("No readable text")
    return text.strip(), None


def search(query):
    from ddgs import DDGS

    results = DDGS(timeout=10).text(query, backend="duckduckgo", max_results=4)
    sources = []
    for row in results:
        url = row.get("href", "")
        if (
            urlsplit(url).scheme in ("https", "http")
            and urlsplit(url).hostname
            and not any(c in url for c in "<>\r\n ")
        ):
            sources.append(
                (url, str(row.get("title", ""))[:100], str(row.get("body", ""))[:350])
            )
    return sources[:4]
