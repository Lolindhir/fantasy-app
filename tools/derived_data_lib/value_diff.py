"""Exact JSON value comparison (read-free module, shared by the delivery generators)."""

from __future__ import annotations


def diff_values(expected, actual, path: str = "") -> list[str]:
    """Exact differences between the published (expected) and the computed (actual) value, by JSON path."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        found: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            where = f"{path}.{key}" if path else key
            if key not in actual:
                found.append(f"{where}: missing in computed result")
            elif key not in expected:
                found.append(f"{where}: missing in published file")
            else:
                found.extend(diff_values(expected[key], actual[key], where))
        return found
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}: published {len(expected)} items != computed {len(actual)}"]
        found = []
        for index, (left, right) in enumerate(zip(expected, actual)):
            found.extend(diff_values(left, right, f"{path}[{index}]"))
        return found
    same = expected == actual and type(expected) is type(actual)
    return [] if same or (isinstance(expected, (int, float)) and isinstance(actual, (int, float)) and not isinstance(expected, bool) and not isinstance(actual, bool) and expected == actual) else [f"{path}: published {expected!r} != computed {actual!r}"]
