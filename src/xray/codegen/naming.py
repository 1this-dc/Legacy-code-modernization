"""Java-safe names derived from COBOL program names.

COBOL program names may contain hyphens (``MY-PROG``), which are not valid in a
Java class name. The mapping here is deterministic: only characters that cannot
appear in a Java identifier are replaced, and the original spelling is kept when
it is already valid. Two COBOL names can still map to one Java name; callers
that emit several programs must reject that collision rather than overwrite a
file.
"""

from __future__ import annotations

import re

_INVALID = re.compile(r"[^A-Za-z0-9_]")
_REPEATED = re.compile(r"_{2,}")


def program_prefix(name: str) -> str:
    """Return a valid Java identifier body for a COBOL program name."""
    cleaned = _INVALID.sub("_", str(name).strip())
    cleaned = _REPEATED.sub("_", cleaned).strip("_")
    if not cleaned:
        return "Program"
    if cleaned[0].isdigit():
        cleaned = "P" + cleaned
    return cleaned


def service_class(name: str) -> str:
    return f"{program_prefix(name)}Service"


def equivalence_class(name: str) -> str:
    return f"{program_prefix(name)}EquivalenceTest"
