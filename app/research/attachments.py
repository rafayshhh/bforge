"""Document (PDF, DOCX, TXT, MD, CSV, JSON) and Image (PNG, JPG, WEBP, BMP) reader for AI analysis."""

import mimetypes
import os
import xml.etree.ElementTree as ET
import zipfile
from typing import List, Optional, Tuple

from pydantic import BaseModel

SUPPORTED_DOC_EXTENSIONS = (".pdf", ".docx", ".txt", ".md", ".csv", ".json", ".log")
SUPPORTED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
SUPPORTED_ALL_EXTENSIONS = SUPPORTED_DOC_EXTENSIONS + SUPPORTED_IMAGE_EXTENSIONS


class Attachment(BaseModel):
    """Represents a loaded document or image attached to a research/chat/fact-check query."""

    path: str
    name: str
    kind: str  # "document" | "image"
    mime_type: str
    text_content: str = ""
    image_bytes: Optional[bytes] = None


def _read_pdf_text(file_path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise RuntimeError("PDF support requires 'pypdf'. Run: pip install pypdf") from e

    reader = PdfReader(file_path)
    pages = []
    for idx, page in enumerate(reader.pages, 1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(f"[Page {idx}]\n{txt}")
    return "\n\n".join(pages).strip()


def _read_docx_text(file_path: str) -> str:
    with zipfile.ZipFile(file_path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for p in root.findall(".//w:p", ns):
        texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)
    return "\n\n".join(paragraphs).strip()


def load_attachment(file_path: str) -> Attachment:
    """Loads a document or image from disk into an Attachment model."""
    if not file_path or not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    name = os.path.basename(file_path)

    if ext in SUPPORTED_IMAGE_EXTENSIONS:
        mime, _ = mimetypes.guess_type(file_path)
        if not mime:
            mime = "image/png" if ext == ".png" else "image/jpeg"
        with open(file_path, "rb") as f:
            raw = f.read()
        return Attachment(
            path=file_path,
            name=name,
            kind="image",
            mime_type=mime,
            image_bytes=raw,
        )

    if ext == ".pdf":
        text = _read_pdf_text(file_path)
        return Attachment(
            path=file_path,
            name=name,
            kind="document",
            mime_type="application/pdf",
            text_content=text,
        )

    if ext == ".docx":
        text = _read_docx_text(file_path)
        return Attachment(
            path=file_path,
            name=name,
            kind="document",
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            text_content=text,
        )

    if ext in SUPPORTED_DOC_EXTENSIONS:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
        return Attachment(
            path=file_path,
            name=name,
            kind="document",
            mime_type="text/plain",
            text_content=text,
        )

    raise ValueError(
        f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_ALL_EXTENSIONS)}"
    )


def format_attachments_for_prompt(
    attachments: Optional[List[Attachment]],
    max_chars: int = 12000,
) -> Tuple[str, List[Tuple[bytes, str]]]:
    """Extracts combined document text and image (bytes, mime_type) tuples for LLM prompts."""
    if not attachments:
        return "", []

    doc_blocks: List[str] = []
    images: List[Tuple[bytes, str]] = []
    remaining = max_chars

    for att in attachments:
        if att.kind == "image" and att.image_bytes:
            images.append((att.image_bytes, att.mime_type))
            doc_blocks.append(f"[Attached Image: {att.name} ({att.mime_type})]")
        elif att.kind == "document" and att.text_content:
            snippet = att.text_content[:remaining]
            if snippet:
                doc_blocks.append(f"--- Document: {att.name} ---\n{snippet}")
                remaining = max(0, remaining - len(snippet))

    return "\n\n".join(doc_blocks).strip(), images
