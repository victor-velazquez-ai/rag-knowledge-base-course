"""Un solo Postgres embebido reutilizable para todas las demos de grabación."""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from .budget import file_lock
from .config import CACHE_ROOT, available_memory_mb

PGDATA = CACHE_ROOT / "pgdata"
RUNTIME_DIR = CACHE_ROOT / "embedded-postgres-runtime"
DATABASE_NAME = "rag_course"


@dataclass
class PeakRss:
    """Pico agregado del postmaster y sus procesos hijo."""

    peak_rss_mb: float = 0.0


def wait_for_memory(minimum_mb: float = 3500.0, *, max_checks: int = 10) -> float:
    for _ in range(max_checks):
        available = available_memory_mb()
        if available < 0 or available > minimum_mb:
            return available
        time.sleep(60)
    raise RuntimeError(f"Memoria disponible no superó {minimum_mb:.0f} MB.")


def _embedded_module() -> Any:
    import embedded_postgres
    import fasteners

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    server_class = embedded_postgres.PostgresServer
    server_class.runtime_path = RUNTIME_DIR
    server_class.lock_path = RUNTIME_DIR / ".lockfile"
    server_class._lock = fasteners.InterProcessLock(server_class.lock_path)
    return embedded_postgres


def _psycopg_uri(uri: str) -> str:
    return uri.replace("postgresql://", "postgresql+psycopg://", 1)


def _configured_url() -> str | None:
    value = os.getenv("RAG_DATABASE_URL", "").strip()
    return _psycopg_uri(value) if value else None


def _ensure_database(server: Any) -> None:
    import psycopg

    with psycopg.connect(server.get_uri("postgres"), autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE_NAME,)
        ).fetchone()
        if not exists:
            connection.execute(f'CREATE DATABASE "{DATABASE_NAME}"')
    with psycopg.connect(server.get_uri(DATABASE_NAME), autocommit=True) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        connection.execute("CREATE SCHEMA IF NOT EXISTS northstar_health")
        connection.execute("CREATE SCHEMA IF NOT EXISTS pinebridge_care")


def start_database(*, keep_running: bool = True) -> Any:
    """Inicia o reutiliza el servidor protegido por un lock del repo."""
    wait_for_memory()
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    with file_lock(CACHE_ROOT / "postgres-start.lock", timeout_seconds=300):
        module = _embedded_module()
        server = module.get_server(PGDATA, cleanup_mode=None if keep_running else "stop")
        _ensure_database(server)
        return server


def stop_database() -> bool:
    if _configured_url():
        return False
    if not (PGDATA / "postmaster.pid").exists():
        return False
    with file_lock(CACHE_ROOT / "postgres-start.lock", timeout_seconds=300):
        server = _embedded_module().get_server(PGDATA, cleanup_mode="stop")
        server._cleanup()
    return True


@contextmanager
def database(*, keep_running: bool = True) -> Iterator[str]:
    """Entrega una URI SQLAlchemy; todas las lecciones comparten el proceso."""
    configured = _configured_url()
    if configured:
        yield configured
        return
    server = start_database(keep_running=keep_running)
    try:
        yield _psycopg_uri(server.get_uri(DATABASE_NAME))
    finally:
        if not keep_running:
            server._cleanup()


def database_url() -> str:
    configured = _configured_url()
    if configured:
        return configured
    server = start_database(keep_running=True)
    return _psycopg_uri(server.get_uri(DATABASE_NAME))


def _process_tree_rss(pid: int) -> tuple[int, int]:
    import psutil

    try:
        root = psutil.Process(pid)
        processes = [root, *root.children(recursive=True)]
    except psutil.Error:
        return 0, 0
    total = 0
    count = 0
    for process in processes:
        try:
            total += process.memory_info().rss
            count += 1
        except psutil.Error:
            continue
    return total, count


@contextmanager
def monitor_postgres_rss(pid: int, *, interval_seconds: float = 0.01) -> Iterator[PeakRss]:
    """Muestrea RSS del árbol PostgreSQL durante una carga o benchmark."""
    sample = PeakRss()
    stop = threading.Event()

    def poll() -> None:
        while not stop.wait(interval_seconds):
            rss, _ = _process_tree_rss(pid)
            sample.peak_rss_mb = max(sample.peak_rss_mb, rss / 1024**2)

    initial, _ = _process_tree_rss(pid)
    sample.peak_rss_mb = initial / 1024**2
    thread = threading.Thread(target=poll, daemon=True)
    thread.start()
    try:
        yield sample
    finally:
        stop.set()
        thread.join(timeout=1)
        final, _ = _process_tree_rss(pid)
        sample.peak_rss_mb = round(max(sample.peak_rss_mb, final / 1024**2), 3)


def server_info(server: Any | None = None) -> dict[str, Any]:
    import psutil
    import psycopg

    configured = _configured_url()
    if server is None and configured:
        raw_url = configured.replace("postgresql+psycopg://", "postgresql://", 1)
        with psycopg.connect(raw_url) as connection:
            version = connection.execute("SHOW server_version").fetchone()[0]
            extension = connection.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()[0]
        return {
            "server_version": version,
            "pgvector_extversion": extension,
            "pid": None,
            "rss_mb": None,
            "postmaster_rss_mb": None,
            "process_count": None,
            "pgdata": None,
            "lifecycle": "external",
        }
    current = server or start_database(keep_running=True)
    with psycopg.connect(current.get_uri(DATABASE_NAME)) as connection:
        version = connection.execute("SHOW server_version").fetchone()[0]
        extension = connection.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()[0]
    pid = current.get_pid()
    process = psutil.Process(pid)
    tree_rss, process_count = _process_tree_rss(pid)
    return {
        "server_version": version,
        "pgvector_extversion": extension,
        "pid": pid,
        "rss_mb": round(tree_rss / 1024**2, 3),
        "postmaster_rss_mb": round(process.memory_info().rss / 1024**2, 3),
        "process_count": process_count,
        "pgdata": str(PGDATA),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("up", "down", "status"))
    args = parser.parse_args()
    if args.command == "down":
        print(json.dumps({"stopped": stop_database()}))
        return
    configured = _configured_url()
    if configured:
        print(json.dumps({**server_info(), "url": configured}, indent=2))
        return
    server = start_database(keep_running=True)
    print(
        json.dumps(
            {**server_info(server), "url": _psycopg_uri(server.get_uri(DATABASE_NAME))}, indent=2
        )
    )


if __name__ == "__main__":
    main()
