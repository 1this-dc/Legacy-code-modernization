from decimal import Decimal
from pathlib import Path

import pytest

from xray.cobol.parser import parse_program
from xray.ir.interp import run
from xray.ir.lower import lower_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _prog(name):
    return lower_program(parse_program(FX / f"cobol/{name}.cbl", [FX / "copybooks"]))


def test_interest_accrual_matches_hand_computed_value():
    result = run(
        _prog("CBACT04C"),
        records={"ACCOUNT-FILE": [{"ACCT-CURR-BAL": Decimal("1000.00")}]},
    )
    assert result.unsupported == []
    assert result.fields["WS-TOTAL-INT"] == Decimal("4.31")


def test_second_account_value():
    result = run(
        _prog("CBACT04C"),
        records={"ACCOUNT-FILE": [{"ACCT-CURR-BAL": Decimal("2000.00")}]},
    )
    assert result.fields["WS-TOTAL-INT"] == Decimal("8.63")


def test_db2_select_then_update_posts_the_transaction():
    db = {"ACCT": [{"ACCT_ID": 12345678901, "ACCT_CURR_BAL": Decimal("1000.00")}]}
    result = run(_prog("CBTRN02C"), db=db)
    assert result.fields["WS-BALANCE"] == Decimal("1250.75")
    assert db["ACCT"][0]["ACCT_CURR_BAL"] == Decimal("1250.75")


def test_interpreter_is_deterministic():
    a = run(_prog("CBTRN02C"), db={"ACCT": [{"ACCT_ID": 12345678901, "ACCT_CURR_BAL": Decimal("10.00")}]})
    b = run(_prog("CBTRN02C"), db={"ACCT": [{"ACCT_ID": 12345678901, "ACCT_CURR_BAL": Decimal("10.00")}]})
    assert a.fields == b.fields


def test_unsupported_construct_blocks_execution():
    prog = _prog("CBACT04C")
    from xray.cobol.coverage import UnsupportedConstruct

    prog.unsupported = [UnsupportedConstruct("CICS", "RETURN", "x.cbl", 3)]
    with pytest.raises(RuntimeError, match="unsupported"):
        run(prog)
