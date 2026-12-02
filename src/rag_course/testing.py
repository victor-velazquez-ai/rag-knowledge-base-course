"""Fakes deterministas para tests sin claves ni red."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage


@dataclass
class DeterministicEmbeddings:
    dimensions: int = 16

    def _embed(self, text: str) -> list[float]:
        values: list[float] = []
        seed = text.encode("utf-8")
        counter = 0
        while len(values) < self.dimensions:
            block = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
            values.extend((byte - 127.5) / 127.5 for byte in block)
            counter += 1
        vector = values[: self.dimensions]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


@dataclass
class DeterministicChat:
    responses: Sequence[str] = ("respuesta de prueba",)
    call_count: int = 0

    def invoke(self, messages: Any, **_: Any) -> AIMessage:
        index = min(self.call_count, len(self.responses) - 1)
        self.call_count += 1
        return AIMessage(
            content=self.responses[index],
            usage_metadata={"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
            response_metadata={"model_name": "deterministic-fake", "offline": True},
        )
