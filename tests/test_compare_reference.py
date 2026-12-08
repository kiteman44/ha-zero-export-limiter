"""Tests for tools/compare_reference.py (no network)."""

from __future__ import annotations

from tools.compare_reference import Report, decisions, match, reference_changes

T0 = "2026-01-01T10:00:"


def _state(sec: int, value: str) -> dict:
    return {"state": value, "last_changed": f"{T0}{sec:02d}+00:00"}


def _decision(sec: int, inverters: dict, branch: str = "export") -> dict:
    stamp = f"{T0}{sec:02d}+00:00"
    return {
        "state": stamp,
        "last_changed": stamp,
        "attributes": {"time": stamp, "branch": branch, "inverters": inverters},
    }


def test_reference_changes_skip_noise_and_initial_state() -> None:
    hist = [_state(0, "1600"), _state(5, "1598.4"), _state(10, "800"),
            _state(12, "unavailable"), _state(20, "801.6"), _state(30, "1200")]
    events = reference_changes(hist, noise=3)
    assert [e.value for e in events] == [800, 1200]


def test_decisions_only_sends_and_counts_rate_limit() -> None:
    hist = [
        _decision(1, {"A": {"send": True, "new": 800}, "B": {"send": False, "new": None}}),
        _decision(1, {"A": {"send": True, "new": 800}}),  # duplicate record
        _decision(3, {"A": {"send": False, "new": 700, "reason": "rate_limited"}}),
        _decision(9, {"B": {"send": True, "new": 300}}, branch="import"),
    ]
    a, limited = decisions(hist, "A")
    assert [e.value for e in a] == [800] and limited == 1
    b, _ = decisions(hist, "B")
    assert [(e.value, e.branch) for e in b] == [(300, "import")]


def test_match_pairs_same_different_and_unpaired() -> None:
    rep = Report("A")
    rep.reference = reference_changes(
        [_state(0, "1600"), _state(12, "800"), _state(40, "500"), _state(59, "900")], 3
    )
    rep.decisions, _ = decisions(
        [
            _decision(10, {"A": {"send": True, "new": 805}}),
            _decision(38, {"A": {"send": True, "new": 600}}),
            _decision(5, {"A": {"send": True, "new": 1000}}),
        ],
        "A",
    )
    rep.decisions.sort(key=lambda e: e.t)
    match(rep, window=10, tolerance=10)
    assert [(d.value, r.value) for d, r in rep.same] == [(805, 800)]
    assert [(d.value, r.value) for d, r in rep.different] == [(600, 500)]
    assert [e.value for e in rep.integration_only] == [1000]
    assert [e.value for e in rep.reference_only] == [900]


def test_match_does_not_cross_quick_successive_commands() -> None:
    # integration: 800 at :10 then 380 at :15; reference applies them at :14 and :19
    rep = Report("A")
    rep.reference = reference_changes(
        [_state(0, "1000"), _state(14, "798.4"), _state(19, "380")], 3
    )
    rep.decisions, _ = decisions(
        [
            _decision(10, {"A": {"send": True, "new": 800}}),
            _decision(15, {"A": {"send": True, "new": 380}}),
        ],
        "A",
    )
    match(rep, window=20, tolerance=10)
    assert [(d.value, r.value) for d, r in rep.same] == [(800, 798.4), (380, 380)]
    assert rep.different == []
