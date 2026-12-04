"""The CLI never constructs a model gateway: generation is offline by design."""

from __future__ import annotations

import pytest

from xray import cli


def test_generate_passes_no_gateway(tmp_path, monkeypatch):
    captured: dict = {}

    def fake_generate(snapshot, out, **kwargs):
        captured["snapshot"] = snapshot
        captured["out"] = out
        captured.update(kwargs)
        return []

    monkeypatch.setattr(cli.pipeline, "generate", fake_generate)

    code = cli.main(
        [
            "generate",
            "--snapshot",
            str(tmp_path / "snap"),
            "--out",
            str(tmp_path / "java"),
        ]
    )

    assert code == 0
    assert captured["gateway"] is None


def test_no_llm_flag_is_not_accepted():
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["generate", "--snapshot", "snap", "--out", "java", "--no-llm"])

    assert excinfo.value.code == 2
