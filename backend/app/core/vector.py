"""A column for embeddings: pgvector on PostgreSQL, JSON on SQLite. No fixed size: each row names its model."""
from __future__ import annotations

from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine


class Embedding(TypeDecorator[list[float]]):
    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        return dialect.type_descriptor(Vector() if dialect.name == "postgresql" else JSON(none_as_null=True))

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        return None if value is None else [float(x) for x in value]

    def coerce_compared_value(self, op: Any, value: Any) -> Any:
        return self
