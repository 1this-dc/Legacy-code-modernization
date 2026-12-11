"""The four tool implementations, independent of any transport.

Everything here is deterministic: no timestamps, no random ids, no locale
formatting. Two calls on the same bytes return the same digests, which is what
lets a reviewer diff an MCP run against a CLI run.
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from decimal import Decimal
from pathlib import Path

from xray.cobol.ast_nodes import Program
from xray.codegen.java_emitter import UnsupportedEmission, emit_service
from xray.codegen.naming import equivalence_class, service_class
from xray.graph.rules import extract_rules
from xray.harness.corpus import Case
from xray.harness.junit import render_junit
from xray.harness.txnlog import FieldSpec, normalise, parse_csv, parse_fixed
from xray.ir.interp import run
from xray.ir.model import IrProgram, walk_block
from xray.paths import write_text_within
from xray.llm.gateway import LLMUnavailable, OllamaGateway
from xray.llm.guard import UnsafeProposalError
from xray.mcp import metrics
from xray.mcp.comp3 import audit_fields, audit_java_source
from xray.mcp.errors import XrayToolError
from xray.mcp.loader import load_program, resolve_log
from xray.mcp.models import (
    AnalysisResult,
    Comp3Check,
    Comp3Report,
    Coverage,
    EquivalenceResult,
    GeneratedFile,
    LogSummary,
    RefactorResult,
    Rule,
    RulesResult,
    UnsupportedConstruct,
)

DEFAULT_PACKAGE = "com.acme.modernized"
_PACKAGE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
_ORACLE = (
    "IR interpreter executing the same IR the Java emitter consumes; expected values "
    "are the legacy outputs for each logged transaction, never hand-authored constants."
)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _rule_line(rule) -> int:
    try:
        return int(rule.citation.rsplit(":", 1)[1])
    except (IndexError, ValueError):  # pragma: no cover - citation is always file:line
        return 0


def _rule_paragraph(program: IrProgram, rule) -> str:
    """Find the paragraph containing the rule so dead code can be labelled."""
    for name, block in program.paragraphs.items():
        for instruction in walk_block(block):
            if instruction.line == _rule_line(rule) and instruction.args.get("target") == rule.target:
                return name
    return program.entry


def _is_numeric_pic(picture: str) -> bool:
    upper = picture.upper()
    return "9" in upper and "X" not in upper and "A" not in upper


def _cics(program: Program):
    return [item for item in program.coverage.unsupported if item.kind == "CICS"]


def _reject_cics(program: Program, display: str) -> None:
    commands = _cics(program)
    if not commands:
        return
    locations = ", ".join(f"{item.file}:{item.line}" for item in commands)
    raise XrayToolError(
        "CICS_OUT_OF_SCOPE",
        f"module contains {len(commands)} CICS command(s) at {locations}",
        hint="CICS is outside this engine's contract. Convert the batch path and handle "
        "CICS separately; it is reported rather than silently dropped.",
        location=display,
        details={"lines": [item.line for item in commands]},
    )


def _require_rules(program: IrProgram):
    rules = extract_rules(program)
    if not rules:
        raise XrayToolError(
            "NO_RULES",
            f"program {program.name} contains no COMPUTE or ADD/SUBTRACT/MULTIPLY/DIVIDE targets",
            hint="The rules tool extracts arithmetic. A program with only I/O has no monetary rules.",
        )
    return rules


def analyze_module(root: Path, module_path: str) -> AnalysisResult:
    loaded, program, ir = load_program(root, module_path)
    unsupported = [
        UnsupportedConstruct(kind=item.kind, detail=item.detail, file=item.file, line=item.line)
        for item in program.coverage.unsupported
    ]
    complexity, dead = metrics.analyse(program, ir, unsupported=len(unsupported))
    db2 = metrics.db2_dependencies(ir)

    unparsed = [
        item.name
        for item in program.data_items
        if item.pic
        and item.level != 88
        and _is_numeric_pic(item.pic)
        and ir.globals.get(item.name) is not None
        and ir.globals[item.name].pic is None
    ]
    coverage = Coverage(
        unsupported=unsupported,
        cics=[item for item in unsupported if item.kind == "CICS"],
        clean=not unsupported,
        unparsed_pic=unparsed,
        copybooks=loaded.copybooks(),
    )
    return AnalysisResult(
        program=program.name,
        file=loaded.path.name,
        sha256=loaded.sha256,
        encoding=loaded.encoding,
        source_lines=loaded.source_lines,
        complexity_score=complexity.risk_score,
        complexity_grade=complexity.grade,
        complexity=complexity,
        dead_code_percent=dead.percent,
        dead_code=dead,
        db2_tables=db2.tables,
        db2=db2,
        coverage=coverage,
    )


def extract_business_rules(
    root: Path, module_path: str, *, include_evidence: bool = True
) -> RulesResult:
    loaded, program, ir = load_program(root, module_path)
    _reject_cics(program, loaded.display)
    rules = _require_rules(ir)
    lines = loaded.text.splitlines()
    reachable = metrics.reachable_paragraphs(ir)

    rendered: list[Rule] = []
    for rule in rules:
        line = _rule_line(rule)
        evidence = None
        if include_evidence and 0 < line <= len(lines):
            evidence = lines[line - 1].strip()
        rendered.append(
            Rule(
                id=rule.id,
                title=rule.title,
                statement=rule.statement,
                citation=rule.citation,
                file=program.file,
                line=line,
                confidence=rule.confidence,
                target=rule.target,
                computes=list(rule.computes),
                scale=rule.scale,
                rounded=rule.rounded,
                reachable=_rule_paragraph(ir, rule) in reachable,
                evidence=evidence,
            )
        )

    fingerprint = json.dumps(
        [
            [rule.id, rule.statement, rule.citation, rule.scale, rule.rounded]
            for rule in rules
        ],
        ensure_ascii=False,
        sort_keys=True,
    )
    return RulesResult(
        program=program.name,
        file=loaded.path.name,
        sha256=loaded.sha256,
        rule_count=len(rendered),
        ruleset_sha256=_digest(fingerprint),
        rules=rendered,
    )


def _required_inputs(rules, program: IrProgram) -> set[str]:
    targets = {rule.target for rule in rules}
    required: set[str] = set()
    for rule in rules:
        for name in rule.computes:
            if name in targets:
                continue
            variable = program.globals.get(name)
            if variable is None or variable.value is not None:
                continue
            required.add(name)
    return required


def _field_specs(layout) -> list[FieldSpec]:
    specs: list[FieldSpec] = []
    for item in layout or []:
        data = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        specs.append(
            FieldSpec(
                name=normalise(str(data["name"])),
                start=int(data["start"]),
                length=int(data["length"]),
                kind=str(data.get("kind", "text")).lower(),
                scale=int(data.get("scale", 0)),
                signed=bool(data.get("signed", False)),
            )
        )
    return specs


def _prepare_output(root: Path, output_dir: str | None) -> Path | None:
    if not output_dir:
        return None
    root = Path(root).resolve()
    raw = Path(output_dir)
    candidate = raw if raw.is_absolute() else root / raw
    resolved = candidate.resolve()
    if resolved != root and not resolved.is_relative_to(root):
        raise XrayToolError(
            "PATH_ESCAPE",
            f"output directory escapes the workspace: {output_dir}",
            hint=f"Write inside {root}.",
            location=str(output_dir),
        )
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _write_files(out: Path, files: list[GeneratedFile]) -> None:
    for generated in files:
        # The path is published to the caller, so contain every write even if a
        # future producer forgets to build a safe relative path.
        write_text_within(out, generated.path, generated.content, label="generated file")


def generate_equivalence_tests(
    root: Path,
    module_path: str,
    transaction_log_path: str,
    *,
    log_format: str = "csv",
    layout=None,
    encoding: str | None = None,
    package: str = DEFAULT_PACKAGE,
    output_dir: str | None = None,
) -> EquivalenceResult:
    if not isinstance(package, str) or not _PACKAGE_RE.fullmatch(package):
        raise XrayToolError(
            "INVALID_PACKAGE",
            f"invalid Java package: {package!r}",
            hint="Use dot-separated Java identifiers, e.g. com.acme.modernized.",
        )
    loaded, program, ir = load_program(root, module_path)
    _reject_cics(program, loaded.display)
    rules = _require_rules(ir)
    required = _required_inputs(rules, ir)
    targets = [rule.target for rule in rules]

    log_path = resolve_log(Path(root), transaction_log_path)
    data = log_path.read_bytes()
    if log_format == "csv":
        parsed = parse_csv(data, required)
    elif log_format == "fixed":
        selected = encoding if encoding in {"cp037", "utf-8"} else "cp037"
        parsed = parse_fixed(data, _field_specs(layout), required, encoding=selected)
    else:
        raise XrayToolError(
            "TXNLOG_BAD_FORMAT",
            f"unknown log format {log_format!r}",
            hint="Use csv or fixed.",
        )

    read_files = sorted(
        {
            str(instruction.args.get("file")).upper()
            for instruction in ir.instructions()
            if instruction.op == "READ" and instruction.args.get("file")
        }
    )

    # A mainframe extract often covers many programs. Replaying another
    # program's rows through this one would produce plausible but wrong cases.
    matching = [
        record
        for record in parsed.records
        if not record.program or record.program.upper() == program.name.upper()
    ]
    if not matching:
        raise XrayToolError(
            "TXNLOG_PROGRAM_MISMATCH",
            f"transaction log has no record for {program.name}",
            hint="Filter the extract by PROGRAM, or remove that column.",
            details={"program": program.name},
        )

    cases: list[Case] = []
    for record in matching:
        inputs = {
            name: value
            for name, value in record.fields.items()
            if isinstance(value, Decimal)
            and name in ir.globals
            and ir.globals[name].pic is not None
        }
        missing = sorted(required - set(inputs))
        if missing:
            raise XrayToolError(
                "TXNLOG_MISSING_FIELD",
                f"record {record.txn_id} lacks numeric field(s): {', '.join(missing)}",
                hint="Every input the rules read must appear in the log.",
                details={"txn_id": record.txn_id, "missing": missing},
            )
        try:
            result = run(
                ir, records={name: [dict(inputs)] for name in read_files}
            )
        except RuntimeError as exc:
            raise XrayToolError(
                "EXECUTION_FAILED",
                f"legacy IR refused record {record.txn_id}: {exc}",
                hint="Analyse the module first; unsupported constructs must be resolved.",
            ) from exc

        expected = {
            target: result.fields[target]
            for target in targets
            if target in result.fields and isinstance(result.fields[target], Decimal)
        }
        if expected:
            cases.append(Case(record.txn_id, inputs, expected, "txnlog"))

    if not cases:
        raise XrayToolError(
            "NO_TEST_CASES",
            "no transaction produced an observable rule output",
            hint="Check that the log contains the fields the rules read.",
        )

    source = render_junit(program.name, cases, package)
    relative = (
        f"src/test/java/{package.replace('.', '/')}/"
        f"{equivalence_class(program.name)}.java"
    )
    files = [
        GeneratedFile(path=relative, sha256=_digest(source), content=source)
    ]
    out = _prepare_output(Path(root), output_dir)
    if out is not None:
        _write_files(out, files)

    return EquivalenceResult(
        program=program.name,
        file=loaded.path.name,
        test_class=equivalence_class(program.name),
        test_case_count=len(cases),
        suite_sha256=_digest(source),
        oracle=_ORACLE,
        log=LogSummary(
            format=parsed.fmt,
            encoding=parsed.encoding,
            records=len(parsed.records),
            sha256=parsed.sha256,
            columns=parsed.columns,
        ),
        files=files,
        warnings=[
            f"The generated suite asserts against {service_class(program.name)}, "
            "which refactor_to_spring_boot emits; run both tools before executing Maven."
        ],
    )


def _hash_java(files: list[GeneratedFile]) -> str:
    payload = "\n".join(
        f"{file.path}:{file.sha256}"
        for file in files
        if file.path.endswith(".java") or file.path == "pom.xml"
    )
    return _digest(payload)


def refactor_module(
    root: Path,
    module_path: str,
    *,
    llm: str = "off",
    output_dir: str | None = None,
    gateway=None,
) -> RefactorResult:
    loaded, program, ir = load_program(root, module_path)
    _reject_cics(program, loaded.display)
    rules = _require_rules(ir)
    if llm not in {"off", "local"}:
        raise XrayToolError(
            "INVALID_LLM_MODE", f"unknown LLM mode {llm!r}", hint="Use off or local."
        )

    active = gateway
    if llm == "local" and active is None:
        active = OllamaGateway()

    fields, checks = audit_fields(program, ir)
    files: list[GeneratedFile] = []
    with tempfile.TemporaryDirectory(prefix="xray-refactor-") as temp_dir:
        try:
            emit_service(ir, rules, Path(temp_dir), gateway=active)
        except LLMUnavailable as exc:
            raise XrayToolError(
                "LLM_UNAVAILABLE",
                f"local model is unreachable: {exc}",
                hint="Start Ollama on 127.0.0.1:11434, or call again with llm=off.",
            ) from exc
        except UnsafeProposalError as exc:
            raise XrayToolError(
                "LLM_UNSAFE_PROPOSAL",
                f"model proposed forbidden content: {exc}",
                hint="The guard rejects arithmetic and control flow from any model.",
            ) from exc
        except UnsupportedEmission as exc:
            raise XrayToolError(
                "EMISSION_UNSUPPORTED",
                f"deterministic emitter refused the module: {exc}",
                hint="Resolve the construct in the IR; the emitter never writes placeholders.",
            ) from exc

        for path in sorted(Path(temp_dir).rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(temp_dir).as_posix()
            content = path.read_text(encoding="utf-8")
            files.append(
                GeneratedFile(path=relative, sha256=_digest(content), content=content)
            )

    java_source = "\n".join(file.content for file in files if file.path.endswith(".java"))
    checks = checks + audit_java_source(
        java_source, expected_targets=[rule.target for rule in rules]
    )
    checks.append(
        Comp3Check(
            id="JVM_NOT_VERIFIED",
            status="warn",
            detail=(
                "generated Java was not compiled on this appliance: no Spring Boot "
                "classpath is installed. Verify with maven in the target CI stage."
            ),
        )
    )

    failed = [check.id for check in checks if check.status == "fail"]
    safe = not failed
    status = "ok" if safe else "refused"
    java_sha256 = _hash_java(files)
    proposals = sum(1 for file in files if file.path.endswith(".md"))

    if not safe:
        return RefactorResult(
            program=program.name,
            status="refused",
            java_sha256=java_sha256,
            files=[],
            comp3=Comp3Report(fields=fields, checks=checks, safe=False),
            llm=llm,
            llm_proposals=proposals,
            warnings=["Translation refused; no source was returned to the caller."],
            refusal_reason="COMP-3 safety checks failed: " + ", ".join(sorted(failed)),
        )

    out = _prepare_output(Path(root), output_dir)
    if out is not None:
        _write_files(out, files)

    return RefactorResult(
        program=program.name,
        status="ok",
        java_sha256=java_sha256,
        files=files,
        comp3=Comp3Report(fields=fields, checks=checks, safe=True),
        llm=llm,
        llm_proposals=proposals,
        warnings=[
            "Deterministic AST translation only; the model may name and document, "
            "never compute."
        ],
    )
