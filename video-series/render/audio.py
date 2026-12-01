"""Original foley + atmosphere stems for the X-Ray field films.

No external samples. Every sound is synthesized locally, then mixed to a
48 kHz / 16-bit stereo WAV. Cue sheets are written beside each stem so the
edit can be re-cut without guessing where a hit belongs.
"""
from __future__ import annotations

import json
import math
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48_000
DUR = 30.0
N = int(SR * DUR)
rng = np.random.default_rng(20261128)
OUT = Path(__file__).resolve().parents[1] / "audio"
OUT.mkdir(parents=True, exist_ok=True)


def t_axis(dur: float) -> np.ndarray:
    return np.arange(int(SR * dur)) / SR


def env(n: int, attack: float = 0.008, decay: float = 0.25, power: float = 2.0) -> np.ndarray:
    a = max(1, int(attack * SR))
    d = max(1, int(decay * SR))
    e = np.ones(n)
    if a < n:
        e[:a] = np.linspace(0, 1, a) ** 0.6
    if d < n:
        tail = np.linspace(1, 0, d) ** power
        e[-d:] *= tail
    return e


def noise(dur: float, cutoff: float = 900.0, highpass: float = 40.0) -> np.ndarray:
    n = int(SR * dur)
    x = rng.normal(0, 1, n)
    if highpass > 0:
        x = sosfilt(butter(2, highpass, btype="highpass", fs=SR, output="sos"), x)
    if cutoff > 0:
        x = sosfilt(butter(2, cutoff, btype="lowpass", fs=SR, output="sos"), x)
    return x / (np.max(np.abs(x)) + 1e-9)


def tone(dur: float, f0: float, f1: float | None = None, kind: str = "sine") -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = np.linspace(f0, f1 if f1 is not None else f0, n)
    phase = 2 * np.pi * np.cumsum(f) / SR
    if kind == "triangle":
        return 2 * np.abs(2 * ((phase / (2 * np.pi)) % 1) - 1) - 1
    if kind == "square":
        return np.sign(np.sin(phase))
    return np.sin(phase)


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    return sosfilt(butter(2, cutoff, btype="lowpass", fs=SR, output="sos"), x)


def place(buf: np.ndarray, at: float, sig: np.ndarray, gain: float = 0.2, pan: float = 0.0) -> None:
    """Mix a mono or stereo signal into the stereo buffer at `at` seconds."""
    if sig.ndim == 1:
        sig = np.column_stack([sig * (1 - max(0, pan) * 0.6), sig * (1 + min(0, pan) * 0.6)])
    i = int(at * SR)
    if i >= len(buf) or len(sig) == 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def thump(dur: float = 0.45, f0: float = 95, f1: float = 38, gain: float = 1.0) -> np.ndarray:
    s = tone(dur, f0, f1) * env(int(dur * SR), 0.004, dur * 0.95, 2.2)
    n = noise(dur, 180, 30) * env(int(dur * SR), 0.003, dur * 0.5, 3) * 0.25
    return (s + n) * gain


def click(dur: float = 0.055, freq: float = 160) -> np.ndarray:
    n = int(SR * dur)
    s = noise(dur, 6000, 700) * env(n, 0.001, dur, 5)
    s += tone(dur, freq, freq * 0.6) * env(n, 0.001, dur * 0.45, 4) * 0.4
    return s


def key_click() -> np.ndarray:
    a = click(0.05, 185) * 0.8
    b = click(0.03, 420) * 0.2
    n = max(len(a), len(b))
    out = np.zeros(n)
    out[: len(a)] += a
    out[: len(b)] += b
    return out


def tick(freq: float = 2800) -> np.ndarray:
    n = int(0.028 * SR)
    s = tone(0.028, freq, freq * 0.94) * env(n, 0.001, 0.026, 3)
    s += noise(0.028, 9000, 2500) * env(n, 0.001, 0.018, 4) * 0.15
    return s


def beep(freq: float = 880, dur: float = 0.16, gain: float = 0.25) -> np.ndarray:
    n = int(SR * dur)
    s = tone(dur, freq, freq) * env(n, 0.004, dur * 0.8, 1.8)
    return s * gain


def chime(root: float = 660, gain: float = 0.24) -> np.ndarray:
    dur = 1.4
    n = int(SR * dur)
    s = np.zeros(n)
    for mult, amp, dec in [(1, 1.0, 1.3), (1.5, 0.45, 0.9), (2.0, 0.3, 0.65), (2.5, 0.18, 0.45)]:
        s += tone(dur, root * mult, root * mult) * env(n, 0.004, dec, 2.4) * amp
    return s * gain


def servo(dur: float = 0.65, gain: float = 0.2) -> np.ndarray:
    n = int(SR * dur)
    s = tone(dur, 240, 55, "triangle") * env(n, 0.02, dur * 0.85, 1.6)
    s += noise(dur, 1400, 120) * env(n, 0.02, dur * 0.8, 2) * 0.25
    return s * gain


def riser(dur: float = 1.6, gain: float = 0.18) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    s = tone(dur, 70, 260) * (t / dur) ** 2
    s += noise(dur, 5000, 80) * (t / dur) ** 2.4 * 0.6
    return s * env(n, 0.02, dur * 0.4, 1.2) * gain


def airlock(gain: float = 0.32) -> np.ndarray:
    s = thump(0.7, 70, 30) * 0.8
    s += noise(0.7, 1200, 40) * env(int(0.7 * SR), 0.01, 0.55, 2) * 0.25
    return s * gain


def seal_clank() -> np.ndarray:
    n = int(0.55 * SR)
    s = thump(0.55, 150, 48) * 0.4
    s += noise(0.55, 5000, 500) * env(n, 0.002, 0.3, 4) * 0.25
    s += tone(0.55, 1850, 1720) * env(n, 0.002, 0.45, 3) * 0.09
    return s


def snare_snap() -> np.ndarray:
    n = int(0.25 * SR)
    s = noise(0.25, 8000, 1200) * env(n, 0.001, 0.18, 3)
    s += thump(0.25, 160, 55) * 0.4
    return s * 0.55


def lock_clunk() -> np.ndarray:
    n = int(0.3 * SR)
    s = thump(0.3, 110, 42) * 0.7
    s += noise(0.3, 3000, 600) * env(n, 0.001, 0.12, 4) * 0.4
    c = click(0.04, 2300) * 0.15
    s[: len(c)] += c
    return s


def bed(dur: float = 30.0, freq: float = 43.0, gain: float = 0.11) -> np.ndarray:
    n = int(SR * dur)
    t = np.arange(n) / SR
    s = tone(dur, freq, freq * 0.995, "sine") * 0.7
    s += tone(dur, freq * 2.01, freq * 2.0) * 0.25
    s += noise(dur, 260, 18) * 0.4
    breathe = 0.82 + 0.18 * np.sin(2 * np.pi * t / 9.0)
    return s * breathe * gain


def room(dur: float = 30.0, gain: float = 0.025) -> np.ndarray:
    return noise(dur, 1200, 55) * gain


def air(dur: float = 30.0, gain: float = 0.04) -> np.ndarray:
    return noise(dur, 900, 60) * gain


def finish(buf: np.ndarray, fade_in: float = 0.25, fade_out: float = 0.9) -> np.ndarray:
    buf = lowpass(buf, 15000)
    n = buf.shape[0]
    fi = int(fade_in * SR)
    fo = int(fade_out * SR)
    if fi:
        buf[:fi] *= np.linspace(0, 1, fi)[:, None] ** 0.5
    if fo:
        buf[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5
    peak = float(np.max(np.abs(buf)))
    if peak > 0:
        buf = buf / peak * 0.86
    return np.column_stack([buf[:, 0], buf[:, 1]]) if buf.ndim == 1 else buf


def write(name: str, buf: np.ndarray) -> Path:
    path = OUT / name
    pcm = (np.clip(buf, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


CUE_SHEETS: dict[str, list[dict]] = {
    "01": [
        {"t": 0.0, "name": "room_tone", "desc": "empty operations room; low ventilation bed"},
        {"t": 0.6, "name": "clock", "desc": "single clock tick under the hook"},
        {"t": 3.2, "name": "retirement_riser", "desc": "low rise into the retirement line"},
        {"t": 4.0, "name": "clock_sparse", "desc": "sparse tick pattern; time running out"},
        {"t": 8.0, "name": "tape_servo", "desc": "mainframe tape servo and paper feed on the $50M cut"},
        {"t": 8.15, "name": "cost_thump", "desc": "weighted low hit under the number"},
        {"t": 10.8, "name": "paper", "desc": "continuous-feed printout movement"},
        {"t": 14.0, "name": "snap_silence", "desc": "dependency snap; room drops to near-silence"},
        {"t": 14.45, "name": "pulse", "desc": "sub pulse under the trap copy"},
        {"t": 19.0, "name": "graph_reveal", "desc": "relay clunk and low reveal on the graph cut"},
        {"t": 19.35, "name": "node_pop_1", "desc": "first graph node"},
        {"t": 19.62, "name": "node_pop_2", "desc": "second graph node"},
        {"t": 19.89, "name": "node_pop_3", "desc": "third graph node"},
        {"t": 20.16, "name": "node_pop_4", "desc": "fourth graph node"},
        {"t": 20.43, "name": "node_pop_5", "desc": "fifth graph node"},
        {"t": 20.70, "name": "node_pop_6", "desc": "sixth graph node"},
        {"t": 20.97, "name": "node_pop_7", "desc": "seventh graph node"},
        {"t": 21.24, "name": "node_pop_8", "desc": "eighth graph node"},
        {"t": 21.51, "name": "node_pop_9", "desc": "ninth graph node; dead-code accent"},
        {"t": 26.0, "name": "verified_chime", "desc": "clean verified chime under the CTA"},
    ],
    "02": [
        {"t": 0.0, "name": "terminal_hum", "desc": "green terminal and rain bed"},
        {"t": 0.7, "name": "keyboard", "desc": "single mechanical key under the hook"},
        {"t": 3.0, "name": "run_start", "desc": "hard cut; keyboard burst begins the run"},
        {"t": 3.2, "name": "test_ticks", "desc": "accelerating pass ticks through the test count"},
        {"t": 8.2, "name": "green_wash", "desc": "soft chime and airy green wash"},
        {"t": 9.0, "name": "diff_stamp", "desc": "ledger stamp; the delta panel lands"},
        {"t": 11.2, "name": "cent_tick", "desc": "small metallic cent tick on 53.27"},
        {"t": 16.0, "name": "evidence_stamp", "desc": "hard evidence seal and low thump"},
        {"t": 17.1, "name": "junit_ticks", "desc": "sparse clean ticks; XML/evidence lines"},
        {"t": 23.0, "name": "proof_chime", "desc": "clean chime under the proof CTA"},
    ],
    "03": [
        {"t": 0.0, "name": "airlock_thud", "desc": "sealed door thud; server fan bed"},
        {"t": 1.3, "name": "seal_metal", "desc": "metal seal on the zero-egress stamp"},
        {"t": 3.0, "name": "perimeter_cut", "desc": "hard cut; cable snap and near-silence"},
        {"t": 4.6, "name": "route_cut", "desc": "outbound route is cut; alarm falls away"},
        {"t": 5.2, "name": "no_route", "desc": "NO ROUTE lock clunk"},
        {"t": 9.0, "name": "module_lock_1", "desc": "COBOL parser locks into the perimeter"},
        {"t": 9.55, "name": "module_lock_2", "desc": "graph locks"},
        {"t": 10.1, "name": "module_lock_3", "desc": "harness locks"},
        {"t": 10.65, "name": "module_lock_4", "desc": "Spring codegen locks; low pulse"},
        {"t": 16.0, "name": "packet_keys", "desc": "terminal keys; packet capture"},
        {"t": 17.0, "name": "zero_ticks", "desc": "clean empty packet ticks; nothing crosses"},
        {"t": 18.0, "name": "seal_stamp", "desc": "heavy seal stamp on the evidence terminal"},
        {"t": 23.0, "name": "verified_chime", "desc": "verified chime under the final CTA"},
    ],
}


def film1() -> np.ndarray:
    b = np.zeros((N, 2))
    place(b, 0.0, room(30, 0.06), 1.0)
    place(b, 0.0, bed(30, 43, 0.10), 1.0)
    place(b, 0.6, tick(2400), 0.025, -0.2)
    place(b, 1.6, tick(2300), 0.016, -0.2)
    place(b, 2.4, tick(2350), 0.010, -0.2)
    place(b, 3.2, riser(1.4, 0.18), 1.0)
    place(b, 3.2, thump(0.55, 80, 34), 0.34)
    for i, tt in enumerate([3.8, 4.8, 5.9, 6.9, 7.5]):
        place(b, tt, tick(2600 + i * 20), 0.018, 0.1)
    place(b, 8.0, servo(0.8, 0.24), 1.0, -0.25)
    place(b, 8.05, thump(0.75, 82, 30), 0.62)
    place(b, 8.3, noise(0.6, 1400, 120) * 0.08, 1.0)
    place(b, 10.8, noise(0.9, 2200, 500) * env(int(0.9 * SR), 0.06, 0.7, 2) * 0.08, 1.0)
    place(b, 14.0, snare_snap(), 0.75, 0.2)
    place(b, 14.08, thump(0.5, 60, 28), 0.4)
    place(b, 14.7, tone(2.0, 38, 38) * env(int(2.0 * SR), 0.4, 1.5, 1.5) * 0.12, 1.0)
    place(b, 19.0, thump(0.8, 70, 30), 0.55)
    place(b, 19.0, click(0.08, 90) * 0.5, 0.4)
    for i, tt in enumerate([19.35 + i * 0.27 for i in range(9)]):
        place(b, tt, click(0.06, 180 + i * 22) * 0.5, 0.16, -0.5 + i * 0.12)
    place(b, 21.4, beep(1040, 0.1, 0.08), 0.25)
    place(b, 26.0, chime(660, 0.28), 0.9)
    return finish(b)


def film2() -> np.ndarray:
    b = np.zeros((N, 2))
    place(b, 0.0, room(30, 0.045), 1.0)
    place(b, 0.0, bed(30, 48, 0.075), 1.0)
    place(b, 0.0, noise(30, 400, 100) * 0.035, 1.0)
    place(b, 0.7, key_click(), 0.35)
    place(b, 3.0, thump(0.4, 90, 42), 0.35)
    for i in range(36):
        tt = 3.15 + i * 0.145
        place(b, tt, key_click(), 0.11 + (i % 3) * 0.01, -0.25 + (i % 5) * 0.1)
    for i in range(22):
        tt = 3.27 + i * 0.21
        place(b, tt, tick(2600 + (i % 4) * 160), 0.012, 0.3 + (i % 3) * 0.1)
    place(b, 8.2, chime(880, 0.22), 0.8)
    place(b, 8.2, noise(0.7, 4000, 200) * env(int(0.7 * SR), 0.02, 0.5, 2) * 0.12, 1.0)
    place(b, 9.0, thump(0.55, 100, 38), 0.55)
    place(b, 9.0, click(0.05, 300), 0.4)
    place(b, 11.2, tone(0.3, 2400, 2300) * env(int(0.3 * SR), 0.002, 0.25, 3) * 0.12, 0.23)
    place(b, 16.0, thump(0.7, 75, 32), 0.5)
    place(b, 16.0, seal_clank() * 0.5, 0.4)
    for i, tt in enumerate([16.9, 17.15, 17.4, 17.65, 17.9]):
        place(b, tt, tick(2100 + i * 90), 0.012, 0.35)
    place(b, 23.0, chime(720, 0.28), 0.9)
    return finish(b)


def film3() -> np.ndarray:
    b = np.zeros((N, 2))
    place(b, 0.0, room(30, 0.04), 1.0)
    place(b, 0.0, air(30, 0.055), 1.0)
    place(b, 0.0, bed(30, 40, 0.065), 1.0)
    place(b, 0.15, airlock(0.55), 1.0)
    place(b, 1.3, seal_clank(), 0.55)
    place(b, 3.0, snare_snap(), 0.65, -0.2)
    place(b, 3.0, thump(0.35, 70, 30), 0.3)
    place(b, 3.15, tone(1.2, 60, 30) * env(int(1.2 * SR), 0.01, 1.0, 2) * 0.06, 1.0)
    place(b, 4.6, servo(0.55, 0.14), 1.0)
    place(b, 5.15, lock_clunk(), 0.6)
    place(b, 5.3, beep(320, 0.12, 0.08), 0.25)
    for i, tt in enumerate([9.05, 9.6, 10.15, 10.7]):
        place(b, tt, lock_clunk(), 0.24 + i * 0.02, -0.2 + i * 0.13)
    place(b, 11.0, tone(2.0, 36, 36) * env(int(2.0 * SR), 0.5, 1.4, 1.2) * 0.09, 1.0)
    for i in range(14):
        place(b, 16.1 + i * 0.23, key_click(), 0.16, -0.1 + (i % 4) * 0.06)
    for i in range(8):
        place(b, 16.8 + i * 0.26, tick(2900), 0.012, 0.4)
    place(b, 18.0, thump(0.7, 80, 30), 0.55)
    place(b, 18.0, seal_clank(), 0.55)
    place(b, 18.55, beep(1320, 0.18, 0.1), 0.2)
    place(b, 23.0, chime(620, 0.28), 0.9)
    return finish(b)


if __name__ == "__main__":
    for key, cue in CUE_SHEETS.items():
        path = OUT / f"cues-{key}.json"
        path.write_text(json.dumps({"film": key, "duration": DUR, "sample_rate": SR, "cues": cue}, indent=2) + "\n", encoding="utf-8")
    write("foley-01.wav", film1())
    write("foley-02.wav", film2())
    write("foley-03.wav", film3())
    print("wrote", *(p.name for p in sorted(OUT.glob("*.wav"))))
