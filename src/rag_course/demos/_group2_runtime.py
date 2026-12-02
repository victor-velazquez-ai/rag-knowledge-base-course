"""Carga de artefactos y salida uniforme para las demos del grupo 2."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from rag_course.capture import write_capture_package
from rag_course.config import ARTIFACTS_ROOT
from rag_course.evals.dataset import GoldenQuestion
from rag_course.evals.runner import QueryResult, RetrievalHit, evaluate

from ._group2_support import CourseChunk, RankedHit, dense_rank, lexical_rank, rrf_fuse


def hit_json(hit: RankedHit) -> dict[str, Any]:
    return asdict(hit)


def ranking_ids(hits: Sequence[RankedHit]) -> list[str]:
    return [hit.chunk_id for hit in hits]


def retrieve_hybrid(
    row: Mapping[str, Any],
    chunks: Sequence[CourseChunk],
    embeddings: Mapping[str, Sequence[float]],
    *,
    limit: int = 10,
) -> dict[str, list[RankedHit]]:
    query_id = str(row["query_id"])
    dense = dense_rank(
        embeddings[query_id],
        chunks,
        embeddings,
        tenant_id=str(row["tenant_id"]),
        role=str(row["role"]),
        limit=limit,
    )
    lexical = lexical_rank(
        str(row["question"]),
        chunks,
        tenant_id=str(row["tenant_id"]),
        role=str(row["role"]),
        limit=limit,
    )
    return {"dense": dense, "lexical": lexical, "rrf": rrf_fuse([dense, lexical], limit=limit)}


def evaluate_rows(
    rows: Sequence[Mapping[str, Any]],
    ranker: Callable[[Mapping[str, Any]], Sequence[RankedHit]],
) -> dict[str, Any]:
    questions = [GoldenQuestion.model_validate(row) for row in rows]
    results: dict[str, QueryResult] = {}
    for row in rows:
        started = time.perf_counter()
        hits = ranker(row)
        results[str(row["query_id"])] = QueryResult(
            query_id=str(row["query_id"]),
            hits=tuple(
                RetrievalHit(
                    chunk_id=hit.chunk_id,
                    document_id=hit.document_id,
                    tenant_id=hit.tenant_id,
                    score=hit.rrf_score if hit.rrf_score is not None else hit.dense_score,
                )
                for hit in hits
            ),
            status="answered",
            latency_ms=(time.perf_counter() - started) * 1000,
        )
    return evaluate(questions, results)


def print_ranking(title: str, hits: Sequence[RankedHit], *, limit: int = 10) -> list[str]:
    lines = [title]
    for index, hit in enumerate(hits[:limit], start=1):
        channels = []
        if hit.dense_score is not None:
            channels.append(f"dense={hit.dense_score:.5f}")
        if hit.lexical_score is not None:
            channels.append(f"fts={hit.lexical_score:.5f}")
        if hit.rrf_score is not None:
            channels.append(f"rrf={hit.rrf_score:.6f}")
        if hit.rerank_score is not None:
            channels.append(f"rerank={hit.rerank_score:.5f}")
        lines.append(f"  {index:02d} {hit.chunk_id} {' '.join(channels)}")
    return lines


def report_path(lesson_id: str, name: str = "eval.json") -> Path:
    return ARTIFACTS_ROOT / "captures" / lesson_id / name


def load_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def capture(
    lesson_id: str,
    *,
    capture_dir: Path,
    lines: Sequence[str],
    duration_seconds: float,
    key_values: Mapping[str, Any],
    artifacts: Mapping[str, Any],
    provider: str = "none",
    model_id: str | None = None,
    run_extra: Mapping[str, Any] | None = None,
    command_args: Sequence[str] = (),
) -> Path:
    stdout = "\n".join(lines).rstrip() + "\n"
    module = lesson_id.replace("-", "_")
    command = f"uv run --frozen python -m rag_course.demos.{module} --capture-dir {capture_dir}"
    if command_args:
        command += " " + " ".join(str(argument) for argument in command_args)
    target = write_capture_package(
        lesson_id,
        command=command,
        stdout=stdout,
        provider=provider,
        model_id=model_id,
        duration_seconds=duration_seconds,
        key_values=key_values,
        artifacts=artifacts,
        capture_dir=capture_dir,
        stdout_ansi=f"\x1b[36m{stdout}\x1b[0m",
        run_extra=run_extra,
    )
    print(stdout, end="")
    return target
