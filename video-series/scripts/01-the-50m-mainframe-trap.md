# Film 01 — The $50M Mainframe Trap

**Runtime:** 30.00 s · **Format:** 1920×1080 / 30 fps / 16:9  
**Audience:** Fortune 500 VP of Engineering, platform owner, CIO  
**Message:** The dangerous part of a mainframe rewrite is not the old code; it is moving code you cannot see. X-Ray makes the whole dependency estate visible before the first cut.

## Timed script

| Time | Picture | Voiceover | On screen | Sound |
|---|---|---|---|---|
| 0.0–3.2 | Empty overnight NOC; one chair turned away; amber console glow. Slow push-in. | The most dangerous COBOL is the code nobody can explain. | THE MOST DANGEROUS LINE / IS THE ONE NOBODY CAN EXPLAIN. | Room tone; one clock tick. |
| 3.2–8.0 | Tighter on the empty chair and consoles. The 18-month ring counts down. | The people who know it are retiring. The rewrite is already late. | THE PEOPLE WHO KNOW IT / ARE RETIRING. / 18 MONTHS TO THE CLIFF. | Sparse clock; low riser. |
| 8.0–14.0 | Macro tape reels and a continuous-feed COBOL printout. The cost number takes the frame. | A fifty-million-dollar rewrite. A thousand hidden dependencies. One cutover. | $50,000,000 / ONE CUTOVER. NO PROOF. / 1,000 UNKNOWN DEPENDENCIES. | Tape servo; weighted low hit; paper feed. |
| 14.0–19.0 | A dark field of red dependency lines. The lines draw toward the viewer. | The trap isn't old code. It's moving code you can't see. | MOVE CODE YOU CAN'T SEE? / THE TRAP IS THE INVISIBLE BLAST RADIUS. | Snap; room drops to near-silence; sub pulse. |
| 19.0–26.0 | Live X-Ray snapshot resolves: programs, copybooks, JCL, datasets, DB2. Dead code is amber. | X-Ray maps every program, copybook, JCL step, dataset and DB2 table — before you move a line. | SEE THE WHOLE ESTATE. / SNAPSHOT a94d32f2… / 3 PROGRAMS · 9 NODES · 7 EDGES. | Relay clunk; nine node pops; verified beep. |
| 26.0–30.0 | Graph resolves into a clean proof card. | See the estate. Then make the first safe cut. | PROOF BEFORE PRODUCTION. / 90-DAY CODEBASE X-RAY ASSESSMENT. | Clean verified chime; tail. |

## Voiceover for recording

> The most dangerous COBOL is the code nobody can explain.
>
> The people who know it are retiring. The rewrite is already late.
>
> A fifty-million-dollar rewrite. A thousand hidden dependencies. One cutover.
>
> The trap isn't old code. It's moving code you can't see.
>
> X-Ray maps every program, copybook, JCL step, dataset and DB2 table — before you move a line.
>
> See the estate. Then make the first safe cut.

**Word count:** 70 · **Target pace:** 2.3–2.5 words/sec · **Read length:** ~28 s, leaving two seconds of visual tail.

## Direction

- **Hook type:** a reversal. The viewer expects “old code is the risk”; the line says the real risk is *unexplainable* code.
- **Rhythm:** hold → clock → cost hit → silence → proof reveal → hold. One big visual event at each cut.
- **Palette:** forest-black ground, warm paper type, orange for risk and the cost number, teal for verified graph state. No cyan-on-dark default, no gradient text.
- **Type:** Plex Serif 600 at 94–150 px for the statements; Plex Mono at 13–18 px for all counts and hashes. The data must feel like a receipt, not a dashboard.
- **Graph:** built from the live snapshot `a94d32f2…` (`/api/graph`), not a stock node graphic. Dead node `CBACT01C` and paragraph `9000-LEGACY-ADJUSTMENT` are the amber accent.
- **No people on camera in this cut.** The empty chair does the work.

## AI model shots

- **Veo 3.1** — starting plate `assets/plates/01-empty-noc.jpg`, 5 s, slow dolly-in, no people, no text.
- **Kling v4** — starting plate `assets/plates/02-tape-cobol.jpg`, 5 s, macro tape/printout drift, no text.
- **OmniHuman 1.5** — synthetic presenter `assets/plates/07-engineer.jpg` + `assets/audio/presenter-01.wav`, 7 s; used as an optional human insert, never as a customer testimonial.

## Claim guardrails

- `$50,000,000` and `18 months` are **illustrative scenario figures** from the brief; the film labels the cost side “sample scenario” and the end card says “sample composite — illustrative scenario.” Do not turn them into a benchmark without a customer source.
- The graph counts are real for the local demo snapshot: **3 programs, 9 nodes, 7 edges, 4/4 equivalence cases, 100%**. They are small because the shipped fixture estate is small. Replace with pilot-estate counts only when the pilot snapshot exists.
- “1,000 unknown dependencies” is a scenario line, not a measured count. The X-Ray value is that the number stops being a guess.
