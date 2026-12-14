"""Classify hot and cold records without disk access, clock reads or business defaults.

The caller supplies every threshold from configuration.
Records stay hot during the write grace period
(age_seconds < grace_seconds) or below either threshold.
Cold records must be past that period and meet or
exceed both the age in days and the size in bytes.
"""
from __future__ import annotations

SECONDS_PER_DAY = 86400


def age_seconds(now_ts, mtime_ts):
    """Calculate file age in seconds using the time supplied by clock."""
    return max(0.0, float(now_ts or 0) - float(mtime_ts or 0))


def evaluate(record, threshold):
    """Evaluate one candidate against the thresholds.

    record:    {size_bytes, age_seconds, category}
    threshold: {age_days, min_bytes, grace_seconds}

    Return {cold, reason, checks, category}. Possible reason values follow.
    ``cold`` / ``grace`` / ``age_below`` / ``size_below``。
    """
    size = int(record.get("size_bytes") or 0)
    age = float(record.get("age_seconds") or 0)
    age_days = float(threshold.get("age_days") or 0)
    min_bytes = int(threshold.get("min_bytes") or 0)
    grace = float(threshold.get("grace_seconds") or 0)

    grace_ok = age >= grace
    age_ok = age >= age_days * SECONDS_PER_DAY
    size_ok = size >= min_bytes
    cold = grace_ok and age_ok and size_ok

    if not grace_ok:
        reason = "grace"
    elif not age_ok:
        reason = "age_below"
    elif not size_ok:
        reason = "size_below"
    else:
        reason = "cold"

    return {
        "cold": cold,
        "reason": reason,
        "checks": {"grace_ok": grace_ok, "age_ok": age_ok, "size_ok": size_ok},
        "category": record.get("category") or "",
    }


# Skip small, frequently accessed manifests and metadata. Compression offers little benefit and can harm indexing.
SKIP_NAMES = frozenset({
    "api.yaml", "index.yaml", "messages.yaml", "session-tools.yaml",
    "config.yaml", "config.json", "manifest.json",
})


def is_skipped(name):
    """Skip manifests and metadata. The scanner handles directory and suffix checks."""
    return name in SKIP_NAMES
