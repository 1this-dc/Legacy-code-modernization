# X-Ray Field Films — Series Bible

## 1. The bet

A Fortune 500 VP of Engineering does not need another “modernize your mainframe” pitch. They need a way to see the blast radius before they approve the first cut, prove the new service still matches the old ledger, and keep the whole engine inside their own perimeter.

So the series does not sell a rewrite. It sells **proof before production**.

The three films are a single argument in three movements:

1. **See the estate** — *The $50M Mainframe Trap.* The dangerous code is the code nobody can explain. X-Ray makes the whole dependency estate visible.
2. **Prove the delta** — *Penny-for-Penny Proof.* The mainframe is the oracle. The Java service has to match it field by field, with a replayable receipt.
3. **Keep it inside** — *Zero-Egress Air-Gapped AI.* The model and the engine run inside the bank's firewall. Zero is verifiable.

The films are designed to be watched in sequence, but each stands alone as a 30-second hook.

## 2. Audience and tone

- **Primary:** VP of Engineering / platform owner at a Fortune 500 bank or insurer with z/OS, COBOL, CICS and DB2.
- **Secondary:** CIO, CISO, audit/controls, enterprise architecture.
- **Tone:** unsentimental, technical, evidence-first. No “AI magic,” no fear-mongering, no stock footage of shaking hands. The viewer should feel that the narrator has been in the machine room.
- **Register:** a field film, not a keynote. The images are institutional noir; the copy is plain; the numbers are receipts.

## 3. Format and rhythm

- 3 × 30.00 s, 1920×1080, 30 fps, 16:9.
- 5–6 hard cuts per film; one dominant motion event per film:
  - Film 01: the graph reveal.
  - Film 02: the green wash / delta lock.
  - Film 03: the route cut / perimeter lock.
- Motion is mechanical and controlled: 2–7% plate push, hard cuts, type that snaps rather than floats, terminal lines that type on. No swooshes, no spinning logos, no gradient text.
- The edit leaves room for a human VO at ~2.3–2.5 words/sec. The current cuts are VO-free animatics; scripts are timed for recording.

## 4. Visual system

### Palette

| Token | Hex | Job |
|---|---|---|
| Forest black | `#09110e` / `#0b1612` | Ground; institutional weight, not pure black |
| Warm paper | `#f2ede1` | Type, storyboard pages, receipts |
| Risk orange | `#e25a2c` / `#ff7b45` | The trap, the cost, the severed route |
| Verified teal | `#38a58a` / `#62d2b3` | Passing tests, sealed perimeter, graph health |
| DB2 blue | `#4f91a8` | Copybook edges, DB2/table references |
| Amber | `#d9a24a` | Dead code, unreachable paragraphs, warnings |
| Muted sage | `#8fa39a` | Metadata, counts, secondary labels |

No cyan-on-dark default, no purple gradient, no full-screen linear gradient. Glows are radial and localized; grain and scanlines sit over the image, not instead of it.

### Type

- **Plex Serif 600** for the statements. It carries institutional authority without looking like a law firm.
- **Plex Sans 400** for direction and body.
- **Plex Mono 400** for every count, hash, JUnit line, timestamp and model label. Data must look like a receipt.
- Headlines: 60–150 px; labels: 13–18 px; mono microcopy: 10–13 px. The top/bottom chrome is deliberately quieter than the content.

### Composition

- Anchor type to the left or bottom; use the right side for the machine (graph, terminal, perimeter).
- Every frame has a background layer (plate/ghost/grid), a midground (the argument) and foreground metadata (timecode, hash, model chip).
- The product UI is never faked when real data exists. Film 01’s graph is built from `/api/graph` snapshot `a94d32f2…`. Film 02’s terminal uses real fixture values. The 10,000 count is explicitly a target, not a measured run.
- The **empty chair** is the human stake; the **graph** is the product; the **delta** is the proof; the **sealed door** is the security model.

## 5. Film-by-film direction

### 01 — The $50M Mainframe Trap

- **Hook:** “The most dangerous COBOL is the code nobody can explain.”
- **World:** an overnight NOC after the person has left. Amber consoles, cold forest shadows, one chair turned away.
- **Turn:** the cost is not the rewrite; it is the invisible dependency graph. The film moves from paper/tape to the live graph.
- **Proof:** actual snapshot graph; dead code in amber; counts in mono.
- **CTA:** “See the estate. Then make the first safe cut.”

### 02 — Penny-for-Penny Proof

- **Hook:** “Your auditors don't want a demo. They want a delta.”
- **World:** a split lab: COBOL job log on the left, JUnit runner on the right. The divider is the audit boundary.
- **Turn:** the green wash is not the proof; the evidence pack is.
- **Proof:** `53.27 = 53.27`, delta `0.00`; JUnit XML; evidence hash; target label.
- **CTA:** “That's penny-for-penny proof. Before production.”

### 03 — Zero-Egress Air-Gapped AI

- **Hook:** “Your code never leaves the building. Neither does the model.”
- **World:** a sealed bank server room; a private perimeter diagram; a local appliance.
- **Turn:** the cloud node is outside, the route is cut, and the terminal shows zero.
- **Proof:** `0 packets captured`; build hash; sealed stamp.
- **CTA:** “Air-gapped by architecture. Auditable by default.”

## 6. Model plan

| Model | App ID | Use | Constraint |
|---|---|---|---|
| Veo 3.1 | `google/veo-3-1@7f787na0` | Empty NOC, glass lab, sealed door; 5 s image-to-video plates | Silent, 1080p, no people, no text |
| Kling v4 | `klingai/video-v4@4q459ahe` | Tape/COBOL macro, terminal keys, sealed appliance; 5 s plates | 1080p, controlled drift, no readable text |
| OmniHuman 1.5 | `bytedance/omnihuman-1-5@3jbxhba2` | Synthetic principal-engineer inserts; ~8.5 s audio-driven | Audio <15 s; synthetic persona label |

- All model shots are **background or insert plates**. The argument is carried by the type, the live graph, the terminal and the foley. The models do not generate the proof.
- The exact prompts and inputs are in `prompts/ai-shots.json`; the guarded renderer is `render_ai.py`.
- **Current status:** no inference.sh credential on this host, so no model plate is claimed as rendered. The offline animatic is the review cut.
- `infsh/mmaudio` is retired; foley is original synthesis.

## 7. Sound design

- 48 kHz stereo, 30.000 s stems; cue sheets in `audio/`.
- Film 01: room tone, clock, tape servo, paper, snap/silence, graph relay/node pops, chime.
- Film 02: terminal hum, keyboard burst, accelerating pass ticks, green wash, ledger stamp, XML ticks, chime.
- Film 03: airlock thud, server fan, cable snap, NO ROUTE lock, four module locks, packet keys, seal stamp, chime.
- No music track is mixed. The stems are designed to leave room for a human VO and to survive compression.

## 8. Claim discipline

The series is marketing, but it must survive a technical buyer and a legal review.

- **$50M / 18 months / 1,000 dependencies** are scenario figures. Label them.
- **10,000 cases** is a pilot target. The local snapshot is **4/4**; say so.
- **Graph counts** are real for snapshot `a94d32f2…`.
- **Zero egress / packet capture / build hash** are architectural properties; attach real receipts before a compliance claim.
- **Meridian National Bank** is a fictional composite. No real institution, customer or logo.
- **The presenter** is a synthetic persona. No testimonial implication.

If an edit adds a number that cannot be traced to a snapshot, a pilot receipt or a cited scenario, cut it.

## 9. Deliverable contract

- Three 30.00 s MP4s, 1920×1080, H.264/AAC, with original foley.
- Three timed scripts with VO, picture, on-screen, sound, model notes and claim guardrails.
- Three storyboard markdown files plus an illustrated 6-page PDF.
- Nine-shot model manifest and a guarded inference.sh renderer.
- No hidden dependencies, no stock audio, no unlicensed footage; all generated plates and foley are local assets.
