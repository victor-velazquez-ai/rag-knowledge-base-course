"""Docling CPU: PDF textual a JSON lossless, Markdown y tablas HTML."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.backend_options import ThreadedDoclingParseBackendOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

from rag_course.config import CACHE_ROOT
from rag_course.manifests import sha256_file


def docling_converter() -> DocumentConverter:
    pipeline = PdfPipelineOptions(
        artifacts_path=CACHE_ROOT / "docling" / "models",
        accelerator_options=AcceleratorOptions(
            num_threads=2,
            device=AcceleratorDevice.CPU,
        ),
        do_ocr=False,
        do_table_structure=True,
        generate_page_images=False,
        generate_picture_images=False,
        queue_max_size=1,
        layout_batch_size=1,
        table_batch_size=1,
    )
    backend = ThreadedDoclingParseBackendOptions(
        parser_threads=2,
        max_concurrent_results=1,
        render_pages=True,
    )
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_options=pipeline,
                backend_options=backend,
            )
        },
    )


def parse_pdf(pdf_path: str | Path, output_root: str | Path) -> dict[str, Any]:
    source = Path(pdf_path)
    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    document_id = source.stem
    started = time.perf_counter()
    result = docling_converter().convert(source, raises_on_error=True)
    document = result.document
    json_path = root / f"{document_id}.json"
    markdown_path = root / f"{document_id}.md"
    document.save_as_json(json_path)
    markdown_path.write_text(document.export_to_markdown(), encoding="utf-8", newline="\n")
    table_paths: list[str] = []
    table_root = root / "tables"
    table_root.mkdir(parents=True, exist_ok=True)
    for index, table in enumerate(document.tables, 1):
        table_path = table_root / f"{document_id}-table-{index:03d}.html"
        table_path.write_text(table.export_to_html(doc=document), encoding="utf-8", newline="\n")
        table_paths.append(table_path.as_posix())
    page_count = len(document.pages)
    elapsed = time.perf_counter() - started
    result.input.release()
    return {
        "document_id": document_id,
        "pdf_sha256": sha256_file(source),
        "document_json": json_path.as_posix(),
        "document_json_sha256": sha256_file(json_path),
        "markdown": markdown_path.as_posix(),
        "markdown_sha256": sha256_file(markdown_path),
        "tables": table_paths,
        "table_count": len(table_paths),
        "page_count": page_count,
        "parse_seconds": round(elapsed, 6),
    }
