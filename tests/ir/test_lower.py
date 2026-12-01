from pathlib import Path

from xray.cobol.parser import parse_program
from xray.ir.lower import lower_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_lowers_every_paragraph_and_keeps_entry():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    assert prog.paragraphs and prog.entry == "MAIN-PARA"


def test_compute_instruction_carries_target_pic_and_rounded_flag():
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    computes = [i for b in prog.paragraphs.values() for i in b if i.op == "COMPUTE"]
    assert len(computes) == 2
    assert computes[0].args["rounded"] is True
    assert computes[0].args["target"] == "WS-DAILY-INT-CALC"
    assert prog.globals["WS-TOTAL-INT"].pic.scale == 2
