# Landing page

`site/index.html` is a single self-contained page. It uses no external fonts, no
scripts, no images, and no analytics. The only network requests a visitor makes
are the links they click.

## Preview

```bash
python -m http.server 8080 --directory site
```

Open `http://127.0.0.1:8080/`.

## Publish

The GitHub Pages workflow builds one site with two parts:

- `/` — this landing page;
- `/simple/` — the PEP 503 package index that pip uses.

The build is:

```bash
python scripts/build_sales_site.py --dist dist --site site --out _site
```

`.github/workflows/pages.yml` runs that command and deploys `_site`. The package
index URL does not change.

## Before a public launch

1. Change the contact address in `index.html` if `skib6279@gmail.com` is not the
   sales address. Search for `mailto:`.
2. Check the prices against the current quote. The page uses the 14 December
   2026 terms: $150,000 assessment, $1,500,000 annual licence, 100% credit.
3. Re-check every figure in the evidence table against
   `docs/AUDIT_SCORECARD.md` and the release record. Do not add a number that
   did not run.
4. Add the five-minute recording above the pricing section when the film exists.
   Use a local file or a hosted player; do not autoplay.
5. Run the focused test:

   ```bash
   python -m pytest -o addopts="" -q tests/site
   ```

## Rules for this page

- No customer names, logos, quotes, or invented benchmarks.
- No claim of CICS, DB2, JCL, or VSAM migration.
- No claim of a third-party audit or a `/cso` result.
- No "AI migration" language. The pipeline has no model in the path.
- Keep the "Not yet" list. It is the reason the rest is believable.
- The page must work with JavaScript disabled and with a screen reader.
