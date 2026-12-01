"""Deterministic IR -> Spring Boot emitter.

The emitter never guesses. If a construct cannot be mapped to exact BigDecimal
arithmetic it raises ``UnsupportedEmission`` instead of writing a placeholder,
because a placeholder in a money path is a production incident waiting for a
release window.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from xray.graph.rules import BusinessRule, humanize
from xray.ir.model import IrProgram

_PACKAGE = "com.acme.modernized"
_INDENT = "    "


class UnsupportedEmission(RuntimeError):
    pass


@dataclass
class JavaBundle:
    root: Path
    classes: list[Path] = field(default_factory=list)


def _camel(name: str) -> str:
    parts = re.split(r"[-_]", name.strip().upper())
    if parts and parts[0] == "WS":
        parts = parts[1:]
    if not parts:
        return name.lower()
    head = parts[0].lower()
    return head + "".join(p.capitalize() for p in parts[1:])


def _pascal(name: str) -> str:
    camel = _camel(name)
    return camel[0].upper() + camel[1:] if camel else name


def _literal(value: str) -> str:
    return f'new BigDecimal("{value}")'


def _expr_java(node, resolve) -> str:
    kind = node[0]
    if kind == "num":
        return _literal(str(node[1]))
    if kind == "var":
        return resolve(node[1])
    if kind == "neg":
        return f"{_expr_java(node[1], resolve)}.negate()"
    if kind == "str":
        raise UnsupportedEmission("string literal in money expression")
    if kind == "bin":
        left = _expr_java(node[2], resolve)
        right = _expr_java(node[3], resolve)
        operator = node[1]
        if operator == "+":
            return f"{left}.add({right})"
        if operator == "-":
            return f"{left}.subtract({right})"
        if operator == "*":
            return f"{left}.multiply({right})"
        if operator == "/":
            return f"{left}.divide({right}, MathContext.DECIMAL128)"
    raise UnsupportedEmission(f"cannot emit expression {node!r}")


def _rule_method(rule: BusinessRule) -> str:
    params = ", ".join(f"BigDecimal {_camel(v)}" for v in rule.computes)
    body = _expr_java(
        rule.expr,
        lambda name: _camel(name) if name in rule.computes else _camel(name),
    )
    mode = "HALF_UP" if rule.rounded else "DOWN"
    return (
        f"{_INDENT}public BigDecimal compute{_pascal(rule.target)}({params}) {{\n"
        f"{_INDENT * 2}return {body}.setScale({rule.scale}, RoundingMode.{mode});\n"
        f"{_INDENT}}}\n"
    )


def _evaluate_method(program: IrProgram, rules: list[BusinessRule]) -> str:
    lines = [
        f"{_INDENT}public Map<String, BigDecimal> evaluate(Map<String, BigDecimal> input) {{",
    ]
    produced: dict[str, str] = {}
    for index, rule in enumerate(rules, start=1):
        arguments = []
        for variable in rule.computes:
            if variable in produced:
                arguments.append(produced[variable])
                continue
            local = _camel(variable)
            var = program.globals.get(variable)
            if var is not None and var.value is not None and var.pic is not None:
                # Keep the literal verbatim: stripping trailing zeros turns 1000 into 1.
                literal = var.value
                lines.append(
                    f"{_INDENT * 2}BigDecimal {local} = input.getOrDefault("
                    f"\"{variable}\", {_literal(literal)});"
                )
            else:
                lines.append(
                    f"{_INDENT * 2}BigDecimal {local} = input.get(\"{variable}\");"
                )
            arguments.append(local)
        local_result = _camel(rule.target)
        produced[rule.target] = local_result
        lines.append(
            f"{_INDENT * 2}BigDecimal {local_result} = compute{_pascal(rule.target)}("
            f"{', '.join(arguments)});"
        )
    lines.append(f"{_INDENT * 2}Map<String, BigDecimal> output = new LinkedHashMap<>();")
    for target, local in produced.items():
        lines.append(f"{_INDENT * 2}output.put(\"{target}\", {local});")
    lines.append(f"{_INDENT * 2}return output;")
    lines.append(f"{_INDENT}}}")
    return "\n".join(lines) + "\n"


def _service_source(program: IrProgram, rules: list[BusinessRule]) -> str:
    methods = "\n".join(_rule_method(rule) for rule in rules)
    header = f"""package {_PACKAGE};

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.stereotype.Service;

/**
 * Generated from COBOL program {program.name}. Deterministic arithmetic only:
 * every receiver applies its PICTURE scale with an explicit RoundingMode.
 * Do not hand-edit; regenerate from the snapshot instead.
 */
@Service
public class {program.name}Service {{

"""
    return header + methods + "\n" + _evaluate_method(program, rules) + "}\n"


def _pom() -> str:
    return """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme</groupId>
  <artifactId>modernized</artifactId>
  <version>0.1.0</version>
  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter</artifactId>
      <version>3.3.5</version>
    </dependency>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.3</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
"""


def emit_service(program: IrProgram, rules: list[BusinessRule], out: Path,
                 gateway=None) -> JavaBundle:
    out = Path(out)
    package_dir = out / "src/main/java" / Path(*_PACKAGE.split("."))
    package_dir.mkdir(parents=True, exist_ok=True)

    (out / "pom.xml").write_text(_pom(), encoding="utf-8")
    service_path = package_dir / f"{program.name}Service.java"
    service_path.write_text(_service_source(program, rules), encoding="utf-8")

    if gateway is not None:
        from xray.llm.guard import validate

        proposals_dir = out / "proposals"
        proposals_dir.mkdir(parents=True, exist_ok=True)
        for rule in rules:
            proposal = gateway.propose(f"Name the Java method for {rule.target}: {rule.statement}")
            validate(proposal)
            safe = re.sub(r"[^A-Za-z0-9_.-]", "_", rule.target)
            (proposals_dir / f"{safe}.md").write_text(
                f"# {rule.target}\n\nkind: {proposal.kind}\nmodel: {proposal.model}\n"
                f"status: pending\n\n{proposal.text}\n",
                encoding="utf-8",
            )

    return JavaBundle(root=out, classes=[service_path])
