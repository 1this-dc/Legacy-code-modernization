"""Tier-B is optional: run it when a real GnuCOBOL compiler is installed."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _cobc() -> str | None:
    return os.environ.get("COBC") or shutil.which("cobc")


@pytest.mark.skipif(_cobc() is None, reason="GnuCOBOL cobc is not installed")
def test_cobc_matches_reference_and_python_interpreter():
    result = subprocess.run(
        [sys.executable, "scripts/tier_b_oracle.py",
         "--corpus", "fixtures/corpus_commercial_loan", "--skip-java"],
        cwd=ROOT, capture_output=True, text=True, timeout=600,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "tier-b: ok" in result.stdout
    assert "cases=12" in result.stdout
    assert "fields=26" in result.stdout
