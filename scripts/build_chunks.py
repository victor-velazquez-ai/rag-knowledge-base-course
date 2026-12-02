"""Construye chunks cacheados y prueba igualdad byte por byte en un segundo run."""

from __future__ import annotations

import json

from rag_course.heavy import heavy_lock
from rag_course.ingestion.chunk import build_and_prove_stability

if __name__ == "__main__":
    with heavy_lock("hybrid-chunker-stability-v3"):
        print(json.dumps(build_and_prove_stability(), indent=2, ensure_ascii=False))
