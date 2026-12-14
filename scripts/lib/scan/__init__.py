"""Scan modules, capabilities, calls, function references, frontend controls and demand-to-test mappings.

The dead-code gate consumes these structured results.
Higher test layers can reuse the same parsers.
"""
from __future__ import annotations

from . import demand, js_scan, python_scan  # noqa: F401

__all__ = ["demand", "js_scan", "python_scan"]
