# Film 02 — Penny-for-Penny Proof

**Runtime:** 30.00 s · **Format:** 1920×1080 / 30 fps / 16:9  
**Audience:** Fortune 500 VP of Engineering, QA/audit lead, platform owner  
**Message:** A rewrite is only credible when the old ledger and the new service agree at field level, with a replayable receipt. X-Ray turns that into a delta, not a demo.

## Timed script

| Time | Picture | Voiceover | On screen | Sound |
|---|---|---|---|---|
| 0.0–3.0 | Green terminal glow in a dark office; the word DELTA ghosted huge behind the frame. | Your auditors don't want a demo. They want a delta. | YOUR AUDITORS DON'T WANT A DEMO. / THEY WANT A DELTA. | Terminal hum; one key click. |
| 3.0–7.5 | Split screen: COBOL job log left; JUnit 5 runner right. The counter climbs; pass rows light green. | Ten thousand legacy batch cases. Every field. Every cent. Running against the Java service. | 10,000 PILOT CASES / GREEN = PENNY-FOR-PENNY. | Keyboard burst; accelerating pass ticks. |
| 7.5–9.0 | Right pane washes green; every visible row passes; the counter reaches target. | — | 10,000 PASS. / BUILD SUCCESS. | Green wash; soft chime. |
| 9.0–16.0 | Terminal recedes; a three-cell diff panel lands: expected, actual, delta. | The COBOL run is the oracle. The new service has to match it — transaction for transaction. | SAME INPUT. SAME CENT. / EXPECTED 53.27 · ACTUAL 53.27 · DELTA 0.00. | Ledger stamp; cent tick. |
| 16.0–23.0 | JUnit XML fragment and evidence hash; target count stays labelled. | No green dashboard without evidence. Every case emits a JUnit result and a content-hashed evidence pack. | 10,000 PASS. ZERO FAIL. / JUNIT XML + EVIDENCE HASH. | Hard stamp; sparse XML ticks. |
| 23.0–30.0 | Proof card. | That's penny-for-penny proof. Before production. X-Ray. | PENNY-FOR-PENNY PROOF. / 90-DAY CODEBASE X-RAY ASSESSMENT. | Clean chime; tail. |

## Voiceover for recording

> Your auditors don't want a demo. They want a delta.
>
> Ten thousand legacy batch cases. Every field. Every cent. Running against the Java service.
>
> The COBOL run is the oracle. The new service has to match it — transaction for transaction.
>
> No green dashboard without evidence. Every case emits a JUnit result and a content-hashed evidence pack.
>
> That's penny-for-penny proof. Before production. X-Ray.

**Word count:** 66 · **Target pace:** 2.3–2.5 words/sec · **Read length:** ~27 s.

## Direction

- **Hook type:** a status reversal. The buyer thinks the demo is the proof; the auditor wants the difference.
- **Rhythm:** terminal run (fast tick texture) → green wash (release) → diff panel (lock) → evidence (hold) → CTA. The counter is a scoreboard, not decoration.
- **Split screen:** the left pane is the authority (`CBACT04C`, JCL, `COMP-3`, `ROUNDED`); the right pane is the challenger (`EquivalenceSuite`, JUnit 5, Maven). The vertical rule is the audit boundary.
- **Delta:** use real local fixture values from the snapshot (`53.27` for the `12345.67` case). Do not invent a total ledger value.
- **10,000:** visible as `PILOT CORPUS TARGET`. The current local snapshot has **4/4** cases; the footer on the evidence frame says so. Replace the target with the measured pilot count before publishing results.
- **Evidence:** JUnit XML plus a SHA-256-style evidence hash; the receipt is the product, not the green UI.

## AI model shots

- **Kling v4** — starting plate `assets/plates/04-terminal-keys.jpg`, 5 s, macro keys/terminal, rain, no readable text.
- **Veo 3.1** — starting plate `assets/plates/03-vault-split.jpg`, 5 s, glass partition/lab push, no people.
- **OmniHuman 1.5** — synthetic presenter `assets/plates/07-engineer.jpg` + `assets/audio/presenter-02.wav`, 7 s; direct address, optional insert.

## Claim guardrails

- **10,000 is a target**, not a measured X-Ray result. The scoreboard and evidence card label it; the current demo is 4/4 at 100% parity.
- `53.27` and other test values come from the local fixture snapshot, not a customer ledger.
- The evidence hash surface is a designed representation. A real deployment must attach the actual JUnit XML and evidence pack hash.
- “Zero failures” refers to the target pilot corpus in the story; do not state it as a production result until the run exists.
