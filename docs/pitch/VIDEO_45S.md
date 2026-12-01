# X-Ray — 45s Launch & Investor Film

**Strategy line:** This film tells a bank CTO that X-Ray turns a fifty-million-dollar, eighteen-month proof exercise into a deterministic pipeline whose output is verified *before* it ships.

- **Audience:** CTO / Head of Core Banking Modernization / transformation CFO. They have heard every modernization pitch. They are not impressed by AI; they are afraid of being wrong in production.
- **Single message:** the cost of migration is proof, and proof is now mechanical.
- **Register:** central-bank documentary. Measured, low, unhurried. No "revolutionary", no exclamation, no smiling stock people.
- **Runtime:** 45.0s · 104 spoken words at 2.3 words/sec, leaving 4.2s of deliberate silence.

---

## 1. Palette — "Audit Ledger"

Warm-editorial ground, oxblood for cost, verified green for proof. Colour carries meaning; it is never decorative.

| Token | Hex | Role | Screen share |
|---|---|---|---|
| Paper | `#F3F1EB` | Ground for all light frames | ~55% |
| Ink | `#131A17` | Type, rules, code | ~25% |
| Oxblood | `#7A2E2A` | Cost, exposure, the $50M | ~8% |
| Amber | `#A9701A` | Manual effort, legacy, drift | ~5% |
| Verified | `#1E5B4F` | Parity, pass, signed-off | ~5% |
| Rule | `#CFC8B8` | Hairlines, ledger grid | ~2% |

Dark frames (F1, F6) invert: Ink ground, Paper type, Oxblood and Verified as the only chroma. Contrast: Ink on Paper 14.8:1, Paper on Ink 14.8:1, Oxblood on Paper 7.4:1, Verified on Paper 7.1:1 — all above AAA body text.

## 2. Typography

IBM Plex throughout — the same faces the product ships, so the film and the demo read as one artifact.

- **Display:** Plex Serif 400/600, tight leading (0.95), optical size by frame width.
- **Interface / labels:** Plex Sans 400/600, +4% tracking on caps labels.
- **Evidence:** Plex Mono 400 for every code line, figure, hash and percentage. Numbers are always monospaced: proof looks like a ledger, not a headline.

## 3. Rhythm

`hold — build — SNAP — dense-hold — SNAP — hold — close`

Two hard accents only: the product reveal (F3) and the parity figure (F5). Everything between them is slow. A 45-second film with five accents reads as noise; with two, it reads as authority.

Transitions: hard cut on every code frame (percussion), one 0.4s light-leak into F3, one 0.25s blur-through into F5, cut to black on the last word.

---

## 4. Narration script

Voice: one narrator, low and close, no smile. Record dry, 48 kHz, −23 LUFS before master.

| # | In | Out | Words | Script |
|---|---|---|---|---|
| 1 | 0.0 | 6.0 | 12 | "Banks still spend fifty million dollars migrating COBOL. Most of it buys proof." |
| 2 | 6.4 | 12.0 | 15 | "Eighteen months of parallel runs and consultants — just to prove the numbers didn't move." |
| 3 | 12.6 | 19.5 | 17 | "X-Ray reads the whole program — every paragraph, every COMP-3 field — and lowers it to an explicit representation." |
| 4 | 19.9 | 26.6 | 16 | "Money never touches a float. Each PIC clause carries its rounding mode into BigDecimal, rule by rule." |
| 5 | 27.2 | 34.2 | 18 | "Then a reference interpreter runs your batch, and the generated Spring service has to match it. Cent for cent." |
| 6 | 34.8 | 39.6 | 14 | "Sealed inside your perimeter. No egress. No CDN. Your source never leaves the building." |
| 7 | 40.2 | 45.0 | 12 | "Fifty million dollars of manual proof, compressed into a pipeline you can audit." |

Numbers are spoken, not read as symbols: "fifty million dollars", "cent for cent", "Spring" as one word. Exact figures live on screen where the eye can hold them.

---

## 5. Storyboard

| Frame | Time | Beat | On screen | Motion | Audio | Why |
|---|---|---|---|---|---|---|
| **01 Ledger, closed** | 0.0–6.0 | Hook | Near-black frame. A single real COBOL line types on in Plex Mono, Paper on Ink: `COMPUTE WS-TOTAL-INT ROUNDED = WS-DAILY-INT-CALC * 30`. Below it, a thin oxblood rule draws left→right and a counter stamps **$50,000,000**. | `typewriter` on the code; rule DRAWS at 2.0s; figure STAMPS at 4.2s with 1px settle. | Room tone only. Keystroke ticks. A low sub hit on the stamp. | Puts the stake on screen in the viewer's own currency before naming the product. |
| **02 The proof tax** | 6.0–12.0 | Story | Paper ground. A grid of 18 month-cells draws in; 14 of them fill oxblood, the remainder amber. A mono legend: `TRANSLATION 30% · VERIFICATION 70%`. | Cells FILL in a left-to-right wave, 40ms stagger; the split bar WIPES. | Paper rustle, a single dry pen scratch per cell. | Names the real cost — verification — before the product appears, so the reveal answers a stated problem. |
| **03 X-Ray** | 12.0–19.5 | Reveal | The real dashboard, full-bleed: dependency graph settling into place, 9 nodes / 7 edges, `CBACT01C` flagged dead in oxblood. Overlay label: **X-RAY**. | Light-leak transition in; graph nodes LOCK IN with 30ms stagger; dead node PULSES once. | Light-leak whoosh, then a clean mechanical latch on each node. | The hero shot is the actual product, not a rendering of it. A viewer who asks "does it work" is already looking at it working. |
| **04 The math** | 19.5–26.6 | Mechanism | Split frame. Left: `PIC S9(9)V99 COMP-3` and `ROUNDED`. Right: the emitted Java — `RoundingMode.HALF_UP`, `BigDecimal`, `@Service`. A hairline connects the PIC clause to the `RoundingMode` token; `float` appears once and is struck through in oxblood. | Code SLIDES in from the right; the connector DRAWS; the strike-through CUTS. | Two soft keyboard ticks, one chalk strike. | Answers the one question a bank architect always asks: where does the rounding live. |
| **05 The oracle** | 26.6–34.2 | Proof | Return to the real dashboard, parity view. Four rows tick from amber to Verified green. The figure **100.00%** counts up and lands. Mono caption: `4/4 rows · oracle = mainframe`. | Blur-through in; rows flip in sequence; the percentage COUNTS UP over 0.6s and locks. | Four ascending ticks, then silence for 400ms after the figure lands. | The silence is the claim: nothing else to say once parity is on screen. |
| **06 The seal** | 34.2–39.6 | Trust | Dark frame. A single hairline rectangle (the appliance) draws around a block of Paper-coloured code. Three labels appear outside it and are each refused: `EGRESS`, `CDN`, `TELEMETRY` — struck through in oxblood. | Rectangle DRAWS itself closed; labels FADE in and are STRUCK one by one. | Three dry strikes, then room tone. | Security is shown as a boundary, not asserted as a badge. |
| **07 The number** | 39.6–45.0 | Close | Paper ground. The oxblood $50,000,000 from F1 returns at half scale, then is overwritten by a mono line: `→ 4 weeks · 25 programs · signed audit pack`. Wordmark **X-RAY** and the line "Proof, before production." | Counter CROSSES OUT; replacement TYPES ON; wordmark FADES up last. | Pen scratch, single low piano note, tail to silence. | Returns to the opening stake and closes it. No CTA button — the next step is a pilot conversation, not a signup. |

---

## 6. Asset production

**Rule: the product is never AI-generated.** Frames 03, 04 and 05 are real screen capture from the running appliance, because invented UI text is the fastest way to lose a technical audience. Generative models supply only abstract and physical B-roll.

### 6.1 Generative B-roll (Veo 3.1 / Kling v4)

| ID | Frame | Model | Prompt |
|---|---|---|---|
| B1 | 01 | `google/veo-3-1` | "Extreme macro, a single line of printed monospace text on warm off-white cotton paper, shallow depth of field, slow lateral dolly, soft window light from the left, dust motes, no camera shake, muted warm grade, 4k, cinematic" |
| B2 | 02 | `klingai/video-v4` | "Overhead shot of an accountant's desk, stacks of fanfold green-bar printout and a mechanical calculator, hands out of frame, slow push-in, warm tungsten, film grain, muted oxblood and amber palette, no people, 1080p" |
| B3 | 03 (underlay) | `google/veo-3-1` | "Abstract slow motion of fine ink diffusing in clear water against warm paper-coloured background, macro, backlit, extremely slow, elegant, no bubbles, muted, 4k" |
| B4 | 06 | `klingai/video-v4` | "A sealed brushed-steel equipment rack in a dark data centre, single warm status LED, very slow orbital camera move, volumetric haze, deep shadows, no logos, no text, cinematic, 1080p" |
| B5 | 07 | `google/veo-3-1` | "Macro of a fountain pen crossing out a figure on ledger paper, ink absorbing into the fibres, single continuous slow move, warm light, shallow focus, muted palette, 4k" |

Run (once `belt login` is complete):

```bash
belt app run google/veo-3-1 --input '{"prompt":"<B1 prompt>","duration":6,"resolution":"1080p"}'
belt app run klingai/video-v4 --input '{"prompt":"<B2 prompt>","duration":5}'
```

### 6.2 Real UI capture

Capture at 2560×1440, 60 fps, cursor hidden, no window chrome:

1. `python -m xray serve --snapshot build/snap --java build/java --port 8017`
2. Graph view — let the layout settle 2s, then hover the dead node once.
3. Inspector — select `CBACT04C`, scroll the rule pane to the `ROUNDED` rule, hold 3s.
4. Parity — switch tabs, hold 4s on `100.00%`.

Playwright can drive this deterministically (`scripts/e2e_browser.py` already proves the selectors); record with the same channel at a fixed viewport so takes are repeatable.

### 6.3 Foley

`infsh/mmaudio` per clip, then hand-tune in the edit:

| Cue | Source | Prompt |
|---|---|---|
| Keystrokes, paper | B1, B2 | "single keystroke on a mechanical typewriter, close, dry; paper sliding on a desk" |
| Latch | F3 | "small precision mechanical latch, single click, no reverb" |
| Strikes | F6 | "pen striking through paper, three times, dry, close" |

```bash
belt app run infsh/mmaudio --input '{"video_input":"<clip-url>","prompt":"<cue prompt>"}'
```

### 6.4 Master

- 3840×2160 master, 23.976 fps, ProRes 422 HQ; 1080p H.264 delivery; 1080×1920 cutdown for social.
- Loudness −14 LUFS integrated, true peak −1 dBTP; VO always 4 dB above bed.
- Burned captions on the social cut only; SRT alongside the master.
- Every figure on screen must trace to a line in this repository or a test run. No customer logos, no invented benchmarks.

## 7. What the film does not claim

No estate-scale throughput, no compiled-and-executed Java benchmarks, no CICS/online coverage — none of those are proven yet, and a CTO who catches one inflated number discounts the other forty-five seconds. The film sells the mechanism and the proof discipline; the pilot sells the scale.
