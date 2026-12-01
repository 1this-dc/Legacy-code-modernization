"""Wire contracts for the four MCP tools.

These models are the published schema. They are deliberately explicit: an agent
reads ``complexity_score`` and ``dead_code_percent`` from the same object it uses
to decide whether a module is safe to translate, so field names are part of the
API and must not drift silently.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ParagraphMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    line: int
    statements: int
    cyclomatic: int
    cognitive: int
    max_nesting: int


class Complexity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    risk_score: float
    grade: str
    method: str
    statements: int
    paragraphs: int
    cyclomatic_total: int
    max_paragraph_cyclomatic: int
    cognitive_total: int
    max_nesting_depth: int
    per_paragraph: list[ParagraphMetric] = Field(default_factory=list)


class DeadCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    percent: float
    paragraph_percent: float
    statements: int
    dead_statements: int
    paragraphs: list[str] = Field(default_factory=list)


class Db2Table(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    operations: list[str] = Field(default_factory=list)
    read: bool
    write: bool
    lines: list[int] = Field(default_factory=list)


class Db2Dependencies(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tables: list[Db2Table] = Field(default_factory=list)
    statement_count: int = 0
    unresolved_lines: list[int] = Field(default_factory=list)


class UnsupportedConstruct(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    detail: str
    file: str
    line: int


class Coverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    unsupported: list[UnsupportedConstruct] = Field(default_factory=list)
    cics: list[UnsupportedConstruct] = Field(default_factory=list)
    clean: bool
    unparsed_pic: list[str] = Field(default_factory=list)
    copybooks: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: str
    file: str
    sha256: str
    encoding: str
    source_lines: int
    complexity_score: float
    complexity_grade: str
    complexity: Complexity
    dead_code_percent: float
    dead_code: DeadCode
    db2_tables: list[Db2Table] = Field(default_factory=list)
    db2: Db2Dependencies
    coverage: Coverage


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    statement: str
    citation: str
    file: str
    line: int
    confidence: str
    target: str
    computes: list[str] = Field(default_factory=list)
    scale: int
    rounded: bool
    reachable: bool
    evidence: str | None = None


class RulesResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: str
    file: str
    sha256: str
    rule_count: int
    ruleset_sha256: str
    rules: list[Rule] = Field(default_factory=list)


class GeneratedFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str
    content: str


class LogSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: str
    encoding: str
    records: int
    sha256: str
    columns: list[str] = Field(default_factory=list)


class EquivalenceResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: str
    file: str
    test_class: str
    test_case_count: int
    suite_sha256: str
    oracle: str
    log: LogSummary
    files: list[GeneratedFile] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FieldLayoutInput(BaseModel):
    """One fixed-width field in a mainframe transaction log."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., description="COBOL field name, e.g. ACCT-CURR-BAL", min_length=1)
    start: int = Field(..., description="Zero-based byte offset of the field", ge=0)
    length: int = Field(..., description="Field length in bytes", ge=1, le=256)
    kind: str = Field(
        default="text",
        description="Encoded type: text, zoned (DISPLAY numeric) or comp3 (packed decimal)",
    )
    scale: int = Field(default=0, description="Decimal places for zoned/comp3 fields", ge=0, le=18)
    signed: bool = Field(default=False, description="Whether the field carries a sign")


class Comp3Field(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    pic: str
    digits: int | None
    scale: int | None
    signed: bool | None
    usage: str
    byte_length: int | None


class Comp3Check(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    status: str
    detail: str


class Comp3Report(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: list[Comp3Field] = Field(default_factory=list)
    checks: list[Comp3Check] = Field(default_factory=list)
    safe: bool


class RefactorResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: str
    status: str
    java_sha256: str
    files: list[GeneratedFile] = Field(default_factory=list)
    comp3: Comp3Report
    llm: str
    llm_proposals: int
    warnings: list[str] = Field(default_factory=list)
    refusal_reason: str | None = None
