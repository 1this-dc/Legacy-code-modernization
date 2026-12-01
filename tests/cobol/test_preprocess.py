from pathlib import Path

from xray.cobol.preprocess import preprocess

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_strips_comments_and_keeps_lines_within_area():
    src = preprocess(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    assert all(not line.lstrip().startswith("*") for line in src.text.splitlines())
    assert all(len(line) <= 72 for line in src.text.splitlines())


def test_column_73_and_beyond_is_dropped(tmp_path):
    p = tmp_path / "seq.cbl"
    p.write_text("       DISPLAY 'X'." + " " * 60 + "SEQ00001\n")
    assert "SEQ00001" not in preprocess(p, []).text


def test_copy_replacing_is_expanded(tmp_path):
    p = tmp_path / "copy.cbl"
    p.write_text("       COPY CVACT01Y REPLACING ==ACCT-ID== BY ==WS-ACCT-ID==.\n")
    src = preprocess(p, [FX / "copybooks"])
    assert "WS-ACCT-ID" in src.text
    assert src.copy_expansions[0].copybook == "CVACT01Y"


def test_missing_copybook_raises(tmp_path):
    import pytest
    from xray.cobol.preprocess import CopybookNotFound

    p = tmp_path / "bad.cbl"
    p.write_text("       COPY NOSUCHBOOK.\n")
    with pytest.raises(CopybookNotFound):
        preprocess(p, [tmp_path])
