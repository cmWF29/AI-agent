"""Collect assertions without raising exceptions and include failed items in the failure summary.

Layered tests record observations in Recorder in place of direct unittest.assert*
calls. This lets each layer finish before reporting all failures together.
"""
from __future__ import annotations

from typing import List

from report import Check


class Recorder:
    def __init__(self) -> None:
        self._checks: List[Check] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self._checks.append(Check(name, bool(ok), detail))

    def expect(self, name: str, cond: bool, detail: str = "") -> None:
        """Record a pass when cond is true."""
        self.check(name, cond, detail)

    def equal(self, name: str, actual, expected, detail: str = "") -> None:
        ok = actual == expected
        self.check(name, ok, detail or "实际 %r ≠ 期望 %r" % (actual, expected))

    def truthy(self, name: str, value, detail: str = "") -> None:
        self.check(name, bool(value), detail or "值为假: %r" % (value,))

    def check_true(self, name: str, cond: bool, detail: str = "") -> None:
        self.check(name, cond, detail)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self._checks)

    @property
    def checks(self) -> List[Check]:
        return list(self._checks)

    def failed(self) -> List[Check]:
        return [c for c in self._checks if not c.ok]
