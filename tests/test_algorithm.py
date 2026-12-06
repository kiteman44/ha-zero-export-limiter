"""Unit tests of the pure control logic."""

from __future__ import annotations

import pytest
from replay import alg

EFF = alg.EfficiencyParams()


def inv(key="a", max_w=1600, min_w=50, n=4, per_input=True, down=8, up=20,
        sat_abs=8, sat_rel=0.10):
    return alg.InverterParams(key, max_w, min_w, n, per_input, down, up, sat_abs, sat_rel)


# --- water filling -------------------------------------------------------

def test_water_fill_exact():
    panels = [100, 200, 300, 400]
    for target in (0.0, 50, 400, 650, 900, 999):
        c = alg.water_fill(panels, target)
        assert sum(min(p, c) for p in panels) == pytest.approx(target)


def test_water_fill_target_above_total_returns_largest():
    assert alg.water_fill([100, 200], 500) == 200


def test_water_fill_negative_target():
    assert alg.water_fill([100, 200], -40) == pytest.approx(-20)


def test_water_fill_empty():
    assert alg.water_fill([], 100) == 0.0


# --- efficiency ----------------------------------------------------------

@pytest.mark.parametrize(
    ("ac", "dc", "expected"),
    [(0, 0, 0.95), (40, 50, 0.95), (90, 100, 0.90), (50, 100, 0.85), (120, 100, 1.0),
     (100, None, 0.95)],
)
def test_efficiency(ac, dc, expected):
    assert alg.efficiency(ac, dc, EFF) == pytest.approx(expected)


# --- saturation ----------------------------------------------------------

def test_saturation_threshold_absolute_and_relative():
    p = inv()
    # limit 400 -> cap 100, threshold 100 - max(8, 10) = 90
    assert alg.saturated_count(p, [89.9, 90, 95, 120], 400) == 3
    # limit 40 -> cap 10, threshold 10 - 8 = 2
    assert alg.saturated_count(p, [1.9, 2.0, 0, 0], 40) == 1


def test_ac_mode_virtual_panels():
    p = inv(n=2, per_input=False)
    snap = alg.InverterSnapshot(True, 400, ac=300)
    assert alg.panel_powers(p, snap, 0.95) == [150, 150]


# --- export branch -------------------------------------------------------

def _prep(*pairs):
    return alg.prepare(list(pairs), EFF)


def test_export_lowers_to_reach_margin():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, down=1)
    snap = alg.InverterSnapshot(True, 1000, ac=600)
    d = alg.evaluate_export(-100, 15, _prep((a, snap)))
    # production must drop by 115 W: 600 - 115 = 485
    assert d.inverters["a"].new == 485
    assert d.inverters["a"].send


def test_export_never_raises():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, down=1)
    snap = alg.InverterSnapshot(True, 300, ac=300)
    d = alg.evaluate_export(-1, 15, _prep((a, snap)))
    assert d.inverters["a"].new <= 300


def test_export_respects_min():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=50, down=1)
    snap = alg.InverterSnapshot(True, 200, ac=100)
    d = alg.evaluate_export(-500, 15, _prep((a, snap)))
    assert d.inverters["a"].new == 50


def test_export_below_threshold_not_sent():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, down=8)
    snap = alg.InverterSnapshot(True, 500, ac=500)
    d = alg.evaluate_export(-0.5, 15, _prep((a, snap)))
    # new = 500 - 15.5 -> 484 ; 16 W >= 8 W -> sent
    assert d.inverters["a"].send
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, down=20)
    d = alg.evaluate_export(-0.5, 15, _prep((a, snap)))
    assert d.inverters["a"].new == 484
    assert not d.inverters["a"].send
    assert d.inverters["a"].reason == "below_down_threshold"


def test_export_equal_ceiling_between_inverters():
    a = inv("a", n=2, per_input=True, max_w=1000, min_w=10, down=1)
    b = inv("b", n=1, per_input=False, max_w=500, min_w=10, down=1)
    sa = alg.InverterSnapshot(True, 1000, ac=380, dc=400, inputs=(200, 200))
    sb = alg.InverterSnapshot(True, 500, ac=300)
    d = alg.evaluate_export(-200, 15, _prep((a, sa), (b, sb)))
    c = d.ceiling
    # panels (AC eq.) 190, 190, 300 ; target 680 - 215 = 465 -> c = 465 - 380 = 85? no:
    # sorted 190,190,300: c0 = 465/3 = 155 <= 190 -> c = 155
    assert c == pytest.approx(155)
    assert d.inverters["a"].new == 310
    assert d.inverters["b"].new == 155


def test_inactive_inverter_ignored():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, down=1)
    snap = alg.InverterSnapshot(False, 1000, ac=600)
    d = alg.evaluate_export(-100, 15, _prep((a, snap)))
    assert not d.sends
    assert d.inverters["a"].reason == "inactive"


# --- import branch -------------------------------------------------------

def test_import_raises_saturated_only():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, up=1)
    b = inv("b", n=1, per_input=False, max_w=1000, min_w=10, up=1)
    sa = alg.InverterSnapshot(True, 200, ac=199)   # saturated
    sb = alg.InverterSnapshot(True, 800, ac=300)   # not saturated
    prep = _prep((a, sa), (b, sb))
    assert alg.classify(115, 15, prep) is alg.Branch.IMPORT
    d = alg.evaluate_import(115, 215, 15, prep)
    assert d.inverters["a"].new == 300
    assert d.inverters["a"].send
    assert not d.inverters["b"].send


def test_import_takes_smallest_purchase():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, up=1)
    prep = _prep((a, alg.InverterSnapshot(True, 200, ac=199)))
    d = alg.evaluate_import(500, 40, 15, prep)
    assert d.need == 25
    assert d.inverters["a"].new == 225


def test_import_short_load_ignored():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10, up=1)
    prep = _prep((a, alg.InverterSnapshot(True, 200, ac=199)))
    d = alg.evaluate_import(500, 10, 15, prep)
    assert not d.sends


def test_import_respects_max_and_settling():
    a = inv("a", n=1, per_input=False, max_w=250, min_w=10, up=1)
    prep = _prep((a, alg.InverterSnapshot(True, 200, ac=199)))
    d = alg.evaluate_import(1000, 1000, 15, prep)
    assert d.inverters["a"].new == 250
    d = alg.evaluate_import(1000, 1000, 15, prep, blocked=frozenset({"a"}))
    assert not d.sends
    assert d.inverters["a"].reason == "settling"


def test_classify_none_when_no_saturation():
    a = inv("a", n=1, per_input=False, max_w=1000, min_w=10)
    prep = _prep((a, alg.InverterSnapshot(True, 800, ac=300)))
    assert alg.classify(300, 15, prep) is alg.Branch.NONE
    assert alg.classify(10, 15, prep) is alg.Branch.NONE


# --- helpers -------------------------------------------------------------

def test_net_grid_power():
    assert alg.net_grid_power([100, -50, 20], [], [], False) == 70
    assert alg.net_grid_power([], [300], [0], False) == 300
    assert alg.net_grid_power([], [0], [250], False) == -250
    assert alg.net_grid_power([100], [], [], True) == -100


def test_immediate():
    assert alg.is_immediate(-151, 150, 1000)
    assert alg.is_immediate(1001, 150, 1000)
    assert not alg.is_immediate(-150, 150, 1000)


def test_rate_limiter():
    rl = alg.RateLimiter(2)
    assert rl.allow(0)
    rl.record(0)
    rl.record(10)
    assert not rl.allow(30)
    assert rl.allow(60)


def test_oscillation_detector():
    od = alg.OscillationDetector(window=120, max_reversals=2)
    seq = [(0, 100, 90), (5, 90, 110), (10, 110, 90), (15, 90, 110)]
    results = [od.record(t, o, n) for t, o, n in seq]
    assert results == [False, False, False, True]


def test_ack_tolerance():
    assert alg.ack_tolerance(500) == 2.0
    assert alg.ack_tolerance(1600) == pytest.approx(3.2)
