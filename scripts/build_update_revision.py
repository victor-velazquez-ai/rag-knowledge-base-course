"""Congela la revisión staged usada por rag-5-3 antes de llamar embeddings."""

from __future__ import annotations

import json
import re
from pathlib import Path

from rag_course.manifests import sha256_file, sha256_text, write_json

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/sources/updates/NSH-IT-220-2026.3.md"
OUTPUT = ROOT / "data/updates/NSH-IT-220-2026.3.json"


def main() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    frontmatter, body = text.split("---", 2)[1:]
    metadata = {}
    for line in frontmatter.strip().splitlines():
        key, value = line.split(":", 1)
        metadata[key] = value.strip()
    metadata["allowed_roles"] = [item.strip() for item in metadata["allowed_roles"].split(",")]
    sections = re.findall(
        r"^## (.+?)\n(.+?)(?=\n## |\Z)", body.strip(), flags=re.MULTILINE | re.DOTALL
    )
    chunks = []
    for ordinal, (heading, content) in enumerate(sections):
        page_content = " ".join(content.split())
        content_sha = sha256_text(page_content)
        chunk_id = (
            f"{metadata['tenant_id']}:{metadata['document_id']}:{metadata['revision']}:"
            f"{content_sha[:12]}:{ordinal:04d}"
        )
        chunks.append(
            {
                "chunk_id": chunk_id,
                "page_content": page_content,
                "embed_text": f"{metadata['title']}\n{heading}\n{page_content}",
                "metadata": {
                    **metadata,
                    "chunk_id": chunk_id,
                    "section_path": [heading],
                    "page_start": ordinal + 1,
                    "page_end": ordinal + 1,
                    "kind": "text",
                    "fictional": True,
                    "content_sha256": content_sha,
                },
            }
        )
    payload = {
        "schema_version": 1,
        "source_path": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": sha256_file(SOURCE),
        "document_id": metadata["document_id"],
        "revision": metadata["revision"],
        "chunks": chunks,
    }
    write_json(OUTPUT, payload)
    print(json.dumps({"revision": payload["revision"], "chunks": len(chunks)}, indent=2))


if __name__ == "__main__":
    main()
