"""`xray --version` reports the installed distribution version."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from xray import cli, pipeline, snapshot

ROOT = Path(__file__).resolve().parents[2]


def test_version_flag_prints_package_version(capsys, monkeypatch):
    monkeypatch.setattr(cli, "_package_version", lambda: "1.2.3")

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--version"])

    assert excinfo.value.code == 0
    assert capsys.readouterr().out.strip() == "xray 1.2.3"


def test_package_version_falls_back_when_metadata_is_missing(monkeypatch):
    def missing(_name):
        raise cli.PackageNotFoundError(_name)

    monkeypatch.setattr(cli, "_dist_version", missing)

    assert cli._package_version() == "0.0.0+unknown"


def test_declared_version_matches_runtime_constants():
    declared = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = declared["project"]["version"]
    sbom = json.loads((ROOT / "sbom.json").read_text(encoding="utf-8"))

    assert pipeline.VERSION == version
    assert snapshot.VERSION == version
    assert sbom["metadata"]["component"]["version"] == version
