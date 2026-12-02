"""Cuenta palabras visibles del corpus v3 sin frontmatter ni markup."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from rag_course.config import ARTIFACTS_ROOT, DATA_ROOT
from rag_course.manifests import write_json

NOTICE = "FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE"
FRONTMATTER = re.compile(r"^---\n.*?\n---\n", re.DOTALL)
WORD = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")


def visible_word_count(path: Path) -> int:
    body = FRONTMATTER.sub("", path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    lines = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line in {NOTICE, "[[PAGE]]"}:
            continue
        if line.startswith("|") and set(line.replace("|", "").strip()) <= {"-", ":", " "}:
            continue
        lines.append(re.sub(r"^#{1,6}\s+", "", line))
    return len(WORD.findall("\n".join(lines)))


def main() -> None:
    corpus = json.loads((DATA_ROOT / "corpus-manifest.json").read_text(encoding="utf-8"))
    documents = []
    tenant_words: Counter[str] = Counter()
    for item in corpus["documents"]:
        source = DATA_ROOT.parent / item["source_path"]
        words = visible_word_count(source)
        tenant_words[item["tenant_id"]] += words
        documents.append(
            {
                "document_id": item["document_id"],
                "tenant_id": item["tenant_id"],
                "pages": item["target_pages"],
                "words": words,
            }
        )
    report = {
        "schema_version": 1,
        "definition": (
            "Visible alphanumeric/code tokens; excludes frontmatter, notice, "
            "page markers and Markdown table separators."
        ),
        "document_count": len(documents),
        "page_count": sum(item["pages"] for item in documents),
        "word_count": sum(item["words"] for item in documents),
        "tenant_word_counts": dict(sorted(tenant_words.items())),
        "documents": documents,
    }
    write_json(ARTIFACTS_ROOT / "benchmarks/corpus-stats-v3.json", report)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
