"""Real PDF, DOCX, Markdown, and plain-text document extraction with line/page references."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pdfplumber
from docx import Document as DocxDocument


def extract_document_with_references(file_path: Path) -> dict[str, Any]:
    """Extract readable text and exact page/paragraph snippet references from real files."""
    ext = file_path.suffix.lower()
    segments: list[dict[str, Any]] = []
    full_lines: list[str] = []

    if ext == ".pdf":
        with pdfplumber.open(str(file_path)) as pdf:
            for page_idx, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text() or ""
                for line_idx, raw_line in enumerate(page_text.splitlines(), start=1):
                    line = raw_line.strip()
                    if not line:
                        continue
                    ref = f"Page {page_idx}, Line {line_idx}"
                    segments.append({"ref": ref, "text": line, "page": page_idx, "line": line_idx})
                    full_lines.append(f"[{ref}] {line}")

        if not full_lines:
            return {
                "text": "",
                "segments": [],
                "page_count": 0,
                "limitations": (
                    "PDF yielded no selectable text (may be image-only or scanned). "
                    "Upload a screenshot/image or text-based PDF/DOCX for verification."
                ),
            }
        return {
            "text": "\n".join(full_lines),
            "segments": segments,
            "page_count": max((s["page"] for s in segments), default=1),
            "limitations": None,
        }

    if ext == ".docx":
        doc = DocxDocument(str(file_path))
        idx = 0
        for p in doc.paragraphs:
            text = (p.text or "").strip()
            if not text:
                continue
            idx += 1
            ref = f"Paragraph {idx}"
            segments.append({"ref": ref, "text": text, "paragraph": idx})
            full_lines.append(f"[{ref}] {text}")
        for t_idx, table in enumerate(doc.tables, start=1):
            for r_idx, row in enumerate(table.rows, start=1):
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    row_text = " | ".join(cells)
                    ref = f"Table {t_idx}, Row {r_idx}"
                    segments.append({"ref": ref, "text": row_text, "table": t_idx, "row": r_idx})
                    full_lines.append(f"[{ref}] {row_text}")
        return {
            "text": "\n".join(full_lines),
            "segments": segments,
            "page_count": None,
            "limitations": None if full_lines else "DOCX contained no readable paragraphs or table cells.",
        }

    if ext in (".md", ".txt"):
        raw = file_path.read_text(encoding="utf-8", errors="replace")
        for line_idx, raw_line in enumerate(raw.splitlines(), start=1):
            line = raw_line.strip()
            if not line:
                continue
            ref = f"Line {line_idx}"
            segments.append({"ref": ref, "text": line, "line": line_idx})
            full_lines.append(f"[{ref}] {line}")
        return {
            "text": "\n".join(full_lines),
            "segments": segments,
            "page_count": None,
            "limitations": None if full_lines else "Text file was empty.",
        }

    return {
        "text": "",
        "segments": [],
        "page_count": None,
        "limitations": f"Unsupported document type '{ext}' for text extraction.",
    }
