# Five-minute demo — recording script

**Format:** one uncut take, 1920×1080, 60 fps, cursor visible, system audio
muted. No music. No title animation except the first and last cards, which are
added in the edit after the take.
**Goal:** a buyer watches a wheel install, a full pipeline, and a dashboard, and
believes the result because nothing is hidden.

## Pre-flight

Run this twice before recording. Delete the output directory between runs.

```bash
python -m venv /tmp/xray-film
/tmp/xray-film/bin/python -m pip install --quiet \
  --index-url https://1this-dc.github.io/Legacy-code-modernization/simple/ \
  --extra-index-url https://pypi.org/simple/ cobol-xray
xray --version
```

- Terminal: 16 pt mono, dark theme, no transparency, prompt shows `~`.
- Browser: 100% zoom, one window, no bookmarks bar, no extensions.
- Close chat, mail, and notifications.
- Set the terminal to 110 columns so no command wraps.
- Have the demo output directory removed: `rm -rf ~/xray-demo`.
- Check the microphone level. Record the voice separately if the room is noisy.

## The take

| Time | On screen | Say (or type) |
|---|---|---|
| 0:00 | Title card: **X-Ray — proof, before production** | Nothing. One low tone. |
| 0:04 | Terminal, clean prompt | "This is the published wheel, installed from the project's own index. No account." |
| 0:10 | `xray --version` → `xray 1.0.0` | "Version 1.0.0." |
| 0:20 | Type `xray demo` | "One command runs the whole pipeline on a corpus that ships inside the package." |
| 0:28 | Output: `1/4 snapshot … programs=1`, `2/4 parity 3/3 …` | "It parses the COBOL, then runs the parsed logic against vectors that were written by hand." |
| 0:55 | Output: `3/4 java 4 files`, `4/4 tests 1 suite` | "It emits a Spring Boot project and a JUnit suite." |
| 1:10 | Output: `compile engine=javac ok=True`, `verify engine=maven ok=True tests=3 failures=0` | "The Java compiles, and the real Maven build runs the suite. Three vectors, zero failures." |
| 1:35 | `ls ~/xray-demo` | "Here is what it wrote: a snapshot, the Java project, and the tests." |
| 1:50 | Open `~/xray-demo/snapshot/snapshot.json`; scroll to a `ROUNDED` rule | "The snapshot keeps the rules. This one is a rounded money calculation." |
| 2:20 | Open `~/xray-demo/java/src/main/java/.../INTERESTService.java`; highlight `BigDecimal` and `RoundingMode` | "The Java uses BigDecimal and an explicit rounding mode. No float, no default rounding." |
| 2:50 | `xray serve --snapshot ~/xray-demo/snapshot --port 8017` | "The dashboard reads the same snapshot." |
| 3:00 | Browser: graph, then rules, then parity | "Programs, copybooks, datasets, dead paragraphs, and the business rules, all from the parse." |
| 3:35 | Back to terminal, `Ctrl+C` | "It binds to loopback. There is no telemetry and no outbound call." |
| 3:50 | Show `SECURITY.md` network boundary section | "The only optional network path is a local Ollama endpoint for javadoc suggestions. The CLI never calls it." |
| 4:15 | Show `BUYER_GUIDE.md` "What it does not do" | "It does not migrate CICS, DB2, JCL, or VSAM. It reports them. The generated service is a shell around the logic, not a finished application." |
| 4:40 | Title card: **$150,000 assessment · 100% credit · 90 days** | "The free tool proves the mechanism. The paid assessment proves it on your estate." |
| 4:55 | Contact card: `skib6279@gmail.com` · subject `X-Ray fit call` | "Proof, before production." |

## Rules

- Do not cut the demo. If it fails, keep the take and fix the machine. A visible
  failure and a clear fix is stronger than a perfect edit.
- Do not show a customer name, a customer source file, or a real snapshot.
- Do not claim a benchmark that is not in `AUDIT_SCORECARD.md`.
- Do not say "AI". The pipeline has no model in the path. The audit uses a local
  model, and that is a separate, labelled step.
- Do not hide the limits. Say the CICS and DB2 sentence. It is the line that
  makes the rest credible.
- Keep the terminal font large enough to read on a phone.

## After the take

- Burn captions only on the social cut, not on the sales page version.
- Add an SRT file next to the master.
- Keep the master at 1080p, H.264, about 8 Mbps.
- Put the video on the landing page above the pricing section, with no autoplay
  and no sound on load.
- Keep the raw take and the exact command list. A buyer may ask for the
  unedited version; send it.
