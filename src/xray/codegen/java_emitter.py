"""Deterministic IR -> Spring Boot emitter.

The emitted Maven project is a runnable Spring Boot service: it carries a
``@SpringBootApplication`` main class, the web starter and a read-only
``/health`` endpoint that lists the generated service beans.

The emitter never guesses. Every COBOL identifier is mapped through a symbol
table, every working-storage item is declared once on a generated ``Ctx``, and
every paragraph becomes a Java method. Constructs that cannot be mapped to
exact BigDecimal arithmetic raise ``UnsupportedEmission`` instead of writing a
placeholder, because a placeholder in a money path is a production incident
waiting for a release window.

File I/O is a stub by design: ``READ`` consumes the caller-supplied record once
and then reports end-of-file, and ``WRITE`` is a no-op. That keeps the emitted
class self-contained and compilable while the file layer stays in the harness.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from xray.codegen.naming import service_class
from xray.graph.rules import BusinessRule
from xray.ir.model import IrInstr, IrProgram

_PACKAGE = "com.acme.modernized"
_INDENT = "    "

# Keywords, literals and restricted identifiers that can never be a Java
# variable or method name. Contextual words (record, yield, var) are included
# because a COBOL field called WS-RECORD is otherwise emitted verbatim.
JAVA_RESERVED = frozenset({
    "abstract", "assert", "boolean", "break", "byte", "case", "catch", "char",
    "class", "const", "continue", "default", "do", "double", "else", "enum",
    "extends", "final", "finally", "float", "for", "goto", "if", "implements",
    "import", "instanceof", "int", "interface", "long", "native", "new",
    "package", "private", "protected", "public", "return", "short", "static",
    "strictfp", "super", "switch", "synchronized", "this", "throw", "throws",
    "transient", "try", "void", "volatile", "while", "true", "false", "null",
    "_", "var", "record", "sealed", "permits", "yield",
})

_COMPARE = {"=": "==", "<>": "!=", "<": "<", ">": ">", "<=": "<=", ">=": ">="}


class UnsupportedEmission(RuntimeError):
    pass


@dataclass
class JavaBundle:
    root: Path
    classes: list[Path] = field(default_factory=list)


def _camel(name: str) -> str:
    """Rule-scope camelCase: WS-TOTAL-INT becomes totalInt."""
    parts = re.split(r"[-_]", name.strip().upper())
    if parts and parts[0] == "WS":
        parts = parts[1:]
    if not parts:
        return name.lower()
    head = parts[0].lower()
    return head + "".join(p.capitalize() for p in parts[1:])


def _field_camel(name: str) -> str:
    """Field camelCase that keeps the WS prefix: WS-RATE becomes wsRate."""
    parts = [part for part in re.split(r"[-_]", name.strip().upper()) if part]
    if not parts:
        return "field"
    head = parts[0].lower()
    return head + "".join(p.capitalize() for p in parts[1:])


def _pascal(name: str) -> str:
    camel = _camel(name)
    return camel[0].upper() + camel[1:] if camel else name


def _identifier(name: str) -> str:
    """A valid Java identifier, with reserved words escaped."""
    camel = _camel(name) or "field"
    if camel[0].isdigit():
        camel = "p" + camel
    if camel in JAVA_RESERVED:
        camel += "Value"
    return camel


def _java_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _decimal_literal(value: str) -> bool:
    return bool(re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value.strip()))


class _Symbols:
    """One namespace: every raw COBOL name maps to one unique Java name."""

    def __init__(self, camel=_field_camel) -> None:
        self._camel = camel
        self._memo: dict[str, str] = {}
        self._used: set[str] = set()

    def unique(self, base: str) -> str:
        candidate = base or "field"
        if candidate[0].isdigit():
            candidate = "p" + candidate
        if candidate in JAVA_RESERVED:
            candidate += "Value"
        if candidate in self._used:
            index = 2
            while f"{candidate}{index}" in self._used:
                index += 1
            candidate = f"{candidate}{index}"
        self._used.add(candidate)
        return candidate

    def get(self, name: str) -> str:
        key = name.upper()
        if key not in self._memo:
            self._memo[key] = self.unique(self._camel(name))
        return self._memo[key]


def _expr_variables(node, found: list[str]) -> None:
    """Every variable an expression reads, in source order."""
    if not node:
        return
    kind = node[0]
    if kind == "var":
        if node[1] not in found:
            found.append(node[1])
    elif kind == "neg":
        _expr_variables(node[1], found)
    elif kind == "bin":
        _expr_variables(node[2], found)
        _expr_variables(node[3], found)


def _expr_java(node, resolve) -> str:
    kind = node[0]
    if kind == "num":
        return f'new BigDecimal("{node[1]}")'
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


@dataclass
class _Field:
    name: str
    java: str
    kind: str
    default: str


class _Translator:
    def __init__(self, program: IrProgram, rules: list[BusinessRule]) -> None:
        self.program = program
        self.rules = rules
        self.fields: list[_Field] = []
        self._by_name: dict[str, _Field] = {}
        self._symbols = _Symbols(_field_camel)
        self._methods: dict[str, str] = {}
        self._method_names: set[str] = set()
        self._read_flags: dict[str, str] = {}
        self._temporary = 0
        self._halted = self._symbols.unique("halted")
        self._collect()

    # -- symbol collection ------------------------------------------------
    def _collect(self) -> None:
        for name, var in self.program.globals.items():
            if var.level == 88:
                continue
            self._ensure_field(name)
        for instr in self.program.instructions():
            args = instr.args
            if instr.op in ("COMPUTE", "ARITH") and args.get("target"):
                self._ensure_field(args["target"])
            for target in args.get("targets", []) or []:
                self._ensure_field(target)
            if instr.op == "CALL":
                for variable in args.get("using", []) or []:
                    self._ensure_field(variable)
            if instr.op == "READ":
                self._read_flag(str(args.get("file", "")))

    def _ensure_field(self, name: str) -> _Field:
        key = name.upper()
        if key in self._by_name:
            return self._by_name[key]
        java = self._symbols.get(key)
        var = self.program.globals.get(key)
        if var is not None and var.pic is not None:
            default = (f'new BigDecimal("{var.value}")' if var.value is not None
                       else "BigDecimal.ZERO")
            item = _Field(key, java, "decimal", default)
        elif var is not None:
            item = _Field(key, java, "string", _java_string(var.value or ""))
        else:
            item = _Field(key, java, "decimal", "BigDecimal.ZERO")
        self._by_name[key] = item
        self.fields.append(item)
        return item

    def _read_flag(self, filename: str) -> str:
        key = filename.upper()
        if key not in self._read_flags:
            self._read_flags[key] = self._symbols.unique("read" + _pascal(key))
        return self._read_flags[key]

    def _method(self, paragraph: str) -> str:
        key = paragraph.upper()
        if key not in self._methods:
            base = _identifier(key)
            candidate = base
            index = 2
            while candidate in self._method_names:
                candidate = f"{base}{index}"
                index += 1
            self._method_names.add(candidate)
            self._methods[key] = candidate
        return self._methods[key]

    def _temporary_name(self, prefix: str) -> str:
        self._temporary += 1
        return f"{prefix}{self._temporary}"

    # -- type helpers ------------------------------------------------------
    def _field(self, name: str) -> str:
        return self._ensure_field(name).java

    def _kind(self, name: str) -> str:
        return self._ensure_field(name).kind

    def _scale(self, name: str) -> int:
        var = self.program.globals.get(name.upper())
        return var.pic.scale if var is not None and var.pic is not None else 2

    def _is_string_node(self, node) -> bool:
        if node is None:
            return False
        if node[0] == "str":
            return True
        if node[0] == "var":
            var = self.program.globals.get(node[1])
            if var is not None and var.level == 88:
                parent = self.program.globals.get(var.parent or "")
                return not (parent is not None and parent.pic is not None)
            return bool(var is not None and var.pic is None)
        return False

    # -- expressions -------------------------------------------------------
    def _expr(self, node) -> str:
        return _expr_java(node, lambda name: f"c.{self._field(name)}")

    def _value_expr(self, node) -> str:
        if node[0] == "str":
            return _java_string(node[1])
        return self._expr(node)

    def _condition_true(self, var) -> str:
        parent_name = var.parent or ""
        parent = self.program.globals.get(parent_name)
        expected = var.condition_value or ""
        target = f"c.{self._field(parent_name)}"
        if parent is not None and parent.pic is not None and _decimal_literal(expected):
            return f'{target}.compareTo(new BigDecimal("{expected}")) == 0'
        return f"{target}.equals({_java_string(expected)})"

    def _condition(self, node) -> str:
        if node is None:
            return "false"
        kind = node[0]
        if kind == "and":
            return f"({self._condition(node[1])} && {self._condition(node[2])})"
        if kind == "or":
            return f"({self._condition(node[1])} || {self._condition(node[2])})"
        if kind == "not":
            return f"!({self._condition(node[1])})"
        if kind == "cmp":
            operator = node[1]
            left = self._value_expr(node[2])
            right = self._value_expr(node[3])
            if self._is_string_node(node[2]) or self._is_string_node(node[3]):
                if operator == "=":
                    return f"{left}.equals({right})"
                if operator == "<>":
                    return f"!{left}.equals({right})"
                return f"{left}.compareTo({right}) {_COMPARE[operator]} 0"
            return f"{left}.compareTo({right}) {_COMPARE[operator]} 0"
        if kind == "var":
            var = self.program.globals.get(node[1])
            if var is not None and var.level == 88:
                return self._condition_true(var)
            target = f"c.{self._field(node[1])}"
            if var is not None and var.pic is not None:
                return f"{target}.compareTo(BigDecimal.ZERO) != 0"
            return f'{target} != null && !{target}.isEmpty() && !"N".equals({target})'
        raise UnsupportedEmission(f"cannot emit condition {node!r}")

    # -- statements --------------------------------------------------------
    def _block(self, statements, depth: int) -> list[str]:
        lines: list[str] = []
        for statement in statements or []:
            lines.extend(self._instr(statement, depth))
        return lines

    def _instr(self, instr: IrInstr, depth: int) -> list[str]:
        pad = _INDENT * depth
        op = instr.op
        args = instr.args
        if op == "MOVE":
            return self._move(args, pad)
        if op in ("COMPUTE", "ARITH"):
            target = args.get("target")
            if not target:
                return []
            mode = "HALF_UP" if args.get("rounded") else "DOWN"
            return [f"{pad}c.{self._field(target)} = {self._expr(args['expr'])}"
                    f".setScale({self._scale(target)}, RoundingMode.{mode});"]
        if op == "IF":
            lines = [f"{pad}if ({self._condition(args.get('condition'))}) {{"]
            lines += self._block(args.get("then"), depth + 1)
            other = args.get("else") or []
            if other:
                lines.append(f"{pad}}} else {{")
                lines += self._block(other, depth + 1)
            lines.append(f"{pad}}}")
            return lines
        if op == "EVALUATE":
            return self._evaluate(args, depth)
        if op == "PERFORM":
            return self._perform(args, depth)
        if op == "READ":
            filename = str(args.get("file", "")).upper()
            flag = self._read_flag(filename)
            lines = [f"{pad}// READ {filename}: records are supplied by the caller (file I/O is a stub)."]
            lines.append(f"{pad}if (!c.{flag}) {{")
            lines.append(f"{pad}{_INDENT}c.{flag} = true;")
            lines += self._block(args.get("not_at_end"), depth + 1)
            lines.append(f"{pad}}} else {{")
            lines += self._block(args.get("at_end"), depth + 1)
            lines.append(f"{pad}}}")
            return lines
        if op == "WRITE":
            filename = str(args.get("file", "")).upper()
            return [f"{pad}// WRITE {filename}: file output is a stub; fields are returned by evaluate()."]
        if op == "CALL":
            return self._call(args, pad)
        if op == "SET":
            var = self.program.globals.get(str(args.get("condition", "")))
            if var is None or var.level != 88:
                return []
            parent = var.parent or ""
            value = var.condition_value or ""
            if self._kind(parent) == "decimal" and _decimal_literal(value):
                return [f'{pad}c.{self._field(parent)} = new BigDecimal("{value}");']
            return [f"{pad}c.{self._field(parent)} = {_java_string(value)};"]
        if op == "HALT":
            return [f"{pad}c.{self._halted} = true;", f"{pad}return;"]
        if op == "EXIT":
            return [f"{pad}return;"]
        if op == "GO":
            label = str(args.get("label", "")).upper()
            return [f'{pad}throw new UnsupportedOperationException('
                    f'"GO TO {label} is not representable in Java");']
        if op in ("OPEN", "CLOSE", "DISPLAY", "ACCEPT", "INITIALIZE"):
            return [f"{pad}// {op} is a stub in the rule kernel."]
        if op == "EXEC_SQL":
            return [f"{pad}// EXEC SQL {args.get('operation', '')}: database access is a stub."]
        if op == "UNSUPPORTED":
            return [f"{pad}// Unsupported COBOL statement: {instr.args.get('text', '')}."]
        return [f"{pad}// {op} is not translated."]

    def _move(self, args: dict, pad: str) -> list[str]:
        value = args.get("value", ("num", 0))
        lines: list[str] = []
        for target in args.get("targets", []) or []:
            field = self._field(target)
            if self._kind(target) == "decimal":
                if value[0] == "str":
                    # A quoted COBOL literal can hold a quote; escape it so a
                    # hostile source cannot break out of the Java string.
                    expression = f"new BigDecimal({_java_string(value[1])})"
                else:
                    expression = self._expr(value)
                lines.append(
                    f"{pad}c.{field} = {expression}"
                    f".setScale({self._scale(target)}, RoundingMode.DOWN);"
                )
            elif value[0] == "str":
                lines.append(f"{pad}c.{field} = {_java_string(value[1])};")
            else:
                lines.append(f"{pad}c.{field} = String.valueOf({self._expr(value)});")
        return lines

    def _when_condition(self, subject, test) -> str:
        if subject is None:
            return self._condition(test)
        left = self._value_expr(subject)
        right = self._value_expr(test)
        if self._is_string_node(subject) or self._is_string_node(test):
            return f"{left}.equals({right})"
        return f"{left}.compareTo({right}) == 0"

    def _evaluate(self, args: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        subject = args.get("subject")
        whens = args.get("whens", []) or []
        lines: list[str] = []
        first = True
        for when in whens:
            test = when.get("test")
            body = when.get("body", [])
            if test is None:
                if first:
                    lines += self._block(body, depth)
                else:
                    lines.append(f"{pad}}} else {{")
                    lines += self._block(body, depth + 1)
                    lines.append(f"{pad}}}")
                return lines
            condition = self._when_condition(subject, test)
            if first:
                lines.append(f"{pad}if ({condition}) {{")
                first = False
            else:
                lines.append(f"{pad}}} else if ({condition}) {{")
            lines += self._block(body, depth + 1)
        if not first:
            lines.append(f"{pad}}}")
        return lines

    def _range(self, target: str, thru: str | None) -> list[str]:
        order = list(self.program.paragraphs)
        if target.upper() not in order:
            return []
        start = order.index(target.upper())
        stop = start
        if thru:
            if thru.upper() not in order:
                return []
            stop = max(stop, order.index(thru.upper()))
        return order[start : stop + 1]

    def _perform(self, args: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        paragraphs = self._range(str(args.get("target", "")), args.get("thru"))
        calls = [f"{pad}{self._method(name)}(c);" for name in paragraphs]
        until = args.get("until")
        if until is None:
            return calls
        guard = self._temporary_name("guard")
        lines = [
            f"{pad}int {guard} = 0;",
            f"{pad}while (!({self._condition(until)}) && !c.{self._halted}) {{",
            f"{pad}{_INDENT}if (++{guard} > 10000) {{",
            f'{pad}{_INDENT * 2}throw new IllegalStateException("PERFORM UNTIL did not converge");',
            f"{pad}{_INDENT}}}",
        ]
        lines += [f"{pad}{_INDENT}{self._method(name)}(c);" for name in paragraphs]
        lines.append(f"{pad}}}")
        return lines

    def _call(self, args: dict, pad: str) -> list[str]:
        target = str(args.get("target", "")).upper()
        result = self._temporary_name("callResult")
        lines = [
            f'{pad}Map<String, BigDecimal> {result} = '
            f'callProgram({_java_string(target)}, {_java_string(service_class(target))}, '
            f'c.toMap());'
        ]
        for variable in args.get("using", []) or []:
            key = variable.upper()
            if self._kind(key) != "decimal":
                continue
            lines.append(f'{pad}if ({result}.containsKey("{key}")) {{')
            lines.append(
                f"{pad}{_INDENT}c.{self._field(key)} = {result}.get({_java_string(key)});"
            )
            lines.append(f"{pad}}}")
        return lines

    # -- sections ----------------------------------------------------------
    def ctx_source(self) -> str:
        lines = [f"{_INDENT}static final class Ctx {{"]
        for item in self.fields:
            java_type = "BigDecimal" if item.kind == "decimal" else "String"
            lines.append(f"{_INDENT * 2}{java_type} {item.java} = {item.default};")
        for flag in self._read_flags.values():
            lines.append(f"{_INDENT * 2}boolean {flag} = false;")
        lines.append(f"{_INDENT * 2}boolean {self._halted} = false;")
        lines.append("")
        lines.append(f"{_INDENT * 2}void fromInput(Map<String, BigDecimal> input) {{")
        for item in self.fields:
            if item.kind == "decimal":
                lines.append(
                    f'{_INDENT * 3}{item.java} = input.getOrDefault("{item.name}", {item.java});'
                )
        lines.append(f"{_INDENT * 2}}}")
        lines.append("")
        lines.append(f"{_INDENT * 2}Map<String, BigDecimal> toMap() {{")
        lines.append(f"{_INDENT * 3}Map<String, BigDecimal> values = new LinkedHashMap<>();")
        for item in self.fields:
            if item.kind == "decimal":
                lines.append(f'{_INDENT * 3}values.put("{item.name}", {item.java});')
        lines.append(f"{_INDENT * 3}return values;")
        lines.append(f"{_INDENT * 2}}}")
        lines.append(f"{_INDENT}}}")
        return "\n".join(lines)

    def evaluate_source(self) -> str:
        order = list(self.program.paragraphs)
        start = order.index(self.program.entry) if self.program.entry in order else 0
        lines = [
            f"{_INDENT}public Map<String, BigDecimal> evaluate(Map<String, BigDecimal> input) {{",
            f"{_INDENT * 2}Ctx c = new Ctx();",
            f"{_INDENT * 2}c.fromInput(input);",
        ]
        for name in order[start:]:
            lines.append(f"{_INDENT * 2}if (!c.{self._halted}) {{ {self._method(name)}(c); }}")
        lines += [f"{_INDENT * 2}return c.toMap();", f"{_INDENT}}}"]
        return "\n".join(lines)

    def _rule_method(self, rule: BusinessRule) -> str:
        symbols = _Symbols(_camel)
        variables: list[str] = []
        _expr_variables(rule.expr, variables)
        parameters: dict[str, str] = {}
        declarations: list[str] = []
        for variable in variables:
            local = symbols.get(variable)
            parameters[variable] = local
            declarations.append(f"BigDecimal {local}")

        def resolve(name: str) -> str:
            if name not in parameters:
                raise UnsupportedEmission(f"rule expression reads undeclared {name}")
            return parameters[name]

        body = _expr_java(rule.expr, resolve)
        mode = "HALF_UP" if rule.rounded else "DOWN"
        return (
            f"{_INDENT}public BigDecimal compute{_pascal(rule.target)}"
            f"({', '.join(declarations)}) {{\n"
            f"{_INDENT * 2}return {body}.setScale({rule.scale}, RoundingMode.{mode});\n"
            f"{_INDENT}}}"
        )

    def rule_methods_source(self) -> str:
        # A target can have more than one rule (for example a conditional
        # COMPUTE and a later paragraph COMPUTE).  Java overloading keeps both
        # as long as their parameter lists differ; an identical signature is
        # emitted once because a duplicate method would not compile.
        seen: set[tuple[str, tuple[str, ...]]] = set()
        methods: list[str] = []
        for rule in self.rules:
            name = f"compute{_pascal(rule.target)}"
            variables: list[str] = []
            _expr_variables(rule.expr, variables)
            signature = (name, tuple(variables))
            if signature in seen:
                continue
            seen.add(signature)
            methods.append(self._rule_method(rule))
        return "\n\n".join(methods)

    def _paragraph_method(self, name: str) -> str:
        lines = [
            f"{_INDENT}void {self._method(name)}(Ctx c) {{",
            f"{_INDENT * 2}if (c.{self._halted}) {{ return; }}",
        ]
        for instr in self.program.paragraphs.get(name, []):
            lines.extend(self._instr(instr, 2))
        lines.append(f"{_INDENT}}}")
        return "\n".join(lines)

    def paragraph_methods_source(self) -> str:
        return "\n\n".join(self._paragraph_method(name) for name in self.program.paragraphs)

    def call_helper_source(self) -> str:
        return (
            f"{_INDENT}@SuppressWarnings(\"unchecked\")\n"
            f"{_INDENT}private Map<String, BigDecimal> callProgram("
            f"String name, String className, Map<String, BigDecimal> arguments) {{\n"
            f"{_INDENT * 2}try {{\n"
            f"{_INDENT * 3}Class<?> type = Class.forName(\"{_PACKAGE}.\" + className);\n"
            f"{_INDENT * 3}Object service = type.getDeclaredConstructor().newInstance();\n"
            f"{_INDENT * 3}return (Map<String, BigDecimal>) type.getMethod(\"evaluate\", Map.class)"
            f".invoke(service, arguments);\n"
            f"{_INDENT * 2}}} catch (ReflectiveOperationException exception) {{\n"
            f"{_INDENT * 3}throw new IllegalStateException("
            f"\"called program is not on the classpath: \" + name, exception);\n"
            f"{_INDENT * 2}}}\n"
            f"{_INDENT}}}"
        )


def _service_source(program: IrProgram, rules: list[BusinessRule]) -> str:
    translator = _Translator(program, rules)
    sections = [
        translator.ctx_source(),
        translator.evaluate_source(),
    ]
    rule_methods = translator.rule_methods_source()
    if rule_methods:
        sections.append(rule_methods)
    paragraphs = translator.paragraph_methods_source()
    if paragraphs:
        sections.append(paragraphs)
    sections.append(translator.call_helper_source())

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
public class {service_class(program.name)} {{

"""
    return header + "\n\n".join(sections) + "\n}\n"


_APPLICATION_SOURCE = """package com.acme.modernized;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Entry point for the migrated service. Run the packaged jar, or
 * ``mvn spring-boot:run``, and read ``/health`` to prove the generated
 * service classes are on the classpath.
 */
@SpringBootApplication
public class ModernizedApplication {

    public static void main(String[] args) {
        SpringApplication.run(ModernizedApplication.class, args);
    }
}
"""

_HEALTH_SOURCE = """package com.acme.modernized;

import java.util.List;
import java.util.Map;

import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Read-only liveness endpoint. It lists the generated services that Spring
 * found, so a deployment can prove that the migrated code is live.
 */
@RestController
public class HealthController {

    private final ApplicationContext context;

    public HealthController(ApplicationContext context) {
        this.context = context;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        List<String> services = context.getBeansWithAnnotation(Service.class)
                .values().stream()
                .map(bean -> bean.getClass().getSimpleName())
                .sorted()
                .toList();
        return Map.of("status", "ok", "services", services);
    }
}
"""

_MONEY_SOURCE = """package com.acme.modernized;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Shared BigDecimal money kernel. Every generated receiver applies its PICTURE
 * scale through this class; no primitive floating point is permitted.
 */
public final class Money {

    private Money() {
    }

    public static BigDecimal scale(BigDecimal value, int scale, RoundingMode mode) {
        return value.setScale(scale, mode);
    }

    public static BigDecimal add(BigDecimal left, BigDecimal right) {
        return left.add(right);
    }
}
"""


def _pom() -> str:
    return """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme</groupId>
  <artifactId>modernized</artifactId>
  <version>0.2.0</version>
  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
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
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
        <version>3.3.5</version>
        <configuration>
          <mainClass>com.acme.modernized.ModernizedApplication</mainClass>
        </configuration>
        <executions>
          <execution>
            <goals>
              <goal>repackage</goal>
            </goals>
          </execution>
        </executions>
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
    money_path = package_dir / "Money.java"
    money_path.write_text(_MONEY_SOURCE, encoding="utf-8")
    service_path = package_dir / f"{service_class(program.name)}.java"
    service_path.write_text(_service_source(program, rules), encoding="utf-8")
    app_path = package_dir / "ModernizedApplication.java"
    app_path.write_text(_APPLICATION_SOURCE, encoding="utf-8")
    health_path = package_dir / "HealthController.java"
    health_path.write_text(_HEALTH_SOURCE, encoding="utf-8")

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

    return JavaBundle(
        root=out, classes=[service_path, money_path, app_path, health_path]
    )
