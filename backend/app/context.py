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
            im.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
            out = BytesIO()
            rgb = im.convert("RGB")
            if im.format == "PNG":
                rgb.save(out, "PNG")
            if not out.tell() or out.tell() > 5 * 1024 * 1024:
                out = BytesIO()
                rgb.save(out, "JPEG", quality=94, subsampling=0)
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


def search(query, backend="duckduckgo", *, visible=False):
    """Return safe, deduplicated snippets, never arbitrary result-page content."""
    if backend == "google news":
        import httpx
        from defusedxml.ElementTree import fromstring

        response = httpx.get(
            "https://news.google.com/rss/search",
            params={"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
            timeout=6,
        )
        response.raise_for_status()
        results = [
            dict(
                href=item.findtext("link"),
                title=item.findtext("title"),
                body="Headline only. Published "
                + (item.findtext("pubDate") or "")
                + " by "
                + (item.findtext("source") or ""),
            )
            for item in fromstring(response.content).findall("./channel/item")[:8]
        ]
    elif backend == "wikipedia":
        import httpx

        response = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": 4,
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "exchars": 350,
                "format": "json",
            },
            headers={
                "User-Agent": "NexusAI/0.3.7 (https://github.com/AmritRaj29/Nexus-AI)"
            },
            timeout=6,
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {}).values()
        results = [
            dict(
                href=f"https://en.wikipedia.org/?curid={p['pageid']}",
                title=p["title"],
                body=p.get("extract", ""),
            )
            for p in sorted(pages, key=lambda x: x.get("index", 99))
        ]
    else:
        from app.providers.web import lookup

        results = lookup(query, backend, visible=visible)
    sources = {}
    for row in results:
        url = str(row.get("href") or "").strip()
        body = " ".join(str(row.get("body") or "").split())[:350]
        try:
            parsed = urlsplit(url)
        except ValueError:
            continue
        if (
            parsed.scheme in ("https", "http")
            and parsed.hostname
            and not parsed.username
            and not any(c.isspace() or c in "<>" for c in url)
            and body
        ):
            sources[url] = (url, str(row.get("title", ""))[:100], body)
    return list(sources.values())[:4]
