"""Pure control logic for Zero Export Limiter.

This module has no Home Assistant dependency so it can be unit tested in
isolation. All powers are in watts.

Model: a multi-input inverter splits its power limit equally between its
MPPT inputs, so with a common per-panel ceiling ``c`` the inverter limit is
``n_inputs * c``. No priority between inverters: every panel gets the same
ceiling.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import StrEnum


class Branch(StrEnum):
    """Which branch of the controller produced a decision."""

    NONE = "none"
    EXPORT = "export"
    IMPORT = "import"


@dataclass(frozen=True, slots=True)
class EfficiencyParams:
    """Parameters for the AC/DC efficiency estimate."""

    default: float = 0.95
    minimum: float = 0.85
    maximum: float = 1.0
    dc_min: float = 50.0


@dataclass(frozen=True, slots=True)
class InverterParams:
    """Static configuration of one inverter."""

    key: str
    max_w: float
    min_w: float
    n_inputs: int
    per_input: bool
    down_threshold: float
    up_threshold: float
    sat_abs: float
    sat_rel: float


@dataclass(frozen=True, slots=True)
class InverterSnapshot:
    """Measurements of one inverter at a given instant."""

    active: bool
    limit: float | None
    ac: float = 0.0
    dc: float | None = None
    inputs: tuple[float, ...] | None = None


@dataclass(slots=True)
class InverterDecision:
    """Result of the computation for one inverter."""

    key: str
    active: bool
    old: float | None
    new: float | None = None
    saturated: int = 0
    efficiency: float | None = None
    send: bool = False
    reason: str = ""


@dataclass(slots=True)
class Decision:
    """Result of one evaluation."""

    branch: Branch
    grid: float
    ceiling: float | None = None
    need: float | None = None
    inverters: dict[str, InverterDecision] = field(default_factory=dict)

    @property
    def sends(self) -> list[InverterDecision]:
        """Inverter decisions that ask for a command."""
        return [d for d in self.inverters.values() if d.send]


def clamp(value: float, low: float, high: float) -> float:
    """Clamp exactly like the reference automation: max(min(v, high), low)."""
    return max(min(value, high), low)


def efficiency(ac: float, dc: float | None, params: EfficiencyParams) -> float:
    """Estimated AC/DC efficiency, bounded."""
    if dc is None or dc <= params.dc_min:
        return params.default
    return clamp(ac / dc, params.minimum, params.maximum)


def panel_powers(
    params: InverterParams, snap: InverterSnapshot, eta: float
) -> list[float]:
    """Per-panel power in AC equivalent.

    With per-input sensors, each DC input is scaled by the efficiency.
    Without them (AC mode) the AC power is split into ``n_inputs`` equal
    virtual panels.
    """
    if params.per_input and snap.inputs is not None:
        return [p * eta for p in snap.inputs]
    return [snap.ac / params.n_inputs] * params.n_inputs


def saturated_count(params: InverterParams, panels: list[float], limit: float) -> int:
    """Number of panels producing at (or close to) their ceiling."""
    cap = limit / params.n_inputs
    threshold = cap - max(params.sat_abs, cap * params.sat_rel)
    return sum(1 for p in panels if p >= threshold)


def water_fill(panels: list[float], target: float) -> float:
    """Common ceiling c such that sum(min(p, c)) == target.

    Same iteration as the reference automation: panels sorted ascending,
    candidate c = (target - sum of smaller panels) / remaining count, first
    candidate not above the current panel wins. Falls back to the largest
    panel (or 0 without panels).
    """
    s = sorted(panels)
    n = len(s)
    acc = 0.0
    for i, p in enumerate(s):
        c = (target - acc) / (n - i)
        if c <= p:
            return c
        acc += p
    return s[-1] if n else 0.0


def is_immediate(grid: float, export_threshold: float, import_threshold: float) -> bool:
    """True when the controller must skip the initial delay."""
    return grid < -export_threshold or grid > import_threshold


@dataclass(slots=True)
class Prepared:
    """Per-inverter values computed once from a snapshot."""

    params: InverterParams
    snap: InverterSnapshot
    eta: float
    panels: list[float]
    saturated: int


def prepare(
    inverters: list[tuple[InverterParams, InverterSnapshot]],
    eff: EfficiencyParams,
) -> list[Prepared]:
    """Compute efficiency, panel powers and saturation for each inverter."""
    out: list[Prepared] = []
    for params, snap in inverters:
        eta = efficiency(snap.ac, snap.dc, eff)
        panels = panel_powers(params, snap, eta)
        sat = (
            saturated_count(params, panels, snap.limit)
            if snap.active and snap.limit is not None
            else 0
        )
        out.append(Prepared(params, snap, eta, panels, sat))
    return out


def classify(grid: float, margin: float, prepared: list[Prepared]) -> Branch:
    """Pick the branch: export when grid < 0, import when buying with headroom."""
    if grid < 0:
        return Branch.EXPORT
    if grid - margin > 0 and sum(p.saturated for p in prepared) > 0:
        return Branch.IMPORT
    return Branch.NONE


def _base(p: Prepared) -> InverterDecision:
    return InverterDecision(
        key=p.params.key,
        active=p.snap.active,
        old=p.snap.limit,
        saturated=p.saturated,
        efficiency=p.eta,
        reason="inactive" if not p.snap.active else "",
    )


def evaluate_export(grid: float, margin: float, prepared: list[Prepared]) -> Decision:
    """Exporting: exact water-filling over every active panel, lower only."""
    active = [p for p in prepared if p.snap.active and p.snap.limit is not None]
    panels = [x for p in active for x in p.panels]
    target = sum(panels) + grid - margin
    c = water_fill(panels, target)
    decision = Decision(Branch.EXPORT, grid, ceiling=c)
    for p in prepared:
        d = _base(p)
        decision.inverters[p.params.key] = d
        if not (p.snap.active and p.snap.limit is not None):
            continue
        old = p.snap.limit
        v = clamp(p.params.n_inputs * c, p.params.min_w, p.params.max_w)
        new = round(min(v, old))
        d.new = new
        if old - new >= p.params.down_threshold:
            d.send = True
            d.reason = "lower"
        else:
            d.reason = "below_down_threshold"
    return decision


def evaluate_import(
    grid_t0: float,
    grid_min: float,
    margin: float,
    prepared: list[Prepared],
    blocked: frozenset[str] = frozenset(),
) -> Decision:
    """Buying: raise saturated inverters by need / n_saturated per panel.

    ``grid_t0`` is the grid power when the branch was chosen, ``grid_min``
    the smallest value seen during the confirmation window (short loads
    are ignored). ``blocked`` holds inverters still settling after a
    command: they are not raised.
    """
    need = min(grid_t0, grid_min) - margin
    decision = Decision(Branch.IMPORT, grid_t0, need=need)
    n_sat = sum(p.saturated for p in prepared if p.snap.active)
    for p in prepared:
        d = _base(p)
        decision.inverters[p.params.key] = d
        if not (p.snap.active and p.snap.limit is not None):
            continue
        old = p.snap.limit
        if need <= 0 or n_sat == 0:
            d.reason = "not_confirmed"
            continue
        dc = need / n_sat
        new = round(clamp(old + p.params.n_inputs * dc, p.params.min_w, p.params.max_w))
        d.new = new
        if p.saturated == 0:
            d.reason = "not_saturated"
        elif p.params.key in blocked:
            d.reason = "settling"
        elif new - old >= p.params.up_threshold:
            d.send = True
            d.reason = "raise"
        else:
            d.reason = "below_up_threshold"
    return decision


def net_grid_power(
    signed: list[float],
    imported: list[float],
    exported: list[float],
    invert: bool,
) -> float:
    """Net grid power (+ import, - export) from the configured sensors."""
    value = sum(signed) + sum(imported) - sum(exported)
    return -value if invert else value


def ack_tolerance(max_w: float) -> float:
    """Inverters report limits rounded to 0.1 % of their rating."""
    return max(2.0, 0.002 * max_w)


class RateLimiter:
    """Sliding one-minute window of commands."""

    def __init__(self, max_per_minute: int) -> None:
        self.max_per_minute = max_per_minute
        self._times: deque[float] = deque()

    def _purge(self, now: float) -> None:
        while self._times and now - self._times[0] >= 60.0:
            self._times.popleft()

    def allow(self, now: float) -> bool:
        """True when one more command fits in the window."""
        self._purge(now)
        return len(self._times) < self.max_per_minute

    def record(self, now: float) -> None:
        """Register a command sent at ``now``."""
        self._purge(now)
        self._times.append(now)


class OscillationDetector:
    """Counts up/down reversals of commands within a time window."""

    def __init__(self, window: float = 120.0, max_reversals: int = 6) -> None:
        self.window = window
        self.max_reversals = max_reversals
        self._last_dir = 0
        self._reversals: deque[float] = deque()

    def record(self, now: float, old: float, new: float) -> bool:
        """Register a command; True when oscillation is detected."""
        direction = 1 if new > old else -1 if new < old else 0
        if direction and self._last_dir and direction != self._last_dir:
            self._reversals.append(now)
        if direction:
            self._last_dir = direction
        while self._reversals and now - self._reversals[0] > self.window:
            self._reversals.popleft()
        return len(self._reversals) > self.max_reversals
