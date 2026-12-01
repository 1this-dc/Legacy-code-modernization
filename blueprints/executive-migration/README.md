# Executive Migration Blueprint — repeatable template

A data-driven, eight-page landscape PDF for a tier-1 bank modernization conversation. The sample target is **Meridian National Bank**, a fictional top-20 U.S. commercial bank running IBM z/OS, CICS, JCL batch and DB2.

The output is a single, self-contained PDF:

```text
Executive_Migration_Blueprint.pdf
```

It includes the full-page **Strangler Fig** architecture plate, the four-wave sequence, the DB2 continuity design, the 90-day **Codebase X-Ray Assessment** at **$150,000**, and the **100% credit** toward the **$1,500,000** annual enterprise license.

## Build

```bash
cd blueprints/executive-migration
python scripts/build_blueprint.py
```

The default output is the project-root `Executive_Migration_Blueprint.pdf`. Override either input or output:

```bash
python scripts/build_blueprint.py \
  --data data/my-prospect.json \
  --out ../../Executive_Migration_Blueprint_MyProspect.pdf
```

The build uses the repo's existing Python toolchain: Jinja2, Playwright/Edge, pypdf and pypdfium2. No network calls are made; the five IBM Plex WOFF2 faces are embedded as base64 in the generated HTML.

To regenerate only the standalone architecture plate:

```bash
python scripts/render_architecture.py
```

That writes:

```text
out/architecture-plate.svg
out/architecture-plate.pdf
out/architecture-plate.png
```

Full-page proofs are written to `out/page-01.png` … `out/page-08.png` on every build, together with `out/blueprint.html` (the render source) and the SVG plate.

## Files

```text
blueprints/executive-migration/
  DESIGN_PHILOSOPHY.md        # canvas-design philosophy: "Grafted Continuum"
  data/sample-bank.json       # the whole prospect, narrative and commercial model
  templates/blueprint.html.j2 # eight-page design system and page structure
  scripts/architecture.py     # data-driven Strangler Fig SVG plate
  scripts/graphics.py         # gantt + DB2 continuity diagram
  scripts/build_blueprint.py  # Jinja → Edge → PDF, metadata and layout checks
  scripts/render_architecture.py
  assets/fonts/               # embedded Plex Serif/Sans/Mono
  out/                        # generated proofs and standalone plate
```

## Tailor a new prospect

Copy `data/sample-bank.json` and edit it. The diagram, gantt, tables, page labels and PDF metadata all read from this file.

| Key | Controls |
|---|---|
| `meta` | Title, date, document number, classification, footer/sample notes, validity |
| `prospect` | Name, short name, descriptor, estate stats, pressure, objectives, constraints |
| `thesis` | Diagnosis headline, three failure modes, three principles, commitments |
| `architecture` | CICS/batch modules, DB2 label, cloud services, wave gates, legend copy |
| `sequence` | Gantt rows, windows, first modules, exit gates, never-change tags |
| `data` | DB2 continuity headline, guarantees, mechanism table, cutover rail |
| `pilot` | Name, price, credit, phases, seven deliverables, access requirements |
| `commercial` | License, credit, year-one cash, includes, risk reversal, after-Day-90 path, terms |
| `decision` | Asks, 90-day clock, success measures, contact, disclaimer |

For a real prospect, change at minimum:

1. `prospect.name`, `prospect.short_name`, `prospect.descriptor`, `prospect.headquarters`.
2. `meta.sample_note` and `meta.footer_note` (for example, `Confidential — prepared for Acme Bank`).
3. `decision.disclaimer` to the appropriate confidentiality/offer language.
4. `architecture` module names and counts, `sequence` windows and `pilot` scope.
5. Commercial terms in `pilot` and `commercial`; keep the 100% credit explicit.

The diagram is illustrative, not a production design. It intentionally keeps DB2 as the system of record until each domain passes reconciliation, audit and a 30-day clean run.

## Build checks

`build_blueprint.py` asserts:

- exactly **8 pages** at **792 × 612 pt** (U.S. Letter landscape);
- the prospect name, pilot name, pilot price, license price, pilot credit, data headline, Spring Boot and Strangler are present in the extracted text;
- no U+FFFD replacement characters in the PDF text;
- the browser layout has no page/body overflow and no element outside the page margins;
- metadata title, author and subject are set from the data.

It writes eight PNG proofs for visual review. Open the PDF at 100% to inspect the plate; the labels are intentionally printed at architectural-annotation size.

## Design and skill notes

- **`canvas-design`** produced the plate and the written philosophy in `DESIGN_PHILOSOPHY.md`. The plate is a systems cross-section: the legacy estate as strata, a single graft line through four growth rings, and DB2 as the cold reservoir that everything circulates through.
- **`pdf`** guided the pypdf metadata pass, page-count/media-box checks, text extraction and PNG proofs.
- **`gstack`** was loaded, but this Windows host has no `gstack` checkout and the installer targets Ubuntu; no certified gstack workflow was run. The build follows the same plan → inspect → verify discipline, with explicit layout and content checks.

The sample institution is fictional. Figures, savings and commercial terms are illustrative and do not represent a real bank or a binding offer.
