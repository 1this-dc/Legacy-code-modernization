"""The call graph must see statements nested inside READ/IF bodies."""

from pathlib import Path

from xray.cobol.parser import parse_program
from xray.graph.build import build_graph
from xray.ir.lower import lower_program
from xray.ir.model import IrInstr, IrProgram

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures/carddemo"


def test_walk_reaches_nested_blocks():
    nested = IrInstr("PERFORM", 3, {"target": "2000-CALC-INTEREST", "until": None})
    read = IrInstr("READ", 2, {"file": "ACCOUNT-FILE", "not_at_end": [nested]})
    program = IrProgram(name="P", globals={}, paragraphs={"MAIN": [read]}, entry="MAIN")

    assert [i.op for i in program.instructions()] == ["READ", "PERFORM"]


def _graph():
    programs = []
    for path in sorted((FX / "cobol").glob("*.cbl")):
        ast = parse_program(path, [FX / "copybooks"])
        programs.append((ast, lower_program(ast)))
    return build_graph(FX, programs)


def test_only_the_planted_paragraph_is_reported_dead():
    dead = {(d["program"], d["paragraph"]) for d in _graph()["dead"]}
    assert dead == {("CBACT01C", "9000-LEGACY-ADJUSTMENT")}


def test_node_ids_are_namespaced_by_kind():
    ids = {n["id"] for n in _graph()["nodes"]}
    assert {"CPY:CVACT01Y", "DS:PROD.ACCT.MASTER", "JOB:ACCTINT", "TBL:ACCT"} <= ids
    assert "CVACT01Y" not in ids and "ACCTINT" not in ids


def test_program_and_copybook_with_same_name_both_survive(tmp_path):
    from xray.cobol.ast_nodes import Program
    from xray.cobol.coverage import Coverage

    (tmp_path / "cobol").mkdir()
    (tmp_path / "jcl").mkdir()
    (tmp_path / "jcl" / "x.jcl").write_text("//MYJOB JOB\n//S1 EXEC PGM=CVACT01Y\n")
    program = Program(name="CVACT01Y", coverage=Coverage(), file="CVACT01Y.cbl")
    (tmp_path / "cobol" / "CVACT01Y.cbl").write_text("       COPY CVACT01Y.\n")

    kinds = {n["id"]: n["kind"] for n in build_graph(
        tmp_path, [(program, lower_program(program))])["nodes"]}

    # A copybook and program sharing a plain name is common in real estates;
    # neither may overwrite the other.
    assert kinds["CVACT01Y"] == "program"
    assert kinds["CPY:CVACT01Y"] == "copybook"
