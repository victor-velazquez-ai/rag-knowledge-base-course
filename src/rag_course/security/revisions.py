"""Máquina de estados de revisión: insertar, validar, activar y retirar."""

from __future__ import annotations

from dataclasses import dataclass, replace


class InjectedRevisionFault(RuntimeError):
    """Fallo deliberado después de persistir una revisión staged."""


@dataclass(frozen=True)
class RevisionChunk:
    chunk_id: str
    document_id: str
    revision: int
    embedding_dimensions: int
    state: str = "staged"


class RevisionCatalog:
    """Fixture en memoria con las mismas invariantes que la transacción SQL."""

    def __init__(self, rows: list[RevisionChunk] | None = None) -> None:
        self.rows = list(rows or [])

    def insert_revision(
        self, chunks: list[RevisionChunk], *, inject_fault_after_insert: bool = False
    ) -> None:
        known = {row.chunk_id for row in self.rows}
        if not chunks or any(chunk.chunk_id in known for chunk in chunks):
            raise ValueError("La revisión debe tener chunks nuevos y únicos.")
        identity = {(chunk.document_id, chunk.revision) for chunk in chunks}
        if len(identity) != 1 or any(chunk.state != "staged" for chunk in chunks):
            raise ValueError("Todos los chunks deben pertenecer a una revisión staged.")
        self.rows.extend(chunks)
        if inject_fault_after_insert:
            raise InjectedRevisionFault("fault_after_insert")

    def validate_staged(
        self, document_id: str, revision: int, *, expected_dimensions: int
    ) -> list[RevisionChunk]:
        staged = [
            row
            for row in self.rows
            if row.document_id == document_id and row.revision == revision and row.state == "staged"
        ]
        if not staged:
            raise ValueError("No existe una revisión staged para validar.")
        if any(row.embedding_dimensions != expected_dimensions for row in staged):
            raise ValueError("La dimensión del embedding no coincide con el índice.")
        return staged

    def activate(self, document_id: str, revision: int, *, expected_dimensions: int) -> None:
        """Publica la nueva revisión y retira la anterior como una unidad lógica."""
        self.validate_staged(document_id, revision, expected_dimensions=expected_dimensions)
        updated: list[RevisionChunk] = []
        for row in self.rows:
            if row.document_id != document_id:
                updated.append(row)
            elif row.revision == revision:
                updated.append(replace(row, state="active"))
            elif row.state == "active":
                updated.append(replace(row, state="retired"))
            else:
                updated.append(row)
        self.rows = updated

    def active_revision(self, document_id: str) -> int:
        revisions = {
            row.revision
            for row in self.rows
            if row.document_id == document_id and row.state == "active"
        }
        if len(revisions) != 1:
            raise AssertionError("Debe existir exactamente una revisión activa.")
        return revisions.pop()

    def orphan_chunk_ids(self) -> list[str]:
        valid_states = {"staged", "active", "retired"}
        return [row.chunk_id for row in self.rows if row.state not in valid_states]
