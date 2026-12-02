"""Valida hashes existentes sin red ni servicios pagados."""

from __future__ import annotations

import argparse
from pathlib import Path

from rag_course.config import VIDEO_ASSETS_ROOT
from rag_course.manifests import verify_file_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.parse_args()
    capture_root = Path("artifacts/captures")
    errors: list[str] = []
    attributes_path = Path(".gitattributes")
    attributes = (
        attributes_path.read_text(encoding="utf-8").splitlines() if attributes_path.exists() else []
    )
    if "artifacts/** -text" not in attributes:
        errors.append(
            ".gitattributes debe marcar artifacts/** -text para que los hashes binarios "
            "coincidan byte por byte tras checkout"
        )
    if capture_root.exists():
        for capture in sorted(path for path in capture_root.iterdir() if path.is_dir()):
            errors.extend(f"{capture.name}: {error}" for error in verify_file_manifest(capture))
            if VIDEO_ASSETS_ROOT.exists():
                mirror = VIDEO_ASSETS_ROOT / capture.name
                if not mirror.exists():
                    errors.append(f"{capture.name}: falta espejo editorial")
                else:
                    errors.extend(
                        f"{capture.name} mirror: {error}" for error in verify_file_manifest(mirror)
                    )
    if errors:
        raise SystemExit("\n".join(errors))
    print("artifact manifests: ok")


if __name__ == "__main__":
    main()
