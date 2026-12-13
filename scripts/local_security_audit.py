"""Local CSO-style audit: drive a local Ollama model over the security surface.

Each window of source is reviewed by the model named in ``XRAY_AUDIT_MODEL``
(default deepseek-coder:6.7b). Results are merged into
build/local-cso/report.json in the same shape the gstack CSO gate emits, so the
findings can be triaged the same way. Raw model output is kept for audit.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = os.environ.get("XRAY_AUDIT_MODEL", "deepseek-coder:6.7b")
PREFILL = os.environ.get("XRAY_AUDIT_PREFILL") == "1"
THINK = os.environ.get("XRAY_AUDIT_THINK", "1") == "1"
URL = "http://127.0.0.1:11434/api/chat"
OUT = Path(os.environ.get("XRAY_AUDIT_OUT", "build/local-cso"))
TARGETS = [
    "src/xray/api/app.py",
    "src/xray/signing.py",
    "src/xray/paths.py",
    "src/xray/mcp/server.py",
    "src/xray/mcp/service.py",
    "src/xray/mcp/loader.py",
    "src/xray/mcp/auth.py",
    "src/xray/snapshot_schema.py",
    "src/xray/harness/txnlog.py",
    "src/xray/harness/evidence.py",
    "src/xray/audit.py",
    "src/xray/llm/gateway.py",
]
if os.environ.get("XRAY_AUDIT_TARGETS"):
    TARGETS = [item.strip() for item in os.environ["XRAY_AUDIT_TARGETS"].split(",") if item.strip()]
WINDOW = 130
OVERLAP = 15
NUM_PREDICT = 1600
THINKING: bool | None = None

SYSTEM = (
    "You are a security code auditor. The code is a Python tool that parses hostile "
    "COBOL source, writes generated Java, serves a loopback HTTP API and an MCP "
    "server, and verifies signed snapshots. Assume every input can be hostile: COBOL "
    "files, copybooks, snapshot and evidence JSON, HTTP and MCP requests, file paths. "
    "Report only issues a remote or file-level attacker could use: injection, path "
    "traversal, unsafe deserialization, auth bypass, weak crypto, secret leakage, "
    "unsafe temp files, SSRF, command injection, zip/symlink escapes. Out of scope: "
    "denial of service by huge inputs, missing rate limits, issues that need local "
    "admin access, and style. Be strict: if you cannot name the attacker and the "
    "exact sink, do not report it."
)

SCHEMA = (
    'Return one JSON object and nothing else:\n'
    '{"findings":[{"severity":"Critical|High|Medium|Low","cwe":"CWE-000",'
    '"title":"short","lines":"12-30","evidence":"exact code, max 200 chars",'
    '"attack":"who sends what, and which line it reaches","fix":"one sentence"}]}\n'
    'Return {"findings":[]} when the window has no real issue. Never invent line '
    "numbers: use the numbers printed in the listing."
)


def windows(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    step = WINDOW - OVERLAP
    for start in range(0, max(len(lines), 1), step):
        chunk = lines[start:start + WINDOW]
        if not chunk:
            break
        body = "\n".join(f"{start + i + 1:5}  {line}" for i, line in enumerate(chunk))
        yield start + 1, start + len(chunk), body
        if start + WINDOW >= len(lines):
            break


def can_think() -> bool:
    """Ask Ollama whether the selected model supports a thinking pass."""
    global THINKING
    if THINKING is None:
        try:
            request = urllib.request.Request(
                "http://127.0.0.1:11434/api/show",
                data=json.dumps({"model": MODEL}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                THINKING = "thinking" in (json.loads(response.read()).get("capabilities") or [])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            THINKING = False
    return THINKING


def ask(prompt: str, *, think: bool = True, num_predict: int | None = None) -> tuple[str, str]:
    body = {
        "model": MODEL,
        "stream": False,
        "messages": (
            [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": prompt},
            ]
            + ([{"role": "assistant", "content": "</think>"}] if PREFILL else [])
        ),
        "options": {
            "temperature": 0.1,
            "num_predict": num_predict or NUM_PREDICT,
            "num_ctx": 8192,
        },
    }
    if can_think():
        body["think"] = think
    payload = json.dumps(body).encode()
    req = urllib.request.Request(URL, data=payload, headers={"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=1800) as response:
                data = json.loads(response.read())
            message = data["message"]
            # A reasoning model can put the whole answer in `thinking`; keep both.
            return message.get("content") or "", message.get("thinking") or ""
        except (urllib.error.URLError, TimeoutError, KeyError) as error:
            if attempt == 2:
                raise
            print(f"  retry {attempt + 1}: {error}", flush=True)
            time.sleep(5)
    return "", ""


SCHEMA_MARKERS = {"Critical|High|Medium|Low", "CWE-000", "short"}


def usable(item) -> bool:
    """Keep only real finding objects; drop a model that echoed the schema."""
    if not isinstance(item, dict):
        return False
    if str(item.get("severity")) in SCHEMA_MARKERS:
        return False
    if str(item.get("cwe")) in SCHEMA_MARKERS:
        return False
    return True


def parse(text: str):
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    while start != -1:
        depth = 0
        for index in range(start, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        found = json.loads(text[start:index + 1]).get("findings", [])
                    except json.JSONDecodeError:
                        break
                    if isinstance(found, dict):
                        found = [found]
                    if not isinstance(found, list):
                        return []
                    return [item for item in found if usable(item)]
        start = text.find("{", start + 1)
    return []


def main() -> int:
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    findings = []
    done = 0
    total = sum(1 for t in TARGETS for _ in windows(Path(t)))
    print(f"{MODEL}: {total} windows over {len(TARGETS)} files", flush=True)

    for target in TARGETS:
        path = Path(target)
        for first, last, body in windows(path):
            slug = f"{target.replace('/', '_')}_{first}_{last}"
            raw_path = OUT / "raw" / f"{slug}.json"
            done += 1
            if raw_path.exists():
                cached = json.loads(raw_path.read_text(encoding="utf-8")).get("parsed", [])
                items = [i for i in cached if usable(i)]
            else:
                prompt = (
                    f"File: {target}\nLines {first} to {last}, with the real file line "
                    f"numbers on the left.\n\n{body}\n\n{SCHEMA}"
                )
                started = time.time()
                content, thinking = ask(prompt, think=THINK)
                items = parse(content) or parse(thinking)
                if not items or len(content.strip()) < 2:
                    # The reasoning pass ran out of budget before it answered;
                    # ask again without chain-of-thought.
                    content, thinking = ask(prompt, think=False, num_predict=2000)
                    items = parse(content) or parse(thinking)
                raw_path.write_text(
                    json.dumps(
                        {"content": content, "thinking": thinking, "parsed": items},
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
                print(
                    f"[{done}/{total}] {target}:{first}-{last} "
                    f"{len(items)} finding(s) in {time.time() - started:.0f}s",
                    flush=True,
                )
            for item in items:
                item["file"] = target
                item["window"] = f"{first}-{last}"
                findings.append(item)

    report = {"model": MODEL, "targets": TARGETS, "findings": findings}
    (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    by_sev: dict[str, int] = {}
    for item in findings:
        key = str(item.get("severity", "?")).lower()
        by_sev[key] = by_sev.get(key, 0) + 1
    print("done:", len(findings), "findings", by_sev, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
