#!/usr/bin/env python3
"""Benchmark both repository skills against the five COBOL edge cases.

This is a deterministic replay, not a model-sampling harness: the candidate Java
under evals/candidates/with-skill was produced by following each SKILL.md, and
the baseline under evals/candidates/baseline is a plausible no-skill translation.
Each skill's own validator grades its slice of the same artifacts. The baseline
is the negative control that proves the checks discriminate.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "evals/manifest.json"
SKILLS = ("cobol-financial-precision", "enterprise-audit-trail")
CONFIGS = {
    "with_skill": ROOT / "evals/candidates/with-skill",
    "baseline": ROOT / "evals/candidates/baseline",
}
TARGET = 100.0

# One targeted mutant per critical rule: the validator must flip the named
# check on the mutated source, proving the check is load-bearing rather than a
# label that always passes.
MUTATIONS = (
    ("cobol-financial-precision", "S1-packed-truncation",
     "setScale(2, RoundingMode.DOWN)", "setScale(3, RoundingMode.DOWN)",
     "FP-SCALE-02", "receiver scale changed to 3"),
    ("cobol-financial-precision", "S1-packed-truncation",
     "RoundingMode.DOWN", "RoundingMode.HALF_UP",
     "FP-ROUND-03", "truncation replaced by half-up"),
    ("cobol-financial-precision", "S1-packed-truncation",
     "LEGACY_PACKED_BYTES = 6;", "LEGACY_PACKED_BYTES = 7;",
     "FP-PACKED-01", "packed byte length changed to 7"),
    ("cobol-financial-precision", "S1-packed-truncation",
     "throw new CobolSizeErrorException", "return ZERO; // no size error",
     "FP-SIZE-04", "size guard removed"),
    ("cobol-financial-precision", "S3-redefines-view",
     "private final byte[] storage", "private final String storage",
     "FP-REDEF-05", "single byte storage replaced by a String"),
    ("cobol-financial-precision", "S4-ebcdic-sort",
     "Arrays::compareUnsigned", "String::compareTo",
     "FP-EBCDIC-06", "cp037 byte compare replaced by Unicode compare"),
    ("cobol-financial-precision", "S5-rounded-negative",
     "RoundingMode.HALF_UP", "RoundingMode.HALF_EVEN",
     "FP-ROUND-03", "half-up replaced by banker's rounding"),
    ("enterprise-audit-trail", "S1-packed-truncation",
     "889b2b526203efc7f5865c2231fb32dbaf831315486d0aaab763b95dc4c9c3cf",
     "089b2b526203efc7f5865c2231fb32dbaf831315486d0aaab763b95dc4c9c3cf",
     "AT-DIGEST-06", "source digest changed by one character"),
    ("enterprise-audit-trail", "S1-packed-truncation",
     "@legacy-paragraph 2000-CALC-FEE", "@legacy-paragraph 1000-READ-ACCOUNT",
     "AT-PARAGRAPH-04", "paragraph citation changed"),
    ("enterprise-audit-trail", "S1-packed-truncation",
     "@legacy-lines 9-13", "@legacy-lines 9-14",
     "AT-LINES-05", "line span widened by one line"),
    ("enterprise-audit-trail", "S1-packed-truncation",
     "@review-status reviewed", "@review-status draft",
     "AT-REVIEW-08", "review status downgraded to draft"),
    ("enterprise-audit-trail", "S1-packed-truncation",
     "@legacy-file CBACT04C.cbl", "@legacy-file CBACT04D.cbl",
     "AT-FILE-03", "legacy member name changed"),
)


def load_validator(skill: str):
    path = ROOT / ".claude/skills" / skill / "scripts/validate.py"
    spec = importlib.util.spec_from_file_location(f"validator_{skill.replace('-', '_')}", path)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise RuntimeError(f"cannot load validator at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def structure_checks(skill: str, manifest_ids: set[str]) -> list[dict]:
    skill_dir = ROOT / ".claude/skills" / skill
    checks: list[dict] = []

    def add(name: str, passed: bool, evidence: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "evidence": evidence})

    skill_md = skill_dir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8") if skill_md.exists() else ""
    front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    name = re.search(r"^name:\s*(\S+)\s*$", front.group(1), re.M) if front else None
    description = re.search(r"^description:\s*(.+)$", front.group(1), re.M) if front else None

    add("SKILL.md exists", skill_md.exists(), str(skill_md.relative_to(ROOT)))
    add("frontmatter name matches directory", bool(name and name.group(1) == skill),
        name.group(1) if name else "missing")
    add("description is substantial", bool(description and len(description.group(1)) >= 80),
        f"{len(description.group(1)) if description else 0} chars")
    body_lines = len(text.splitlines()) - (len(front.group(0).splitlines()) if front else 0)
    add("SKILL.md stays under 500 lines", body_lines < 500, f"{body_lines} lines")
    add("validator is bundled", (skill_dir / "scripts/validate.py").exists(), "scripts/validate.py")

    evals_path = skill_dir / "evals/evals.json"
    evals = json.loads(evals_path.read_text(encoding="utf-8")) if evals_path.exists() else {}
    ids = {item["id"] for item in evals.get("evals", [])}
    add("five evals recorded", len(ids) == 5, f"{len(ids)} evals")
    add("eval ids cover the manifest", ids == manifest_ids,
        f"missing={sorted(manifest_ids - ids)} extra={sorted(ids - manifest_ids)}")
    return checks


def run_mutations(validators: dict, entries: dict) -> list[dict]:
    cases: list[dict] = []
    for skill, eval_id, old, new, check_id, label in MUTATIONS:
        entry = entries[eval_id]
        source = (CONFIGS["with_skill"] / f"{eval_id}.java").read_text(encoding="utf-8")
        if old not in source:
            cases.append(
                {"skill": skill, "eval_id": eval_id, "mutation": label,
                 "check": check_id, "detected": False, "evidence": "pattern missing"}
            )
            continue
        with tempfile.TemporaryDirectory(prefix="xray-mutant-") as temp_dir:
            mutant = Path(temp_dir) / "Mutant.java"
            mutant.write_text(source.replace(old, new, 1), encoding="utf-8")
            checks = validators[skill].evaluate(mutant, entry, ROOT / entry["snippet"])
        target = next((item for item in checks if item["id"] == check_id), None)
        detected = target is not None and not target["passed"]
        cases.append(
            {"skill": skill, "eval_id": eval_id, "mutation": label,
             "check": check_id, "detected": detected,
             "evidence": target["evidence"] if target else "check missing"}
        )
    return cases


def summarise(checks: list[dict]) -> dict:
    passed = sum(1 for item in checks if item["passed"])
    return {
        "passed": passed,
        "total": len(checks),
        "rate": round(100.0 * passed / len(checks), 2) if checks else 0.0,
        "compliant": passed == len(checks),
    }


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = manifest["snippets"]
    manifest_ids = {entry["id"] for entry in entries}
    results: dict[str, dict] = {}
    validators = {skill: load_validator(skill) for skill in SKILLS}

    for skill in SKILLS:
        validator = validators[skill]
        skill_result = {"structure": [], "configurations": {}}
        structure = structure_checks(skill, manifest_ids)
        skill_result["structure"] = {
            "checks": structure,
            **summarise(structure),
        }

        for config, directory in CONFIGS.items():
            per_eval = []
            all_checks: list[dict] = []
            for entry in entries:
                java_path = directory / f"{entry['id']}.java"
                if not java_path.exists():
                    raise SystemExit(f"missing candidate: {java_path}")
                checks = validator.evaluate(
                    java_path,
                    entry,
                    ROOT / entry["snippet"],
                )
                all_checks.extend(checks)
                per_eval.append(
                    {
                        "id": entry["id"],
                        "title": entry["title"],
                        **summarise(checks),
                        "failed": [
                            item["name"] for item in checks if not item["passed"]
                        ],
                    }
                )
            skill_result["configurations"][config] = {
                "evals": per_eval,
                **summarise(all_checks),
            }

        results[skill] = skill_result

    mutations = run_mutations(validators, {entry["id"]: entry for entry in entries})
    mutation_summary = summarise(
        [{"passed": case["detected"]} for case in mutations]
    )

    with_skill = [
        cfg["configurations"]["with_skill"] for cfg in results.values()
    ]
    baseline = [cfg["configurations"]["baseline"] for cfg in results.values()]
    totals = {
        "with_skill": {
            "passed": sum(item["passed"] for item in with_skill),
            "total": sum(item["total"] for item in with_skill),
        },
        "baseline": {
            "passed": sum(item["passed"] for item in baseline),
            "total": sum(item["total"] for item in baseline),
        },
    }
    for key, value in totals.items():
        value["rate"] = (
            round(100.0 * value["passed"] / value["total"], 2) if value["total"] else 0.0
        )

    compliant = (
        all(skill["structure"]["compliant"] for skill in results.values())
        and all(
            skill["configurations"]["with_skill"]["compliant"]
            for skill in results.values()
        )
        and mutation_summary["compliant"]
    )

    benchmark = {
        "schema": 1,
        "method": (
            "deterministic static validation of recorded skill outputs; "
            "no model sampling and no JVM execution"
        ),
        "target_compliance": TARGET,
        "snippet_count": len(entries),
        "skills": results,
        "totals": totals,
        "mutation_controls": {"cases": mutations, **mutation_summary},
        "compliant": compliant,
    }
    (ROOT / "evals/benchmark.json").write_text(
        json.dumps(benchmark, indent=2), encoding="utf-8"
    )

    lines = [
        "# COBOL skill benchmark",
        "",
        f"Method: {benchmark['method']}.",
        f"Target: {TARGET:.0f}% compliance per skill across {len(entries)} edge cases.",
        "",
        "| Skill | Configuration | Checks | Compliance |",
        "|---|---|---:|---:|",
    ]
    for skill, payload in results.items():
        for config in ("with_skill", "baseline"):
            item = payload["configurations"][config]
            lines.append(
                f"| `{skill}` | {config.replace('_', ' ')} | "
                f"{item['passed']}/{item['total']} | {item['rate']:.1f}% |"
            )
    lines += [
        "",
        f"**With-skill total: {totals['with_skill']['passed']}/"
        f"{totals['with_skill']['total']} "
        f"({totals['with_skill']['rate']:.1f}%)** · "
        f"baseline {totals['baseline']['passed']}/{totals['baseline']['total']} "
        f"({totals['baseline']['rate']:.1f}%) · "
        f"mutation controls {mutation_summary['passed']}/{mutation_summary['total']} "
        "detected.",
        "",
        "## Mutation controls",
        "",
        "Each mutant violates one rule in an otherwise compliant class; the named "
        "check must fail.",
        "",
        "| Eval | Mutation | Expected check | Detected |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {case['eval_id']} | {case['mutation']} | `{case['check']}` | "
        f"{'yes' if case['detected'] else 'NO'} |"
        for case in mutations
    ]
    lines += [
        "",
        "## Per eval",
    ]
    for skill, payload in results.items():
        lines += [
            "",
            f"### `{skill}`",
            "",
            "| Eval | With skill | Baseline | Failed with-skill checks |",
            "|---|---:|---:|---|",
        ]
        for entry in entries:
            with_item = next(
                item for item in payload["configurations"]["with_skill"]["evals"]
                if item["id"] == entry["id"]
            )
            base_item = next(
                item for item in payload["configurations"]["baseline"]["evals"]
                if item["id"] == entry["id"]
            )
            failed = ", ".join(with_item["failed"]) or "—"
            lines.append(
                f"| {entry['id']} | {with_item['passed']}/{with_item['total']} | "
                f"{base_item['passed']}/{base_item['total']} | {failed} |"
            )
    lines += [
        "",
        "## Structure",
        "",
        "| Skill | Checks | Evidence |",
        "|---|---:|---|",
    ]
    for skill, payload in results.items():
        structure = payload["structure"]
        lines.append(
            f"| `{skill}` | {structure['passed']}/{structure['total']} | "
            f"skills under `.claude/skills/`, validators bundled, 5 evals each |"
        )
    (ROOT / "evals/benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(
        {
            "totals": totals,
            "mutation_controls": mutation_summary,
            "compliant": compliant,
            "with_skill_failures": [
                f"{skill}:{item['id']}:{name}"
                for skill, payload in results.items()
                for item in payload["configurations"]["with_skill"]["evals"]
                for name in item["failed"]
            ],
            "structure_failures": [
                f"{skill}:{item['name']}"
                for skill, payload in results.items()
                for item in payload["structure"]["checks"]
                if not item["passed"]
            ],
        },
        indent=2,
    ))
    return 0 if compliant else 1


if __name__ == "__main__":
    sys.exit(main())
