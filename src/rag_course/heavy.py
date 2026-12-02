"""Lock compartido y gate de RAM para capturas y benchmarks v3."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Any

from .config import PROJECT_ROOT, available_memory_mb

HEAVY_LOCK = PROJECT_ROOT / ".coord" / "heavy.lock"
MINIMUM_AVAILABLE_MB = 4000.0
STALE_SECONDS = 30 * 60


@contextmanager
def heavy_lock(
    operation: str,
    *,
    lock_path: str | Path = HEAVY_LOCK,
    minimum_available_mb: float = MINIMUM_AVAILABLE_MB,
    stale_seconds: float = STALE_SECONDS,
) -> Iterator[dict[str, Any]]:
    """Adquiere por creación exclusiva, rompe locks viejos y mantiene heartbeat."""
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    while True:
        try:
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(
                    {
                        "operation": operation,
                        "pid": os.getpid(),
                        "token": token,
                        "acquired_at_utc": datetime.now(UTC).isoformat(),
                    },
                    handle,
                    sort_keys=True,
                )
                handle.write("\n")
            break
        except FileExistsError:
            try:
                stale = time.time() - path.stat().st_mtime > stale_seconds
            except FileNotFoundError:
                continue
            if stale:
                with suppress(FileNotFoundError):
                    path.unlink()
                continue
            time.sleep(5)

    stop = threading.Event()

    def heartbeat() -> None:
        while not stop.wait(60):
            try:
                path.touch()
            except FileNotFoundError:
                return

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        while True:
            available = available_memory_mb()
            if available < 0 or available > minimum_available_mb:
                break
            time.sleep(60)
        yield {
            "operation": operation,
            "lock_path": path.relative_to(PROJECT_ROOT).as_posix(),
            "minimum_available_mb": minimum_available_mb,
            "available_memory_mb": available,
        }
    finally:
        stop.set()
        thread.join(timeout=1)
        try:
            owner = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            owner = {}
        if owner.get("token") == token:
            path.unlink(missing_ok=True)


def guarded_heavy(operation: str):
    """Mantiene el lock y el gate de RAM durante toda una función pesada."""

    def decorate(function: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(function)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            with heavy_lock(operation):
                return function(*args, **kwargs)

        return wrapped

    return decorate
