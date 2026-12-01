"""Frame-accurate renderer for the three X-Ray field films.

Usage:
    python video-series/render/capture.py --film all
    python video-series/render/capture.py --film 1 --fps 30
    python video-series/render/capture.py --stills-only

The browser timeline is driven explicitly; CSS animations are not used. This
makes the same frame at the same timestamp every run. Video is encoded with
the local imageio-ffmpeg binary, then muxed with the original foley WAV.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
sys.path.insert(0, str(ROOT / ".vendor"))
import imageio_ffmpeg  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

FILMS = {
    "1": {
        "slug": "XRAY_01_The_50M_Mainframe_Trap",
        "title": "The $50M Mainframe Trap",
        "stills": [1.8, 5.6, 10.5, 16.2, 22.0, 28.0],
    },
    "2": {
        "slug": "XRAY_02_Penny_for_Penny_Proof",
        "title": "Penny-for-Penny Proof",
        "stills": [1.8, 4.0, 7.5, 11.0, 17.5, 28.0],
    },
    "3": {
        "slug": "XRAY_03_Zero_Egress_Air_Gapped_AI",
        "title": "Zero-Egress Air-Gapped AI",
        "stills": [1.8, 5.7, 11.0, 14.5, 18.0, 28.0],
    },
}


def serve() -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def ffmpeg_bin() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[-4000:])


def render_film(browser, port: int, number: str, fps: int, out_dir: Path) -> Path:
    meta = FILMS[number]
    silent = out_dir / ".work" / f"{number}-silent.mp4"
    final = out_dir / f"{meta['slug']}_30s.mp4"
    silent.parent.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    width, height = 1920, 1080
    frames = int(30 * fps)
    ffmpeg = ffmpeg_bin()
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-metadata", f"title=X-Ray Field Film {number} — {meta['title']}",
        "-metadata", "artist=X-Ray Programs Office",
        "-metadata", "comment=Sample composite. Illustrative scenario.",
        str(silent),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
    page.goto(f"http://127.0.0.1:{port}/render/film.html?film={number}", wait_until="networkidle")
    page.wait_for_function("window.__ready === true")
    page.wait_for_function("window.__graphReady === true", timeout=10_000)
    page.wait_for_timeout(400)
    try:
        for i in range(frames):
            t = i / fps
            page.evaluate(f"window.renderAt({t:.6f})")
            shot = page.screenshot(type="jpeg", quality=92)
            assert proc.stdin is not None
            proc.stdin.write(shot)
            if i % 90 == 0:
                print(f"  film {number}: {i:4d}/{frames} frames ({t:5.2f}s)", flush=True)
    finally:
        assert proc.stdin is not None
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        code = proc.wait()
        page.close()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed for film {number}:\n{err[-4000:]}")

    foley = ROOT / "audio" / f"foley-{number.zfill(2)}.wav"
    assert foley.exists(), f"missing {foley}"
    mux = [
        ffmpeg, "-y", "-loglevel", "error",
        "-i", str(silent), "-i", str(foley),
        "-filter_complex", "[1:a]loudnorm=I=-16:TP=-3.0:LRA=11[a]",
        "-map", "0:v:0", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        "-metadata", f"title=X-Ray Field Film {number} — {meta['title']}",
        "-metadata", "artist=X-Ray Programs Office",
        "-metadata", "comment=Sample composite. Illustrative scenario.",
        str(final),
    ]
    run_ffmpeg(mux)
    thumb = out_dir / f"{meta['slug']}_thumb.jpg"
    run_ffmpeg([ffmpeg, "-y", "-loglevel", "error", "-ss", "1.8", "-i", str(final), "-frames:v", "1", "-q:v", "2", str(thumb)])
    return final


def capture_stills(browser, port: int) -> None:
    stills_root = ROOT / "storyboards" / "stills"
    for number, meta in FILMS.items():
        folder = stills_root / f"film-{number}"
        folder.mkdir(parents=True, exist_ok=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto(f"http://127.0.0.1:{port}/render/film.html?film={number}", wait_until="networkidle")
        page.wait_for_function("window.__ready === true")
        page.wait_for_function("window.__graphReady === true", timeout=10_000)
        page.wait_for_timeout(400)
        for i, t in enumerate(meta["stills"], start=1):
            page.evaluate(f"window.renderAt({t})")
            page.screenshot(path=str(folder / f"frame-{i:02d}-at-{t:04.1f}s.png"))
        page.close()
        print(f"  stills: film {number} -> {folder}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", choices=["1", "2", "3", "all"], default="all")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--stills-only", action="store_true")
    ap.add_argument("--skip-stills", action="store_true")
    args = ap.parse_args()
    out_dir = ROOT / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    httpd, port = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge")
            if not args.stills_only:
                names = list(FILMS) if args.film == "all" else [args.film]
                for number in names:
                    print(f"rendering film {number} at {args.fps} fps", flush=True)
                    final = render_film(browser, port, number, args.fps, out_dir)
                    print(f"  -> {final.relative_to(PROJECT)}", flush=True)
            if not args.skip_stills:
                capture_stills(browser, port)
            browser.close()
    finally:
        httpd.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
