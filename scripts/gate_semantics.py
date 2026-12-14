"""Give the failing condition, rationale, evidence, repair and prohibited shortcuts."""
from __future__ import annotations

from typing import Iterable


def problem(what: str, why: str, *, evidence: Iterable[str] = (),
            do: str, forbid: str) -> str:
    lines = ["✗ " + what, "  Why: " + why]
    for e in evidence:
        lines.append("  Evidence: " + str(e))
    lines.append("  Action: " + do)
    lines.append("  Forbidden: " + forbid)
    return "\n".join(lines)


def short(what: str, why: str, *, do: str, forbid: str) -> str:
    """Render one line while retaining the rationale and prohibited shortcuts."""
    return "✗ %s | %s | Action: %s | Forbidden: %s" % (what, why, do, forbid)
