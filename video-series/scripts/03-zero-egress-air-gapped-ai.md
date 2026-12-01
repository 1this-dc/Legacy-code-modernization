# Film 03 — Zero-Egress Air-Gapped AI

**Runtime:** 30.00 s · **Format:** 1920×1080 / 30 fps / 16:9  
**Audience:** Fortune 500 VP of Engineering, CISO, infrastructure owner  
**Message:** The modernization engine runs inside the bank's perimeter. No cloud calls, no telemetry, no external model dependency — and the zero is verifiable.

## Timed script

| Time | Picture | Voiceover | On screen | Sound |
|---|---|---|---|---|
| 0.0–3.0 | Sealed steel door, biometric lock, server room with no windows. Slow dolly-in. | Your code never leaves the building. Neither does the model. | YOUR CODE NEVER LEAVES THE BUILDING. / NEITHER DOES THE MODEL. | Airlock thud; server fan bed. |
| 3.0–9.0 | Perimeter diagram: local appliance and four modules inside; public cloud outside. The route is cut. | No cloud calls. No CDN. No telemetry. No external API keys. | NO CLOUD. NO CDN. NO TELEMETRY. / EGRESS 0. | Cable snap; route cut; NO ROUTE lock. |
| 9.0–16.0 | Four modules lock in one by one: parse, map, prove, generate. | The entire modernization engine runs inside your perimeter: parser, graph, equivalence harness, code generation. | THE WHOLE ENGINE. INSIDE. / PARSE · MAP · PROVE · GENERATE. | Four module locks; low pulse. |
| 16.0–19.0 | Packet-capture terminal. Outbound stays at zero. | Verifiable, not just promised. Run the packet capture. Zero outbound. | PROVE THE ZERO. / 0 PACKETS CAPTURED. | Terminal keys; empty packet ticks. |
| 19.0–23.0 | Build hash and seal stamp land. | Every build hash sealed. | SEALED / NO EGRESS. / BUILD HASH 5A1E8C0F… | Heavy seal stamp; verified beep. |
| 23.0–30.0 | Perimeter closes into a proof card. | Air-gapped by architecture. Auditable by default. X-Ray. | AIR-GAPPED BY ARCHITECTURE. / AUDITABLE BY DEFAULT. / 90-DAY CODEBASE X-RAY ASSESSMENT. | Verified chime; tail. |

## Voiceover for recording

> Your code never leaves the building. Neither does the model.
>
> No cloud calls. No CDN. No telemetry. No external API keys.
>
> The entire modernization engine runs inside your perimeter: parser, graph, equivalence harness, code generation.
>
> Verifiable, not just promised. Run the packet capture. Zero outbound. Every build hash sealed.
>
> Air-gapped by architecture. Auditable by default. X-Ray.

**Word count:** 59 · **Target pace:** 2.3–2.5 words/sec · **Read length:** ~24 s, with six seconds for the visual proof.

## Direction

- **Hook type:** a trust claim made physical. The door and the sealed appliance are the argument; the copy is the caption.
- **Rhythm:** airlock hold → perimeter cut (silence) → four locks (mechanical build) → terminal proof → seal → CTA. The only big movement is the cut and the four locks.
- **Perimeter:** the visual grammar is an air-gap diagram, not a cloud architecture. The cloud node is outside; the egress line is severed; the appliance and four modules are inside.
- **Proof:** the terminal is deliberately boring: `0 packets captured`, `0 received by filter`, `0 dropped by kernel`, build hash, no route. Boring is the point.
- **Palette:** forest/teal for the sealed interior, orange only for the outside route and the risk. No neon “cyber” grid.
- **Persona:** the optional OmniHuman presenter is a synthetic principal engineer, not a customer or a real employee. Label if identified.

## AI model shots

- **Veo 3.1** — `assets/plates/05-airgap-door.jpg`, 5 s, sealed door dolly, no people, no text.
- **Kling v4** — `assets/plates/06-appliance.jpg`, 5 s, appliance macro, no readable labels.
- **OmniHuman 1.5** — `assets/plates/07-engineer.jpg` + `assets/audio/presenter-03.wav`, 7 s; calm, still, direct.

## Claim guardrails

- The film describes a **sealed deployment architecture**. The packet-capture panel is a designed proof surface, not a recording from a customer environment.
- “Zero outbound” is a property of the deployment; attach an actual packet capture from the target appliance before using it as a compliance artifact.
- The build hash `5A1E8C0F…` is illustrative. Use the real artifact hash in a customer-facing proof pack.
- No customer logo, no real bank, no claim of certification.
