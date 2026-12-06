"""Checks on user-selected entities (no Home Assistant dependency)."""

from __future__ import annotations

import re

_NON_PERSISTENT = re.compile(r"non[\s_\-]?persistent|nonpersistent|temporary|volatile")
_PERSISTENT = re.compile(r"persistent")

POWER_UNITS = {"W": 1.0, "kW": 1000.0, "MW": 1_000_000.0, "VA": 1.0, "kVA": 1000.0}


def looks_persistent(*names: str | None) -> bool:
    """True when an entity id or name designates a persistent limit."""
    for name in names:
        if not name:
            continue
        text = name.lower()
        if _PERSISTENT.search(text) and not _NON_PERSISTENT.search(text):
            return True
    return False


def mentions_non_persistent(*names: str | None) -> bool:
    """True when an entity id or name explicitly says non-persistent."""
    return any(name and _NON_PERSISTENT.search(name.lower()) for name in names)


def unit_factor(unit: str | None) -> float | None:
    """Multiplier to watts, None when the unit is not a power unit."""
    if unit is None:
        return 1.0
    return POWER_UNITS.get(unit)
