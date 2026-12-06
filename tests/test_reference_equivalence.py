"""The pure algorithm must take exactly the decisions of the reference
automation (executed from its own Jinja templates) on real, anonymized
history: every grid sensor change of a sunny day is a test case."""

from __future__ import annotations

from pathlib import Path

import pytest
from reference_oracle import ReferenceAutomation
from replay import (
    FIXTURES,
    MARGIN,
    Timeline,
    alg,
    all_snapshots,
    ha_states,
    read_rows,
)

DAYS = sorted(FIXTURES.glob("day_*.csv*"))
CONFIRM = 5.0


def _ours(tl: Timeline, t: float) -> dict[str, float]:
    grid = float(tl.at("grid", t))
    prep = alg.prepare(all_snapshots(tl, t), alg.EfficiencyParams())
    branch = alg.classify(grid, MARGIN, prep)
    if branch is alg.Branch.EXPORT:
        decision = alg.evaluate_export(grid, MARGIN, prep)
    elif branch is alg.Branch.IMPORT:
        later = tl.at("grid", t + CONFIRM)
        try:
            grid_later = float(later)
        except ValueError:
            return {}
        decision = alg.evaluate_import(grid, grid_later, MARGIN, prep)
    else:
        return {}
    return {f"number.{d.key}_limit": float(d.new) for d in decision.sends}


@pytest.mark.parametrize("path", DAYS, ids=[p.name for p in DAYS])
def test_same_decisions_as_reference(path: Path) -> None:
    tl = Timeline.from_rows(read_rows(path))
    ref = ReferenceAutomation()
    cases = sends = 0
    mismatches = []
    for t, state in tl.changes("grid"):
        try:
            float(state)
        except ValueError:
            continue
        states = ha_states(tl, t)
        if not any(
            states[f"binary_sensor.{k}_reachable"] == "on"
            and states[f"binary_sensor.{k}_producing"] == "on"
            for k in ("inv_a", "inv_b", "inv_c")
        ):
            continue
        expected = ref.run(states, tl.at("grid", t + CONFIRM))
        got = _ours(tl, t)
        cases += 1
        sends += len(expected)
        if expected != got:
            mismatches.append((t, expected, got))
    assert cases > 1000
    assert sends > 100
    assert not mismatches, mismatches[:5]
