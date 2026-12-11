"""Bounded self-healing controls for the sales pipeline.

The watchdog may recover transient discovery failures and report diagnostics. It
never relaxes country, consent, opt-out, MX, or human-approval requirements.
"""
from typing import Callable, Any


def discover_with_fallback(primary: Callable[[], list], fallback: Callable[[], list],
                           events: list, label: str) -> list:
    """Run primary discovery; invoke keyless fallback on exception or zero results."""
    primary_error = None
    try:
        results = primary() or []
    except Exception as exc:
        results = []
        primary_error = type(exc).__name__
    if results:
        return results
    try:
        fallback_results = fallback() or []
    except Exception as exc:
        fallback_results = []
        fallback_error = type(exc).__name__
        events.append(f"{label}: primary returned 0/failed ({primary_error or 'empty'}); DDG fallback failed ({fallback_error}).")
        return []
    events.append(
        f"{label}: DDG fallback activated after primary returned 0"
        + (f" / {primary_error}" if primary_error else "")
        + f"; fallback results={len(fallback_results)}."
    )
    return fallback_results


def summarize_repairs(events: list, archived_count: int = 0, ready_count: int = 0) -> str:
    """Build a concise factual telemetry line; never imply dispatch unless verified."""
    items = list(events or [])
    if archived_count:
        items.append(f"Archived stale/non-target records: {int(archived_count)}.")
    items.append(f"Compliant dispatch-ready leads after all gates: {int(ready_count)}.")
    return " | ".join(items) if items else "No automatic repairs required; pipeline checks completed."
