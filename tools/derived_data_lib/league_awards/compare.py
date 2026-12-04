"""Read-only comparison helpers for C1; no output writer or model selection.

The same explicit input is cloned for the legacy and candidate callables.
Differences include type, object membership, array order and exact text.
An oracle must not consume output of the candidate.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

from .catalog import semantic_digest


def differences(expected: Any, actual: Any, path: str = "$") -> list[str]:
    if type(expected) is not type(actual):
        return [f"{path}: type {type(expected).__name__} != {type(actual).__name__}"]
    if isinstance(expected, dict):
        result = []
        for key in sorted(expected.keys() - actual.keys()):
            result.append(f"{path}.{key}: missing")
        for key in sorted(actual.keys() - expected.keys()):
            result.append(f"{path}.{key}: unexpected")
        for key in sorted(expected.keys() & actual.keys()):
            result.extend(differences(expected[key], actual[key], f"{path}.{key}"))
        return result
    if isinstance(expected, (list, tuple)):
        result = [] if len(expected) == len(actual) else [f"{path}: length {len(expected)} != {len(actual)}"]
        for index, (left, right) in enumerate(zip(expected, actual)):
            result.extend(differences(left, right, f"{path}[{index}]"))
        return result
    return [] if expected == actual else [f"{path}: {expected!r} != {actual!r}"]


def compare_same_input(legacy: Callable[..., Any], candidate: Callable[..., Any],
                       *args: Any, **kwargs: Any) -> dict[str, Any]:
    """Strict comparison on JSON-like explicit inputs; detect input mutation."""
    # The receipt is for this comparison only, not a production dependency hash.
    original = {"Args": args, "Kwargs": kwargs}
    receipt = semantic_digest(original)
    old_args, old_kwargs = deepcopy(args), deepcopy(kwargs)
    new_args, new_kwargs = deepcopy(args), deepcopy(kwargs)
    old_result = legacy(*old_args, **old_kwargs)
    new_result = candidate(*new_args, **new_kwargs)
    changed = differences(args, old_args, "$.LegacyArgs") + differences(kwargs, old_kwargs, "$.LegacyKwargs")
    changed += differences(args, new_args, "$.CandidateArgs") + differences(kwargs, new_kwargs, "$.CandidateKwargs")
    delta = differences(old_result, new_result) + changed
    return {"InputDigest": receipt, "Equal": not delta, "Differences": delta}
