"""Lección 2.2 · una fila recuperable conserva headers, HTML y página."""

from __future__ import annotations

import time
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from docling_core.types.doc import DoclingDocument

from rag_course.capture import write_capture_package
from rag_course.cli import demo_parser
from rag_course.config import DATA_ROOT, PROJECT_ROOT
from rag_course.demos._group1 import (
    frozen_demo_command,
    load_json,
    resolve_document_json,
    validate_docling_benchmark,
)
from rag_course.demos.rag_2_1 import benchmark_entry
from rag_course.heavy import guarded_heavy
from rag_course.ingestion.table_chunks import build_table_row_chunks, parse_table_html

LESSON_ID = "rag-2-2"
BENCHMARK = PROJECT_ROOT / "artifacts" / "benchmarks" / "docling-cold-parse.json"
CORPUS_MANIFEST = DATA_ROOT / "corpus-manifest.json"


def corpus_record(document_id: str = "NSH-COMP-320") -> dict:
    manifest = load_json(CORPUS_MANIFEST)
    try:
        return next(
            dict(record)
            for record in manifest.get("documents", [])
            if record.get("document_id") == document_id
        )
    except StopIteration:
        raise ValueError(f"El corpus manifest no contiene {document_id}.") from None


def table_evidence(
    document_path: Path, *, known_cell: str, record: dict
) -> tuple[str, dict, list[str]]:
    document = DoclingDocument.load_from_json(document_path)
    if not document.tables:
        raise ValueError("El documento canónico no contiene tablas.")
    for table in document.tables:
        html = table.export_to_html(doc=document, add_caption=True)
        if known_cell not in html:
            continue
        page = table.prov[0].page_no if table.prov else 0
        if page <= 0:
            raise ValueError("La tabla no conserva una página de origen.")
        rows = parse_table_html(html)
        header_row = next(row for row in rows if any(cell.is_header for cell in row))
        headers = [cell.text for cell in header_row]
        chunks = build_table_row_chunks(
            html,
            tenant_id=record["tenant_id"],
            document_id=record["document_id"],
            revision=record["revision"],
            title=record["title"],
            section_path=["Records retention schedule"],
            page=page,
            allowed_roles=record["allowed_roles"],
            knowledge_version=record["knowledge_version"],
        )
        try:
            chunk = next(item for item in chunks if known_cell in item["page_content"])
        except StopIteration:
            continue
        return html, chunk, headers
    raise ValueError(f"La celda conocida {known_cell!r} no aparece en ninguna tabla.")


def render(chunk: dict, headers: list[str], known_cell: str) -> str:
    metadata = chunk["metadata"]
    return (
        "RAG 2.2 | tabla con contexto recuperable\n"
        f"documento: {metadata['document_id']} | página: {metadata['page_start']}\n"
        f"headers: {' | '.join(headers)}\n"
        f"celda localizada: {known_cell}\n"
        "página PDF renderizada: table-page.png\n"
        f"chunk_id estable: {chunk['chunk_id']}\n"
        f"pasaje: {chunk['page_content'].splitlines()[-1]}\n"
    )


def render_pdf_page(pdf_path: Path, page_number: int) -> bytes:
    """Renderiza la página 1-indexada que Docling asignó a la tabla."""
    document = pdfium.PdfDocument(pdf_path)
    try:
        if not 1 <= page_number <= len(document):
            raise ValueError(
                f"La página {page_number} no existe en {pdf_path.name} ({len(document)} páginas)."
            )
        page = document[page_number - 1]
        try:
            bitmap = page.render(scale=2)
            try:
                image = bitmap.to_pil()
                output = BytesIO()
                image.save(output, format="PNG")
                return output.getvalue()
            finally:
                bitmap.close()
        finally:
            page.close()
    finally:
        document.close()


@guarded_heavy(LESSON_ID)
def main() -> None:
    parser = demo_parser(LESSON_ID)
    parser.add_argument("--benchmark", type=Path, default=BENCHMARK)
    parser.add_argument("--document-json", type=Path)
    parser.add_argument("--known-cell", default="7 years")
    args = parser.parse_args()
    started = time.perf_counter()
    benchmark = load_json(args.benchmark)
    validate_docling_benchmark(benchmark, corpus_manifest=CORPUS_MANIFEST)
    focused_benchmark = {**benchmark, "pdfs": [benchmark_entry(benchmark)]}
    document_path = resolve_document_json(
        focused_benchmark,
        project_root=PROJECT_ROOT,
        explicit=args.document_json,
        document_id="NSH-COMP-320",
    )
    record = corpus_record()
    html, chunk, headers = table_evidence(
        document_path,
        known_cell=args.known_cell,
        record=record,
    )
    source_pdf = PROJECT_ROOT / record["pdf_path"]
    page_number = int(chunk["metadata"]["page_start"])
    page_png = render_pdf_page(source_pdf, page_number)
    stdout = render(chunk, headers, args.known_cell)
    write_capture_package(
        LESSON_ID,
        command=frozen_demo_command(LESSON_ID, args.capture_dir),
        stdout=stdout,
        stdout_ansi=f"\x1b[1;36m{stdout.splitlines()[0]}\x1b[0m\n"
        + "\n".join(stdout.splitlines()[1:])
        + "\n",
        provider="none",
        duration_seconds=time.perf_counter() - started,
        key_values={
            "document_id": chunk["metadata"]["document_id"],
            "page": chunk["metadata"]["page_start"],
            "header_count": len(headers),
            "known_cell": args.known_cell,
            "chunk_id": chunk["chunk_id"],
        },
        artifacts={
            "table.html": html,
            "table-page.png": page_png,
            "table-row-chunk.json": chunk,
        },
        capture_dir=args.capture_dir,
        run_extra={
            "source_document_json": document_path.relative_to(PROJECT_ROOT).as_posix(),
            "source_pdf": source_pdf.relative_to(PROJECT_ROOT).as_posix(),
            "rendered_pdf_page": page_number,
        },
    )
    print(stdout, end="")


if __name__ == "__main__":
    main()
