"""Genera los nueve PDF ficticios desde Markdown editable y congela sus hashes."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle

from rag_course.manifests import hash_records, sha256_file, write_json

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "sources"
PDF_DIR = ROOT / "data" / "pdfs"
BANNER = "FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE"


@dataclass(frozen=True)
class SourceDocument:
    metadata: dict[str, Any]
    pages: list[str]
    path: Path


def read_source(path: Path) -> SourceDocument:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Frontmatter ausente: {path}")
    metadata: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        key, value = line.split(":", 1)
        value = value.strip()
        if key == "allowed_roles":
            metadata[key] = [item.strip() for item in value.split(",")]
        elif key == "target_pages":
            metadata[key] = int(value)
        else:
            metadata[key] = value
    pages = [page.strip() for page in match.group(2).split("[[PAGE]]") if page.strip()]
    if len(pages) != metadata["target_pages"]:
        raise ValueError(
            f"{metadata['document_id']}: esperaba {metadata['target_pages']} páginas, "
            f"recibió {len(pages)}"
        )
    return SourceDocument(metadata, pages, path)


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        candidate = " ".join([*current, word])
        if len(candidate) > width and current:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


def _extract_table(lines: list[str]) -> tuple[list[list[str]], list[str]]:
    table_lines = [line for line in lines if line.startswith("|")]
    other = [line for line in lines if not line.startswith("|")]
    rows = []
    for line in table_lines:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and not all(set(cell) <= {"-", ":"} for cell in cells):
            rows.append(cells)
    return rows, other


def draw_page(canvas: Canvas, document: SourceDocument, page_text: str, page_number: int) -> None:
    width, height = letter
    metadata = document.metadata
    canvas.setFillColor(colors.HexColor("#1f2937"))
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(0.65 * inch, height - 0.48 * inch, metadata["document_id"])
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 0.65 * inch, height - 0.48 * inch, metadata["title"])

    y = height - 0.86 * inch
    if page_number == 1:
        canvas.setFillColor(colors.HexColor("#991b1b"))
        canvas.setFont("Helvetica-Bold", 8.3)
        canvas.drawCentredString(width / 2, y, BANNER)
        y -= 0.34 * inch

    raw_lines = [line.strip() for line in page_text.splitlines() if line.strip()]
    table_rows, lines = _extract_table(raw_lines)
    for line in lines:
        if line.startswith("#"):
            heading = line.lstrip("# ")
            canvas.setFillColor(colors.HexColor("#0f3d5e"))
            canvas.setFont("Helvetica-Bold", 15 if line.startswith("# ") else 12)
            for wrapped in _wrap(heading, 72):
                canvas.drawString(0.72 * inch, y, wrapped)
                y -= 0.25 * inch
            y -= 0.08 * inch
        else:
            canvas.setFillColor(colors.black)
            canvas.setFont("Helvetica", 9.2)
            for wrapped in _wrap(line, 103):
                if y < 1.15 * inch:
                    raise ValueError(
                        f"Contenido excede página {page_number} de {metadata['document_id']}"
                    )
                canvas.drawString(0.76 * inch, y, wrapped)
                y -= 0.18 * inch
            y -= 0.12 * inch

    if table_rows:
        styles = getSampleStyleSheet()
        table = Table(
            table_rows, repeatRows=1, colWidths=[1.05 * inch, 1.1 * inch, 1.4 * inch, 2.55 * inch]
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbeafe")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), styles["Normal"].fontName),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.4),
                    ("GRID", (0, 0), (-1, -1), 0.7, colors.HexColor("#334155")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        table_width, table_height = table.wrap(width - 1.45 * inch, y - 1.1 * inch)
        table.drawOn(canvas, 0.72 * inch, y - table_height)

    canvas.setStrokeColor(colors.HexColor("#94a3b8"))
    canvas.line(0.65 * inch, 0.72 * inch, width - 0.65 * inch, 0.72 * inch)
    canvas.setFillColor(colors.HexColor("#991b1b"))
    canvas.setFont("Helvetica-Bold", 6.7)
    canvas.drawString(0.65 * inch, 0.48 * inch, BANNER)
    canvas.setFillColor(colors.HexColor("#334155"))
    canvas.drawRightString(
        width - 0.65 * inch, 0.48 * inch, f"Page {page_number} of {len(document.pages)}"
    )
    canvas.showPage()


def render(document: SourceDocument) -> Path:
    tenant_slug = document.metadata["tenant_id"]
    output = PDF_DIR / tenant_slug / f"{document.metadata['document_id']}.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(output), pagesize=letter, pageCompression=1)
    canvas.setTitle(document.metadata["title"])
    canvas.setAuthor("Victor Miguel Velazquez Espitia — fictional course corpus")
    canvas.setSubject(BANNER)
    canvas.setKeywords(f"fictional, internal operations, {document.metadata['document_id']}")
    for number, page in enumerate(document.pages, 1):
        draw_page(canvas, document, page, number)
    canvas.save()
    return output


def main() -> None:
    records: list[dict[str, Any]] = []
    for source_path in sorted(SOURCE_DIR.glob("*.md")):
        document = read_source(source_path)
        pdf_path = render(document)
        records.append(
            {
                **document.metadata,
                "fictional": True,
                "banner": BANNER,
                "source_path": source_path.relative_to(ROOT).as_posix(),
                "source_sha256": sha256_file(source_path),
                "pdf_path": pdf_path.relative_to(ROOT).as_posix(),
                "pdf_sha256": sha256_file(pdf_path),
                "pdf_bytes": pdf_path.stat().st_size,
            }
        )
    if len(records) != 9:
        raise SystemExit(f"Se esperaban 9 documentos, se encontraron {len(records)}.")
    manifest = {
        "schema_version": 1,
        "document_count": len(records),
        "corpus_hash": hash_records(records),
        "documents": records,
    }
    write_json(ROOT / "data" / "corpus-manifest.json", manifest)
    print(json.dumps({"documents": len(records), "corpus_hash": manifest["corpus_hash"]}, indent=2))


if __name__ == "__main__":
    main()
