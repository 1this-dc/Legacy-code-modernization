"""Guarded inference.sh renderer for the nine AI plates.

This never runs unauthenticated. It checks `belt auth doctor` / `belt me`, then
runs the exact manifest inputs with the pinned app versions and downloads the
results into video-series/ai-renders/<shot>/.

    belt login
    python video-series/render_ai.py --estimate
    python video-series/render_ai.py
    python video-series/render_ai.py --shot F1-VEO-01
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "prompts" / "ai-shots.json"
OUT = ROOT / "ai-renders"


def belt() -> str | None:
    return shutil.which("belt") or shutil.which("infsh")


def call(cmd: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    print("$", " ".join(cmd), flush=True)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", help="single shot id, e.g. F1-VEO-01")
    ap.add_argument("--estimate", action="store_true", help="ask the provider for cost estimates; no render")
    ap.add_argument("--dry-run", action="store_true", help="print commands and inputs only")
    args = ap.parse_args()

    if not MANIFEST.exists():
        print(f"missing manifest: {MANIFEST}", file=sys.stderr)
        return 2
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cli = belt()
    if not cli:
        print("belt/infsh not found. Install the inference.sh CLI first.", file=sys.stderr)
        return 2

    # Auth gate: do not spend, upload, or call a model without a credential.
    # A dry run is allowed unauthenticated because it only prints local commands
    # and validates local inputs; it never calls the provider.
    if not args.dry_run:
        auth = call([cli, "me"], timeout=30)
        if auth.returncode != 0:
            print("\nBLOCKED: inference.sh has no active credential.\n", file=sys.stderr)
            print("Run `belt login` (device flow or API key), then retry.", file=sys.stderr)
            print((auth.stderr or auth.stdout).strip()[-1200:], file=sys.stderr)
            return 2
        print(auth.stdout.strip())
    else:
        print("DRY RUN: local inputs only; no provider call, upload or spend.\n")

    if args.estimate:
        bal = call([cli, "balance"], timeout=30)
        if bal.returncode == 0:
            print(bal.stdout.strip())
        for shot in manifest["shots"]:
            if args.shot and shot["id"] != args.shot:
                continue
            model = manifest["models"][shot["model"]]["app"]
            inp = ROOT / "ai-renders" / "inputs" / f"{shot['id']}.json"
            inp.parent.mkdir(parents=True, exist_ok=True)
            inp.write_text(json.dumps(shot["input"], indent=2) + "\n", encoding="utf-8")
            res = call([cli, "app", "run", model, "--estimate", "--input", str(inp)], timeout=120)
            print(shot["id"], res.stdout.strip() or res.stderr.strip())
        return 0

    shots = [s for s in manifest["shots"] if not args.shot or s["id"] == args.shot]
    if not shots:
        print(f"no shot matches {args.shot}", file=sys.stderr)
        return 2

    for shot in shots:
        input_obj = dict(shot["input"])
        # Resolve file fields to absolute local paths so the CLI uploads the
        # intended plate/audio regardless of the shell's cwd.
        for key in ("image", "audio", "last_frame", "video", "end_image"):
            if key in input_obj and isinstance(input_obj[key], str):
                p = ROOT / input_obj[key]
                if not p.exists():
                    print(f"{shot['id']}: missing input {key}: {p}", file=sys.stderr)
                    return 2
                input_obj[key] = str(p)
        shot_dir = OUT / shot["id"]
        shot_dir.mkdir(parents=True, exist_ok=True)
        inp = OUT / "inputs" / f"{shot['id']}.json"
        inp.parent.mkdir(parents=True, exist_ok=True)
        inp.write_text(json.dumps(input_obj, indent=2) + "\n", encoding="utf-8")
        model = manifest["models"][shot["model"]]["app"]
        cmd = [cli, "app", "run", model, "--input", str(inp), "--download", str(shot_dir), "-o", str(shot_dir / "result.json")]
        if args.dry_run:
            print("$", " ".join(cmd))
            continue
        try:
            res = call(cmd, timeout=1200)
        except subprocess.TimeoutExpired:
            print(f"{shot['id']}: timed out; check `belt task list`", file=sys.stderr)
            return 3
        receipt = {
            "shot": shot["id"],
            "model": model,
            "command": cmd,
            "returncode": res.returncode,
            "stdout": res.stdout[-8000:],
            "stderr": res.stderr[-4000:],
        }
        (shot_dir / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        if res.returncode != 0:
            print(res.stderr[-2500:], file=sys.stderr)
            return res.returncode
        print(f"{shot['id']}: {shot_dir}")
    print("done; review the plates before conforming them into the animatic.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
