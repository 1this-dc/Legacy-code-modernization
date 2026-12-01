"""Fail-closed tool errors with stable, machine-readable codes.

An MCP agent cannot debug a stack trace. Every refusal therefore carries a code
it can branch on, a sentence saying what was rejected, where it was rejected,
and the smallest hint that lets the caller fix the request without guessing.
"""

from __future__ import annotations

import json
from typing import Any


class XrayToolError(Exception):
    """A domain refusal that is safe to show to an MCP client."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        hint: str = "",
        location: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.location = location
        self.details = details or {}

    def render(self) -> str:
        parts = [f"{self.code}: {self.message}"]
        if self.location:
            parts.append(f"Location: {self.location}")
        if self.hint:
            parts.append(f"Hint: {self.hint}")
        if self.details:
            parts.append("Details: " + json.dumps(self.details, sort_keys=True))
        return "\n".join(parts)

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.render()
