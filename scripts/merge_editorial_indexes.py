"""Fusiona los tres handoffs editoriales v2 en el INDEX final."""

from __future__ import annotations

from rag_course.config import VIDEO_ASSETS_ROOT


def main() -> None:
    sources = [VIDEO_ASSETS_ROOT / f"INDEX-g{group}.md" for group in (1, 2, 3)]
    missing = [str(path) for path in sources if not path.exists()]
    if missing:
        raise SystemExit(f"Índices de grupo faltantes: {missing}")
    sections = [path.read_text(encoding="utf-8").strip() for path in sources]
    payload = "\n\n---\n\n".join(
        [
            "# Índice editorial final v2 — RAG avanzado\n\n"
            "Fusión mecánica de `INDEX-g1.md`, `INDEX-g2.md` e `INDEX-g3.md`. "
            "Las cifras provienen de los paquetes validados bajo `artifacts/captures/`.",
            *sections,
        ]
    )
    (VIDEO_ASSETS_ROOT / "INDEX.md").write_text(payload + "\n", encoding="utf-8", newline="\n")
    print(f"merged editorial index: {VIDEO_ASSETS_ROOT / 'INDEX.md'}")


if __name__ == "__main__":
    main()
