"""Optional local model access. Loopback only; never required for a conversion."""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from typing import Literal, Protocol


class LLMUnavailable(RuntimeError):
    pass


@dataclass
class Proposal:
    kind: Literal["name", "javadoc", "structure"]
    subject: str
    text: str
    model: str


class ModelGateway(Protocol):
    def propose(self, request: str) -> Proposal:  # pragma: no cover - protocol
        ...


class NullGateway:
    def propose(self, request: str) -> Proposal:  # pragma: no cover - trivial
        raise LLMUnavailable("no model configured")


class OllamaGateway:
    def __init__(self, base_url: str = "http://127.0.0.1:11434",
                 model: str = "qwen2.5-coder:14b") -> None:
        if not (base_url.startswith("http://127.0.0.1") or base_url.startswith("http://localhost")):
            raise ValueError("the model gateway must be a loopback address")
        self.base_url = base_url.rstrip("/")
        self.model = model

    def propose(self, request: str) -> Proposal:
        body = json.dumps({"model": self.model, "prompt": request, "stream": False}).encode()
        try:
            with urllib.request.urlopen(
                f"{self.base_url}/api/generate", data=body, timeout=120
            ) as response:
                payload = json.loads(response.read().decode())
        except Exception as exc:  # pragma: no cover - network dependent
            raise LLMUnavailable(str(exc)) from exc
        return Proposal("javadoc", "generated", payload.get("response", ""), self.model)
