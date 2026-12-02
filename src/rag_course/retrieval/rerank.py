"""Reranking del mismo shortlist con cross-encoder o salida listwise tipada."""

from __future__ import annotations

import json
import re
import statistics
import threading
import time
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import psutil
from pydantic import BaseModel, ConfigDict, Field, model_validator

from rag_course.manifests import sha256_file

from .models import RetrievalCandidate

CROSS_ENCODER_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


@dataclass(frozen=True)
class CrossEncoderBenchmark:
    model_id: str
    runtime: str
    candidate_count: int
    warm_repetitions: int
    cache_dir: str
    cache_bytes_before: int
    cache_bytes_after: int
    download_bytes: int
    model_file: str
    model_sha256: str
    baseline_rss_mb: float
    peak_rss_mb: float
    incremental_peak_rss_mb: float
    cold_start_ms: float
    warm_p50_ms: float
    warm_p95_ms: float
    available_ram_mb: float
    cpu_percent: float
    ranked_chunk_ids: tuple[str, ...]
    ranked_scores: tuple[float, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ListwiseRanking(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ordered_chunk_ids: list[str] = Field(min_length=1, max_length=10)
    rationale: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def unique_ids(self) -> ListwiseRanking:
        if len(self.ordered_chunk_ids) != len(set(self.ordered_chunk_ids)):
            raise ValueError("ordered_chunk_ids contiene duplicados.")
        return self


def cross_encoder_passage(candidate: RetrievalCandidate) -> str:
    """Entrega el pasaje citable, no el texto contextualizado para embeddings."""
    passage = candidate.text.strip()
    if not passage:
        raise ValueError(f"El candidato {candidate.chunk_id} no tiene passage text.")
    return passage


def cross_encoder_scores(
    query: str,
    candidates: Sequence[RetrievalCandidate],
    *,
    encoder: Any,
) -> list[float]:
    """Puntúa pares query/passage con la entrada para la que se entrenó el modelo."""
    if not query.strip():
        raise ValueError("La query del cross-encoder no puede estar vacía.")
    if not candidates:
        return []
    scores = [
        float(score)
        for score in encoder.rerank(
            query,
            [cross_encoder_passage(candidate) for candidate in candidates],
        )
    ]
    if len(scores) != len(candidates):
        raise RuntimeError(f"Se esperaban {len(candidates)} scores y llegaron {len(scores)}.")
    return scores


def cross_encoder_rerank(
    query: str,
    candidates: Sequence[RetrievalCandidate],
    *,
    encoder: Any,
) -> list[RetrievalCandidate]:
    """Reordena sin añadir ni eliminar candidatos."""
    if not candidates:
        return []
    scores = cross_encoder_scores(query, candidates, encoder=encoder)
    rescored = [
        candidate.with_trace(rerank_score=score)
        for candidate, score in zip(candidates, scores, strict=True)
    ]
    return [
        rescored[index]
        for index in sorted(range(len(rescored)), key=lambda index: (-scores[index], index))
    ]


def _directory_bytes(path: Path) -> int:
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def _percentile(values: Sequence[float], quantile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * quantile)))
    return ordered[index]


@contextmanager
def _sample_peak_rss(interval_seconds: float = 0.01):
    process = psutil.Process()
    peak = [process.memory_info().rss]
    stopped = threading.Event()

    def sample() -> None:
        while not stopped.wait(interval_seconds):
            peak[0] = max(peak[0], process.memory_info().rss)

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    try:
        yield peak
    finally:
        stopped.set()
        thread.join(timeout=1)
        peak[0] = max(peak[0], process.memory_info().rss)


def benchmark_cross_encoder(
    query: str,
    candidates: Sequence[RetrievalCandidate],
    *,
    cache_dir: str | Path,
    warm_repetitions: int = 30,
) -> CrossEncoderBenchmark:
    """Mide descarga, carga fría, RSS y latencia caliente en CPU."""
    if len(candidates) != 12:
        raise ValueError("El benchmark editorial exige exactamente 12 candidatos reales.")
    if warm_repetitions != 30:
        raise ValueError("El benchmark editorial exige 30 repeticiones calientes.")
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    cache_bytes_before = _directory_bytes(cache)
    process = psutil.Process()
    baseline_rss = process.memory_info().rss
    available_ram = psutil.virtual_memory().available / 1024**2
    cpu_percent = psutil.cpu_percent(interval=0.5)
    documents = [cross_encoder_passage(candidate) for candidate in candidates]

    with _sample_peak_rss() as peak:
        cold_started = time.perf_counter()
        encoder = TextCrossEncoder(
            model_name=CROSS_ENCODER_MODEL,
            cache_dir=str(cache),
            providers=["CPUExecutionProvider"],
        )
        first = cross_encoder_rerank(query, candidates, encoder=encoder)
        cold_start_ms = (time.perf_counter() - cold_started) * 1000
        durations: list[float] = []
        for _ in range(warm_repetitions):
            started = time.perf_counter()
            scores = list(encoder.rerank(query, documents))
            if len(scores) != len(candidates):
                raise RuntimeError("FastEmbed cambió el tamaño del shortlist.")
            durations.append((time.perf_counter() - started) * 1000)

    model_files = sorted(cache.rglob("model.onnx"))
    matching = [
        path for path in model_files if "ms-marco-minilm-l-6-v2" in path.as_posix().casefold()
    ]
    if matching:
        model_files = matching
    if not model_files:
        raise RuntimeError("No se encontró model.onnx del cross-encoder.")
    model_file = max(model_files, key=lambda path: path.stat().st_size)
    cache_bytes_after = _directory_bytes(cache)
    peak_rss = peak[0]
    return CrossEncoderBenchmark(
        model_id=CROSS_ENCODER_MODEL,
        runtime="cross-encoder reranker (CPU)",
        candidate_count=len(candidates),
        warm_repetitions=warm_repetitions,
        cache_dir=str(cache),
        cache_bytes_before=cache_bytes_before,
        cache_bytes_after=cache_bytes_after,
        download_bytes=max(0, cache_bytes_after - cache_bytes_before),
        model_file=model_file.relative_to(cache).as_posix(),
        model_sha256=sha256_file(model_file),
        baseline_rss_mb=round(baseline_rss / 1024**2, 3),
        peak_rss_mb=round(peak_rss / 1024**2, 3),
        incremental_peak_rss_mb=round((peak_rss - baseline_rss) / 1024**2, 3),
        cold_start_ms=round(cold_start_ms, 3),
        warm_p50_ms=round(statistics.median(durations), 3),
        warm_p95_ms=round(_percentile(durations, 0.95), 3),
        available_ram_mb=round(available_ram, 1),
        cpu_percent=round(cpu_percent, 1),
        ranked_chunk_ids=tuple(candidate.chunk_id for candidate in first),
        ranked_scores=tuple(float(candidate.rerank_score or 0.0) for candidate in first),
    )


def listwise_messages(
    query: str,
    candidates: Sequence[RetrievalCandidate],
    *,
    max_passage_chars: int | None = None,
) -> list[dict[str, str]]:
    if not 1 <= len(candidates) <= 10:
        raise ValueError("El reranking listwise acepta entre 1 y 10 candidatos.")
    if max_passage_chars is not None and max_passage_chars < 200:
        raise ValueError("max_passage_chars debe ser al menos 200.")
    passages = [
        {
            "chunk_id": candidate.chunk_id,
            "document_id": candidate.document_id,
            "text": cross_encoder_passage(candidate)
            if max_passage_chars is None
            else cross_encoder_passage(candidate)[:max_passage_chars],
        }
        for candidate in candidates
    ]
    schema = {
        "ordered_chunk_ids": ["cada chunk_id exactamente una vez"],
        "rationale": "una frase breve",
    }
    return [
        {
            "role": "system",
            "content": (
                "Rank the supplied passages only by relevance to the question. "
                "Return JSON only. Never invent, omit, or duplicate a chunk_id."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(
                {"question": query, "passages": passages, "output_schema": schema},
                ensure_ascii=False,
            ),
        },
    ]


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if block.get("type") in {"text", "output_text"}:
                    parts.append(str(block.get("text", "")))
                elif "content" in block:
                    parts.append(str(block["content"]))
        return "\n".join(parts)
    return str(content)


def parse_listwise(content: Any, candidate_ids: Sequence[str]) -> ListwiseRanking:
    text = _content_text(content).strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("La respuesta listwise no contiene un objeto JSON.")
    ranking = ListwiseRanking.model_validate_json(match.group(0))
    expected = list(candidate_ids)
    if set(ranking.ordered_chunk_ids) != set(expected):
        raise ValueError("El ranking listwise no conserva exactamente el shortlist.")
    return ranking


def apply_listwise(
    candidates: Sequence[RetrievalCandidate], ranking: ListwiseRanking
) -> list[RetrievalCandidate]:
    by_id = {candidate.chunk_id: candidate for candidate in candidates}
    if len(by_id) != len(candidates):
        raise ValueError("El shortlist contiene chunk_id duplicados.")
    if set(by_id) != set(ranking.ordered_chunk_ids):
        raise ValueError("El ranking no corresponde al shortlist.")
    return [by_id[item_id] for item_id in ranking.ordered_chunk_ids]
