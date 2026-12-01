from pathlib import Path

import pytest

from xray.codegen.java_emitter import emit_service
from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program
from xray.llm.gateway import Proposal
from xray.llm.guard import UnsafeProposalError, validate

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_arithmetic_proposal_is_rejected():
    with pytest.raises(UnsafeProposalError):
        validate(Proposal("structure", "COMPUTE", "x = a * b", "m"))


def test_unknown_proposal_kind_is_rejected():
    with pytest.raises(UnsafeProposalError):
        validate(Proposal("body", "MAIN", "whatever", "m"))


def test_naming_proposal_is_allowed():
    validate(Proposal("name", "WS-INT-AMT", "accruedInterest", "m"))


def test_llm_on_and_off_produce_identical_java(tmp_path):
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    rules = extract_rules(prog)

    class Chatty:
        def propose(self, request):
            return Proposal("javadoc", "MAIN-PARA", "Computes interest.", "fake")

    a = [p.read_bytes() for p in emit_service(prog, rules, tmp_path / "a").classes]
    b = [p.read_bytes() for p in emit_service(prog, rules, tmp_path / "b", gateway=Chatty()).classes]
    assert a == b
