"""Rutas, cachés y diagnóstico sin exponer secretos."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
CACHE_ROOT = PROJECT_ROOT / ".cache"
ARTIFACTS_ROOT = PROJECT_ROOT / "artifacts"
DATA_ROOT = PROJECT_ROOT / "data"
VIDEO_ASSETS_ROOT = (
    PROJECT_ROOT.parent / "AI-academy-n-coach" / "video-studio" / "assets" / "rag-es"
)

OPENAI_CHAT_MODEL = "gpt-6-luna"
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
OPENAI_EMBEDDING_DIMENSIONS = 1536
ANTHROPIC_MODEL = "claude-haiku-5-5"
CLAUDE_SUB_ALIAS = os.getenv("CLAUDE_SUB_MODEL", "haiku")
CLAUDE_SUB_DISPLAY_MODEL = "Claude Haiku 5.5"

PINNED_PACKAGES = (
    "docling",
    "langchain-core",
    "langchain-openai",
    "langchain-anthropic",
    "langchain-claude-agent-sdk",
    "langchain-postgres",
    "langgraph",
    "psycopg",
    "pgvector",
    "fastembed",
    "scikit-learn",
    "numpy",
    "pydantic",
)


def configure_cache_environment() -> dict[str, str]:
    """Encierra las cachés de terceros dentro del repo."""
    mapping = {
        "HF_HOME": CACHE_ROOT / "huggingface",
        "HUGGINGFACE_HUB_CACHE": CACHE_ROOT / "huggingface" / "hub",
        "DOCLING_ARTIFACTS_PATH": CACHE_ROOT / "docling" / "models",
        "FASTEMBED_CACHE_PATH": CACHE_ROOT / "fastembed",
        "TORCH_HOME": CACHE_ROOT / "torch",
        "UV_CACHE_DIR": CACHE_ROOT / "uv",
        "PIP_CACHE_DIR": CACHE_ROOT / "pip",
        "XDG_CACHE_HOME": CACHE_ROOT / "xdg",
    }
    resolved: dict[str, str] = {}
    for name, path in mapping.items():
        path.mkdir(parents=True, exist_ok=True)
        value = os.environ.setdefault(name, str(path))
        resolved[name] = value
    return resolved


def package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for package in PINNED_PACKAGES:
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = "not-installed"
    return versions


def available_memory_mb() -> float:
    """Memoria disponible medida por el sistema operativo."""
    try:
        import psutil

        return round(psutil.virtual_memory().available / 1024**2, 1)
    except ImportError:
        return -1.0


def claude_cli_info() -> dict[str, Any]:
    executable = shutil.which("claude") or shutil.which("claude.cmd")
    if not executable:
        return {"available": False}
    completed = subprocess.run(
        [executable, "--version"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return {
        "available": completed.returncode == 0,
        "version": completed.stdout.strip(),
        "alias": CLAUDE_SUB_ALIAS,
        "display_model": CLAUDE_SUB_DISPLAY_MODEL,
        "metrics_narratable_as_api": False,
    }


def doctor() -> dict[str, Any]:
    caches = configure_cache_environment()
    return {
        "python": platform.python_version(),
        "project_root": str(PROJECT_ROOT),
        "available_memory_mb": available_memory_mb(),
        "packages": package_versions(),
        "claude_sub": claude_cli_info(),
        "openai_key_present": bool(os.getenv("OPENAI_API_KEY")),
        "anthropic_key_present": bool(os.getenv("ANTHROPIC_API_KEY")),
        "docker_cli_present": bool(shutil.which("docker")),
        "caches": caches,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=("doctor",), default="doctor")
    parser.parse_args()
    print(json.dumps(doctor(), indent=2, ensure_ascii=False))


configure_cache_environment()


if __name__ == "__main__":
    main()
