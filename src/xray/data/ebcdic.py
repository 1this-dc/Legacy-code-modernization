"""EBCDIC (cp037) helpers for mainframe fixtures and output comparison."""

from __future__ import annotations

ENCODING = "cp037"


def encode(text: str) -> bytes:
    return text.encode(ENCODING)


def decode(raw: bytes) -> str:
    return raw.decode(ENCODING)
