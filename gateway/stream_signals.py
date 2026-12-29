"""Completion metadata shared by streaming telemetry and the benchmark client."""

from __future__ import annotations


def token_counts(usage: object) -> dict[str, int]:
    """Only retain usable counters that fit the SQLite integer fields."""
    if not isinstance(usage, dict):
        return {}
    counts = {}
    for key in ("prompt_tokens", "completion_tokens"):
        value = usage.get(key)
        if type(value) is int and 0 <= value < 2**63:
            counts[key] = value
    return counts


def first_choice(choices: object) -> dict:
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        return choices[0]
    return {}


def is_final_usage(choices: object, counts: dict[str, int]) -> bool:
    """Counts alongside a delta can still be running totals."""
    return (choices is None or choices == []) and "completion_tokens" in counts


def finish_reason(choice: dict) -> str | None:
    reason = choice.get("finish_reason")
    return reason if isinstance(reason, str) and reason.strip() else None
