"""Kiểm tra batch trước khi xuất bản vector và chuyển pgvector sang tham số SQL."""
from collections.abc import Sequence
from math import isfinite


def validate_vectors(vectors: list[list[float]], count: int, dimensions: int) -> None:
    if len(vectors) != count or dimensions <= 0:
        raise ValueError("Số lượng hoặc số chiều vector không hợp lệ")
    for vector in vectors:
        if (len(vector) != dimensions or not any(vector)
                or not all(type(v) in (float, int) and isfinite(v) for v in vector)):
            raise ValueError("Vector embedding không hợp lệ")


def vector_literal(embedding: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"
