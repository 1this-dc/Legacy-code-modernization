# X-Ray Field Films — 3 × 30s

A three-film B2B technical series for Fortune 500 VPs of Engineering. The through-line is **proof before production**: see the estate, prove the delta, keep the engine inside the perimeter.

**Series:** `hyperframes-creative` direction + `ai-video-generation` model plan  
**Format:** 3 × 30.00 s · 1920×1080 · 30 fps · 16:9 · H.264/AAC  
**Sample target:** Meridian National Bank, a fictional Fortune 500 composite. Not a real institution.

## Watch

| Film | File | Foley | Script |
|---|---|---|---|
| 01 — The $50M Mainframe Trap | `clips/XRAY_01_The_50M_Mainframe_Trap_30s.mp4` | `audio/foley-01.wav` | `scripts/01-the-50m-mainframe-trap.md` |
| 02 — Penny-for-Penny Proof | `clips/XRAY_02_Penny_for_Penny_Proof_30s.mp4` | `audio/foley-02.wav` | `scripts/02-penny-for-penny-proof.md` |
| 03 — Zero-Egress Air-Gapped AI | `clips/XRAY_03_Zero_Egress_Air_Gapped_AI_30s.mp4` | `audio/foley-03.wav` | `scripts/03-zero-egress-air-gapped-ai.md` |

**Storyboard book:** `storyboards/XRAY_Field_Films_Storyboards.pdf` (6 pages, 11×8.5 landscape, 2.27 MB)  
**Thumbnails:** `clips/*_thumb.jpg`  
**Cue sheets:** `audio/cues-01.json`, `cues-02.json`, `cues-03.json` (43 cues total)

## What is rendered, and what is not

| Layer | Status |
|---|---|
| 30-second cuts, 1920×1080, 30 fps | **Rendered** — H.264/AAC, exactly 30.00 s |
| Original foley / atmosphere stems | **Rendered** — 48 kHz, 16-bit stereo, 30.000 s each |
| Storyboard stills + 6-page board | **Rendered** — 18 stills, PDF + HTML |
| Timed scripts + shot direction | **Written** |
| Veo 3.1 / Kling v4 / OmniHuman plates | **Blocked** — `belt` has no credential on this host |
| Human voiceover | **Not recorded** — scripts are ready for a VO artist |

The cuts are **offline animatics**: kinetic type, real X-Ray snapshot data, a designed JUnit terminal, the air-gap diagram, AI-generated still plates and original foley. They are not presented as output from Veo, Kling or OmniHuman. The exact model shot manifest and a guarded renderer are included so the nine plates can be added after authentication without rebuilding the story.

## The three arguments

1. **The $50M Mainframe Trap** — the risk is not old COBOL; it is moving code you cannot see. The film opens on the empty chair and resolves into the live dependency graph (snapshot `a94d32f2…`; 3 programs, 9 nodes, 7 edges, dead code in amber).
2. **Penny-for-Penny Proof** — the auditor wants a delta, not a demo. A split terminal runs the 10,000-case **pilot corpus target**; the proof surface is `expected 53.27`, `actual 53.27`, `delta 0.00`, plus JUnit XML and an evidence hash.
3. **Zero-Egress Air-Gapped AI** — the model and the engine run inside the bank's perimeter. The cloud node is outside, the route is cut, and the terminal shows `0 packets captured`.

## Rebuild

Requirements: Python 3.13, Playwright with Microsoft Edge (`channel="msedge"`), NumPy/SciPy/Pillow, and the locally vendored `imageio-ffmpeg` binary in `video-series/.vendor`.

```bash
# 1. Synthesize the original foley stems and cue sheets
python video-series/render/audio.py

# 2. Render all three 30s cuts and capture the storyboard stills
python video-series/render/capture.py --film all

# 3. Build the illustrated 6-page storyboard board
python video-series/storyboards/build_board.py
```

Partial renders:

```bash
python video-series/render/capture.py --film 2
python video-series/render/capture.py --stills-only
python video-series/render/capture.py --film 1 --fps 30
```

The browser timeline is driven by `window.renderAt(t)`; there are no CSS animations in the capture path. Same timestamp, same frame. The video is encoded from piped JPEG frames at 30 fps, then muxed with the foley stem using `loudnorm=I=-16:TP=-3.0` and a 48 kHz AAC track. Encoded peaks measure below −2 dBTP.

## AI model plates

Manifest: `prompts/ai-shots.json` — 9 shots, all three models, pinned app versions.

```json
Veo 3.1       google/veo-3-1@7f787na0
Kling v4      klingai/video-v4@4q459ahe
OmniHuman 1.5 bytedance/omnihuman-1-5@3jbxhba2
```

Current blocker:

```text
$ belt auth doctor
✓ config      C:\Users\hoffspring\.inferencesh\config.json
✗ credential  none configured
```

Render path:

```bash
belt login
belt auth doctor
python video-series/render_ai.py --dry-run
python video-series/render_ai.py --estimate
python video-series/render_ai.py
```

- `render_ai.py --dry-run` validates local inputs and prints the nine commands without a credential or provider call; a real render refuses to run without a credential and never uploads or spends silently.
- Every shot writes to `ai-renders/<shot>/` with `result.json` and `receipt.json`.
- The exact per-shot inputs are in `ai-renders/inputs/` after `--estimate`.
- First-pass list-price estimate at published rates: **~$9.59** (3 × Veo 5 s @ $0.20/s, 3 × Kling 5 s @ $0.235/s, 3 × OmniHuman ~8.5 s @ $0.12/s). Budget ~$15 with one retry; confirm with the provider.
- `infsh/mmaudio` is retired (retired 2026-10-04), so foley is original synthesis, not a model call.
- The presenter portrait is a **synthetic persona** generated for this series. It is not a customer, employee or testimonial. The SAPI presenter WAVs are scratch timing tracks, not final voiceover.

## Claim discipline

- **$50,000,000 / 18 months / 1,000 dependencies** — illustrative scenario figures from the brief. The film labels the cost side “sample scenario” and the end card says “sample composite — illustrative scenario.”
- **10,000 cases** — a pilot corpus **target**, labelled on screen. The local snapshot is **4/4** at 100% parity and is disclosed on the evidence frame.
- **Graph counts** — real for the local snapshot: 3 programs, 9 nodes, 7 edges, `CBACT01C` dead, paragraph `9000-LEGACY-ADJUSTMENT` unreachable.
- **0 packets / build hash** — a designed proof surface for the sealed deployment; attach an actual packet capture and artifact hash before using it as a compliance artifact.
- **Sample bank** — Meridian National Bank is a fictional composite. No real institution, logo or customer is depicted.
- **AI plates** — not claimed as rendered. No plate is called “generated” until `render_ai.py` writes a successful receipt.

## Series design

- **Design philosophy:** “Grafted Continuum” — a mainframe trunk that keeps its system of record while new services are grafted on; the video system uses forest-black, warm paper, orange for risk, teal for verified, DB2 blue.
- **Type:** IBM Plex Serif for statements, Plex Sans for direction, Plex Mono for all counts, hashes, JUnit and terminal text. Sizes are video-scale: 60–150 px headlines, 18–31 px body/labels.
- **Rhythm:** hold → mechanical event → silence → proof → hold. Each film has 5–6 hard cuts, one dominant motion event, no generic neon or gradient text.
- **Sound:** original foley/atmosphere, 48 kHz stereo. Sub drone for institutional weight; clock and tape for the trap; keyboard/pass ticks for proof; airlock, relays and cable snap for the perimeter. Cue sheets are the edit source of truth.
- **No music track** is mixed; the stems are designed to sit under a human VO and can be re-balanced.

## File map

```text
video-series/
├── README.md
├── SERIES_BIBLE.md
├── clips/                     # 3 final MP4s + thumbnails
├── audio/                     # 3 foley WAVs + 3 cue sheets
├── assets/
│   ├── plates/                # 7 generated still plates
│   ├── product/               # live graph/overview JSON, UI captures
│   ├── audio/                 # scratch SAPI presenter WAVs
│   └── fonts/                 # Plex WOFF2
├── render/
│   ├── film.html              # deterministic 3-film composition
│   ├── capture.py             # frame pipe → H.264 → foley mux
│   ├── audio.py               # original foley synthesis
│   └── presenter_audio.ps1    # scratch SAPI reads
├── scripts/                   # 3 timed scripts
├── storyboards/               # PDF, board.html, 3 MD boards, 18 stills
├── prompts/ai-shots.json      # 9 model shots, pinned IDs
└── render_ai.py               # guarded inference.sh renderer
```

## Verification performed

- `ffmpeg -i`: all three files `Duration 00:00:30.00`, H.264 High, 1920×1080, 30 fps, AAC stereo 192 kb/s.
- Video frames inspected from the **encoded** files at 1.5, 5.5, 10.5, 16.5, 22 and 28 s in each film.
- Foley stems: 30.000 s, 48 kHz, 16-bit stereo, peak 0.86, non-silent RMS 0.046–0.058.
- Encoded mixes: 48 kHz stereo AAC; integrated loudness −19.1 / −19.0 / −19.9 LUFS; true peaks −2.2 / −2.1 / −2.5 dBTP (no clipping).
- Board: 6 pages, 792×612 pt landscape, 2.27 MB, cover + three film pages + model plan + claim/delivery page visually inspected.
- Renderer and board scripts exited 0; the only browser console 404 is `/favicon.ico` (not a content asset).
- Not done: human VO record, physical speaker audition, legal/brand review, customer data, actual AI model render, or a production packet capture.

## Known gaps / next pass

1. Record the three scripts with a human VO; the animatics currently carry type + foley only. The SAPI files are scratch and not mixed.
2. Authenticate `belt`, render the nine plates, review them for artifacts/identity, and conform them under the existing type/graph/terminal layers.
3. Replace the 10,000 target, illustrative hash and packet counts with measured pilot results and real receipts before an external results claim.
4. Legal/brand review of the sample-bank composite, rates, and synthetic presenter label.
