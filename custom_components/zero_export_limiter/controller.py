"""Asynchronous control loop of Zero Export Limiter."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from . import algorithm as alg
from .const import (
    ACK_TIMEOUT,
    CONF_AC_SENSOR,
    CONF_CONFIRM,
    CONF_DC_MIN,
    CONF_DC_SENSOR,
    CONF_DOWN_THRESHOLD,
    CONF_ETA_DEFAULT,
    CONF_ETA_MAX,
    CONF_ETA_MIN,
    CONF_EXPORT_SENSORS,
    CONF_FAILSAFE,
    CONF_FALLBACK_PCT,
    CONF_FORCED,
    CONF_GRID_MODE,
    CONF_GRID_SENSORS,
    CONF_IMMEDIATE_EXPORT,
    CONF_IMMEDIATE_IMPORT,
    CONF_IMPORT_SENSORS,
    CONF_INITIAL_DELAY,
    CONF_INPUT_SENSORS,
    CONF_INPUTS,
    CONF_INVERT,
    CONF_JUMP,
    CONF_LIMIT_ENTITY,
    CONF_MARGIN,
    CONF_MAX_COMMANDS,
    CONF_MAX_POWER,
    CONF_MIN_LIMIT,
    CONF_PERIOD,
    CONF_PERIODIC_DEVIATION,
    CONF_PRODUCING,
    CONF_REACHABLE,
    CONF_SAT_ABS,
    CONF_SAT_REL,
    CONF_SETTLE,
    CONF_STALE,
    CONF_START_MODE,
    CONF_STOP_ACTION,
    CONF_UP_THRESHOLD,
    DEFAULTS,
    DOMAIN,
    FAILSAFE_FREEZE,
    FAILSAFE_MAX,
    FRESH_POLL,
    FRESH_TIMEOUT,
    GRID_MODE_SPLIT,
    INVERTER_DEFAULTS_AC,
    INVERTER_DEFAULTS_PER_INPUT,
    MODE_ACTIVE,
    MODE_OBSERVATION,
    PRODUCING_AC_THRESHOLD,
    REPAIR_AFTER,
    SIGNAL_UPDATE,
    STOP_MAX,
    SUBENTRY_INVERTER,
)
from .validation import looks_persistent, unit_factor

_LOGGER = logging.getLogger(__name__)

STATUS_REGULATING = "regulating"
STATUS_OBSERVING = "observing"
STATUS_IDLE = "idle"
STATUS_GRID_UNAVAILABLE = "grid_unavailable"
STATUS_DISABLED = "disabled"
STATUS_RATE_LIMITED = "rate_limited"
STATUSES = [
    STATUS_REGULATING,
    STATUS_OBSERVING,
    STATUS_IDLE,
    STATUS_GRID_UNAVAILABLE,
    STATUS_DISABLED,
    STATUS_RATE_LIMITED,
]


def merged_config(entry: ConfigEntry) -> dict[str, Any]:
    """Defaults, then creation data, then options."""
    return {**DEFAULTS, **entry.data, **entry.options}


def inverter_params(key: str, data: dict[str, Any]) -> alg.InverterParams:
    """Build algorithm parameters from a subentry's data."""
    per_input = bool(data.get(CONF_INPUT_SENSORS))
    down, up, sat_abs, sat_rel = (
        INVERTER_DEFAULTS_PER_INPUT if per_input else INVERTER_DEFAULTS_AC
    )

    def opt(name: str, default: float) -> float:
        value = data.get(name)
        return float(default if value is None else value)

    return alg.InverterParams(
        key=key,
        max_w=float(data[CONF_MAX_POWER]),
        min_w=float(data[CONF_MIN_LIMIT]),
        n_inputs=int(data.get(CONF_INPUTS, 1)),
        per_input=per_input,
        down_threshold=opt(CONF_DOWN_THRESHOLD, down),
        up_threshold=opt(CONF_UP_THRESHOLD, up),
        sat_abs=opt(CONF_SAT_ABS, sat_abs),
        sat_rel=opt(CONF_SAT_REL, sat_rel) / 100.0,
    )


@dataclass
class InverterRuntime:
    """Runtime state of one inverter."""

    key: str
    name: str
    params: alg.InverterParams
    limit_entity: str
    ac_sensor: str
    input_sensors: list[str]
    dc_sensor: str | None
    reachable_sensor: str | None
    producing_sensor: str | None
    rate: alg.RateLimiter
    osc: alg.OscillationDetector = field(default_factory=alg.OscillationDetector)
    blocked: bool = False
    commanded: float | None = None
    sent_at: float | None = None
    pending: bool = False
    awaiting_reading: bool = False
    last_command: datetime | None = None
    computed: float | None = None
    tracked: float | None = None
    active: bool = False
    saturated: int = 0
    efficiency: float | None = None
    ac: float = 0.0
    oscillating: bool = False
    commands: deque[float] = field(default_factory=deque)

    def commands_last_hour(self, now: float) -> int:
        while self.commands and now - self.commands[0] > 3600:
            self.commands.popleft()
        return len(self.commands)


class ZeroExportController:
    """Reads the grid and the inverters, decides and sends limits."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.cfg = merged_config(entry)
        self.signal = SIGNAL_UPDATE.format(entry.entry_id)
        self.eff = alg.EfficiencyParams(
            default=float(self.cfg[CONF_ETA_DEFAULT]),
            minimum=float(self.cfg[CONF_ETA_MIN]),
            maximum=float(self.cfg[CONF_ETA_MAX]),
            dc_min=float(self.cfg[CONF_DC_MIN]),
        )
        if self.cfg.get(CONF_GRID_MODE) == GRID_MODE_SPLIT:
            self.signed: list[str] = []
            self.imported: list[str] = list(self.cfg.get(CONF_IMPORT_SENSORS, []))
            self.exported: list[str] = list(self.cfg.get(CONF_EXPORT_SENSORS, []))
        else:
            self.signed = list(self.cfg.get(CONF_GRID_SENSORS, []))
            self.imported = []
            self.exported = []
        self.inverters: dict[str, InverterRuntime] = {}
        for subentry_id, sub in entry.subentries.items():
            if sub.subentry_type != SUBENTRY_INVERTER:
                continue
            d = sub.data
            self.inverters[subentry_id] = InverterRuntime(
                key=subentry_id,
                name=sub.title,
                params=inverter_params(subentry_id, dict(d)),
                limit_entity=d[CONF_LIMIT_ENTITY],
                ac_sensor=d[CONF_AC_SENSOR],
                input_sensors=list(d.get(CONF_INPUT_SENSORS) or []),
                dc_sensor=d.get(CONF_DC_SENSOR),
                reachable_sensor=d.get(CONF_REACHABLE),
                producing_sensor=d.get(CONF_PRODUCING),
                rate=alg.RateLimiter(int(self.cfg[CONF_MAX_COMMANDS])),
            )

        # User controls (restored by the select / switch entities)
        self.mode: str = self.cfg[CONF_START_MODE]
        self.enabled = True
        self.skip_stop_action = False

        # Measurements and outputs
        self.status = STATUS_IDLE
        self.grid: float | None = None
        self.production = 0.0
        self.throttled = False
        self.reserve = 0.0
        self.surplus = 0.0
        self.ceiling: float | None = None
        self.last_decision: alg.Decision | None = None
        self.last_action: alg.Decision | None = None
        self.last_action_time: datetime | None = None
        self.commands_today = 0
        self.energy_exported_today = 0.0  # Wh
        self.rate_limited_at: float | None = None

        self._unsubs: list[Any] = []
        self._task: asyncio.Task | None = None
        self._failsafe_task: asyncio.Task | None = None
        self._rerun = False
        self._urgent_any = asyncio.Event()
        self._urgent_export = asyncio.Event()
        self._window_min: float | None = None
        self._prev_net: float | None = None
        self._energy_prev: tuple[float, float] | None = None
        self._last_eval = 0.0
        self._last_valid: datetime = dt_util.utcnow()
        self._grid_failed = False
        self._failsafe_done: set[str] = set()

    # ------------------------------------------------------------------ setup

    @callback
    def async_start(self) -> None:
        """Register listeners."""
        grid_entities = self.signed + self.imported + self.exported
        self._unsubs.append(
            async_track_state_change_event(self.hass, grid_entities, self._on_grid)
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._tick, timedelta(seconds=float(self.cfg[CONF_PERIOD]))
            )
        )
        self._unsubs.append(
            async_track_time_change(self.hass, self._midnight, hour=0, minute=0, second=0)
        )
        self._unsubs.append(
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._on_ha_stop)
        )
        self._check_persistent()
        self._prev_net, _ = self._read_grid()
        _LOGGER.info(
            "Zero Export Limiter started: %d inverter(s), mode %s",
            len(self.inverters),
            self.mode,
        )

    async def async_stop(self) -> None:
        """Stop the loop, then apply the configured stop action."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for task in (self._task, self._failsafe_task):
            if task and not task.done():
                task.cancel()
        if not self.skip_stop_action and self.enabled and self.mode == MODE_ACTIVE:
            await self._stop_action()

    async def _on_ha_stop(self, _event: Event) -> None:
        if self.enabled and self.mode == MODE_ACTIVE:
            await self._stop_action()

    def _check_persistent(self) -> None:
        for inv in self.inverters.values():
            state = self.hass.states.get(inv.limit_entity)
            name = state.name if state else None
            issue_id = f"persistent_limit_{inv.key}"
            if looks_persistent(inv.limit_entity, name):
                inv.blocked = True
                _LOGGER.error(
                    "%s: %s looks like a persistent limit, inverter ignored",
                    inv.name,
                    inv.limit_entity,
                )
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    issue_id,
                    is_fixable=False,
                    severity=ir.IssueSeverity.ERROR,
                    translation_key="persistent_limit",
                    translation_placeholders={
                        "inverter": inv.name,
                        "entity": inv.limit_entity,
                    },
                )
            else:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    # --------------------------------------------------------------- controls

    async def async_set_mode(self, mode: str, restoring: bool = False) -> None:
        """Switch between observation and active mode."""
        previous, self.mode = self.mode, mode
        if not restoring and previous == MODE_ACTIVE and mode == MODE_OBSERVATION:
            await self._stop_action()
        _LOGGER.info("Mode set to %s", mode)
        self._update_metrics()

    async def async_set_enabled(self, enabled: bool, restoring: bool = False) -> None:
        """Turn the regulation on or off."""
        previous, self.enabled = self.enabled, enabled
        if not enabled and self._task and not self._task.done():
            self._task.cancel()
        if not restoring and previous and not enabled and self.mode == MODE_ACTIVE:
            await self._stop_action()
        _LOGGER.info("Regulation %s", "enabled" if enabled else "disabled")
        self._update_metrics()

    async def async_reset_to_max(self) -> None:
        """Set every reachable inverter to its maximum (non-persistent)."""
        for inv in self.inverters.values():
            if inv.blocked or not self._reachable(inv):
                continue
            await self._send(inv, inv.params.max_w, self._limit(inv), "reset")
        self._update_metrics()

    async def _stop_action(self) -> None:
        if self.cfg[CONF_STOP_ACTION] != STOP_MAX:
            return
        for inv in self.inverters.values():
            if inv.blocked or not self._reachable(inv):
                continue
            limit = self._limit(inv)
            if limit is not None and limit < inv.params.max_w - alg.ack_tolerance(
                inv.params.max_w
            ):
                await self._send(inv, inv.params.max_w, limit, "stop")

    # ----------------------------------------------------------------- inputs

    def _power(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        factor = unit_factor(state.attributes.get("unit_of_measurement"))
        return None if factor is None else value * factor

    def _read_grid(self) -> tuple[float | None, datetime | None]:
        """Net grid power and the oldest last report among its sensors."""
        values: dict[str, list[float]] = {"s": [], "i": [], "e": []}
        oldest: datetime | None = None
        for group, entities in (
            ("s", self.signed),
            ("i", self.imported),
            ("e", self.exported),
        ):
            for entity_id in entities:
                value = self._power(entity_id)
                state = self.hass.states.get(entity_id)
                if value is None or state is None:
                    return None, None
                values[group].append(value)
                reported = getattr(state, "last_reported", state.last_updated)
                oldest = reported if oldest is None else min(oldest, reported)
        if oldest is None:
            return None, None
        net = alg.net_grid_power(
            values["s"], values["i"], values["e"], bool(self.cfg[CONF_INVERT])
        )
        return net, oldest

    def _grid_age(self) -> tuple[float | None, float]:
        """(net grid power or None, seconds since the last valid report)."""
        value, reported = self._read_grid()
        now = dt_util.utcnow()
        if value is not None and reported is not None:
            self._last_valid = reported
            return value, max(0.0, (now - reported).total_seconds())
        return None, (now - self._last_valid).total_seconds()

    def _valid_grid(self) -> float | None:
        value, age = self._grid_age()
        if value is None or age >= float(self.cfg[CONF_STALE]):
            return None
        return value

    def _reachable(self, inv: InverterRuntime) -> bool:
        if inv.reachable_sensor:
            state = self.hass.states.get(inv.reachable_sensor)
            return state is not None and state.state == STATE_ON
        state = self.hass.states.get(inv.limit_entity)
        return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)

    def _limit(self, inv: InverterRuntime) -> float | None:
        """Current limit: the last command until confirmed, then the entity."""
        value = self._power(inv.limit_entity)
        if inv.pending and inv.commanded is not None and inv.sent_at is not None:
            if value is not None and abs(value - inv.commanded) <= alg.ack_tolerance(
                inv.params.max_w
            ):
                inv.pending = False
                return value
            if time.monotonic() - inv.sent_at < ACK_TIMEOUT:
                return inv.commanded
            inv.pending = False
            _LOGGER.warning(
                "%s: limit %s W not confirmed after %ss (entity shows %s)",
                inv.name,
                inv.commanded,
                ACK_TIMEOUT,
                value,
            )
        return value

    def _snapshot(self, inv: InverterRuntime) -> alg.InverterSnapshot:
        limit = self._limit(inv)
        ac = self._power(inv.ac_sensor) or 0.0
        if inv.producing_sensor:
            state = self.hass.states.get(inv.producing_sensor)
            producing = state is not None and state.state == STATE_ON
        else:
            producing = ac > PRODUCING_AC_THRESHOLD
        active = (
            not inv.blocked and self._reachable(inv) and producing and limit is not None
        )
        inputs = (
            tuple(self._power(e) or 0.0 for e in inv.input_sensors)
            if inv.input_sensors
            else None
        )
        dc = self._power(inv.dc_sensor) if inv.dc_sensor else None
        return alg.InverterSnapshot(active, limit, ac, dc, inputs)

    def _prepare(self) -> list[alg.Prepared]:
        prepared = alg.prepare(
            [(inv.params, self._snapshot(inv)) for inv in self.inverters.values()],
            self.eff,
        )
        for p in prepared:
            inv = self.inverters[p.params.key]
            inv.active = p.snap.active
            inv.tracked = p.snap.limit
            inv.saturated = p.saturated
            inv.efficiency = p.eta
            inv.ac = p.snap.ac
        return prepared

    # --------------------------------------------------------------- triggers

    @callback
    def _on_grid(self, _event: Event[EventStateChangedData]) -> None:
        value, _ = self._read_grid()
        now = time.monotonic()
        if self._energy_prev is not None:
            prev_value, prev_time = self._energy_prev
            dt = now - prev_time
            if dt < 600:
                self.energy_exported_today += max(0.0, -prev_value) * dt / 3600
        self._energy_prev = (value, now) if value is not None else None
        if value is None:
            self._prev_net = None
            return
        if self._window_min is not None:
            self._window_min = min(self._window_min, value)
        if value < -float(self.cfg[CONF_IMMEDIATE_EXPORT]):
            self._urgent_export.set()
            self._urgent_any.set()
        elif value > float(self.cfg[CONF_IMMEDIATE_IMPORT]):
            self._urgent_any.set()
        previous, self._prev_net = self._prev_net, value
        if previous is None or abs(value - previous) >= float(self.cfg[CONF_JUMP]):
            self._request()

    @callback
    def _tick(self, _now: datetime) -> None:
        value, age = self._grid_age()
        stale = float(self.cfg[CONF_STALE])
        if value is not None and age < stale:
            if self._grid_failed:
                _LOGGER.info("Grid measurement is back")
                self._grid_failed = False
                self._failsafe_done.clear()
                ir.async_delete_issue(self.hass, DOMAIN, f"grid_{self.entry.entry_id}")
            if self.enabled and (
                abs(value - float(self.cfg[CONF_MARGIN]))
                >= float(self.cfg[CONF_PERIODIC_DEVIATION])
                or time.monotonic() - self._last_eval >= float(self.cfg[CONF_FORCED])
            ):
                self._request()
        elif age >= stale:
            if not self._grid_failed:
                _LOGGER.warning(
                    "Grid measurement unavailable or frozen for %.0f s", age
                )
                self._grid_failed = True
            if age >= REPAIR_AFTER:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    f"grid_{self.entry.entry_id}",
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="grid_unavailable",
                )
            if self.enabled and (
                self._failsafe_task is None or self._failsafe_task.done()
            ):
                self._failsafe_task = self.entry.async_create_background_task(
                    self.hass, self._failsafe(), f"{DOMAIN}_failsafe"
                )
        self._update_metrics(value)

    @callback
    def _midnight(self, _now: datetime) -> None:
        self.commands_today = 0
        self.energy_exported_today = 0.0
        async_dispatcher_send(self.hass, self.signal)

    @callback
    def _request(self) -> None:
        if not self.enabled:
            return
        if self._task is not None and not self._task.done():
            self._rerun = True
            return
        self._task = self.entry.async_create_background_task(
            self.hass, self._run(), f"{DOMAIN}_evaluation"
        )

    async def _run(self) -> None:
        while True:
            self._rerun = False
            try:
                await self._evaluate()
            except Exception:
                _LOGGER.exception("Evaluation failed")
            if not self._rerun or not self.enabled:
                return

    async def _wait(self, event: asyncio.Event, delay: float) -> bool:
        """Sleep ``delay`` seconds; True if ``event`` interrupted the wait."""
        if delay <= 0:
            return False
        event.clear()
        try:
            await asyncio.wait_for(event.wait(), delay)
        except TimeoutError:
            return False
        return True

    def _reading_is_stale(self, inv: InverterRuntime) -> bool:
        """True while the power readings predate the last command's effect.

        Bounded by FRESH_TIMEOUT: some integrations do not report a value
        that did not change, so a fresh reading may never be seen.
        """
        if not inv.awaiting_reading or inv.last_command is None:
            return False
        sent = inv.last_command
        if (dt_util.utcnow() - sent).total_seconds() >= FRESH_TIMEOUT:
            inv.awaiting_reading = False
            return False
        limit = self._power(inv.limit_entity)
        limit_state = self.hass.states.get(inv.limit_entity)
        if (
            limit is None
            or limit_state is None
            or inv.commanded is None
            or abs(limit - inv.commanded) > alg.ack_tolerance(inv.params.max_w)
        ):
            return True
        applied = max(sent, limit_state.last_updated)
        for entity_id in (inv.ac_sensor, *inv.input_sensors):
            state = self.hass.states.get(entity_id)
            if (
                state is not None
                and getattr(state, "last_reported", state.last_updated) > applied
            ):
                inv.awaiting_reading = False
                return False
        return True

    async def _wait_fresh_readings(self) -> None:
        """Let the inverters report their new power before computing again.

        Grid readings react to a command before inverter readings do; mixing
        both overcorrects. A large export is never delayed.
        """
        waited = False
        while any(
            self._reading_is_stale(inv)
            for inv in self.inverters.values()
            if self._snapshot(inv).active
        ):
            grid = self._valid_grid()
            if grid is None or grid < -float(self.cfg[CONF_IMMEDIATE_EXPORT]):
                return
            if await self._wait(self._urgent_export, FRESH_POLL):
                return
            waited = True
        if waited:
            # The sensors of one inverter arrive one after the other.
            await self._wait(self._urgent_export, FRESH_POLL)

    # ------------------------------------------------------------- evaluation

    async def _evaluate(self) -> None:
        grid = self._valid_grid()
        if grid is None:
            return
        self._last_eval = time.monotonic()
        if not any(self._snapshot(inv).active for inv in self.inverters.values()):
            return
        if not alg.is_immediate(
            grid,
            float(self.cfg[CONF_IMMEDIATE_EXPORT]),
            float(self.cfg[CONF_IMMEDIATE_IMPORT]),
        ):
            await self._wait(self._urgent_any, float(self.cfg[CONF_INITIAL_DELAY]))
        await self._wait_fresh_readings()
        grid = self._valid_grid()
        if grid is None:
            return
        self._last_eval = time.monotonic()
        margin = float(self.cfg[CONF_MARGIN])
        prepared = self._prepare()
        branch = alg.classify(grid, margin, prepared)
        if branch is alg.Branch.EXPORT:
            decision = alg.evaluate_export(grid, margin, prepared)
        elif branch is alg.Branch.IMPORT:
            self._window_min = grid
            interrupted = await self._wait(
                self._urgent_export, float(self.cfg[CONF_CONFIRM])
            )
            window_min, self._window_min = self._window_min, None
            if interrupted:
                self._rerun = True
                return
            later = self._valid_grid()
            if later is None or window_min is None:
                return
            settle = float(self.cfg[CONF_SETTLE])
            now = time.monotonic()
            blocked = frozenset(
                inv.key
                for inv in self.inverters.values()
                if inv.sent_at is not None and now - inv.sent_at < settle
            )
            decision = alg.evaluate_import(
                grid, min(window_min, later), margin, prepared, blocked
            )
        else:
            decision = alg.Decision(alg.Branch.NONE, grid)
        await self._apply(decision)

    async def _apply(self, decision: alg.Decision) -> None:
        self.last_decision = decision
        if decision.ceiling is not None:
            self.ceiling = decision.ceiling
        now = time.monotonic()
        for d in decision.sends:
            inv = self.inverters[d.key]
            if not inv.rate.allow(now):
                d.send = False
                d.reason = "rate_limited"
                self.rate_limited_at = now
                _LOGGER.warning("%s: rate limit reached, command deferred", inv.name)
                continue
            inv.computed = d.new
            if self.mode == MODE_ACTIVE:
                await self._send(inv, float(d.new), d.old, decision.branch)
            else:
                self._record(inv, float(d.new), d.old, sent=False)
                d.reason += " (observation)"
        sends = decision.sends
        if sends:
            self.last_action = decision
            self.last_action_time = dt_util.utcnow()
        level = logging.INFO if sends else logging.DEBUG
        if _LOGGER.isEnabledFor(level):
            _LOGGER.log(level, "%s", self.describe(decision))
        self._update_metrics(decision.grid)

    def describe(self, decision: alg.Decision) -> str:
        """One-line, human readable description of a decision."""
        parts = [
            f"{'ACTIVE' if self.mode == MODE_ACTIVE else 'OBSERVATION'}"
            f" branch={decision.branch} grid={decision.grid:.0f}W"
        ]
        if decision.ceiling is not None:
            parts.append(f"c={decision.ceiling:.1f}W")
        if decision.need is not None:
            parts.append(f"need={decision.need:.0f}W")
        for d in decision.inverters.values():
            name = self.inverters[d.key].name
            if not d.active:
                parts.append(f"{name}: inactive")
                continue
            arrow = f"{d.old:.0f}->{d.new}" if d.new is not None else f"{d.old:.0f}"
            parts.append(f"{name}: {arrow} sat={d.saturated} {d.reason}")
        return " | ".join(parts)

    # ---------------------------------------------------------------- outputs

    def _record(
        self, inv: InverterRuntime, value: float, old: float | None, sent: bool
    ) -> None:
        now = time.monotonic()
        inv.rate.record(now)
        inv.commands.append(now)
        inv.last_command = dt_util.utcnow()
        inv.sent_at = now
        self.commands_today += 1
        if old is not None and inv.osc.record(now, old, value):
            if not inv.oscillating:
                _LOGGER.warning("%s: limit is oscillating", inv.name)
            inv.oscillating = True
        else:
            inv.oscillating = False
        if sent:
            inv.commanded = value
            inv.pending = True
            inv.awaiting_reading = True

    async def _send(
        self, inv: InverterRuntime, value: float, old: float | None, why: str
    ) -> bool:
        value = round(alg.clamp(value, inv.params.min_w, inv.params.max_w))
        if inv.blocked:
            return False
        try:
            await self.hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": inv.limit_entity, "value": value},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001 - any failure must not stop the loop
            _LOGGER.warning("%s: could not set limit to %s W: %s", inv.name, value, err)
            return False
        self._record(inv, float(value), old, sent=True)
        inv.computed = value
        _LOGGER.debug("%s: limit %s -> %s W (%s)", inv.name, old, value, why)
        return True

    async def _failsafe(self) -> None:
        """Grid measurement lost: apply the configured action once per inverter."""
        action = self.cfg[CONF_FAILSAFE]
        if action == FAILSAFE_FREEZE or self.mode != MODE_ACTIVE:
            return
        now = time.monotonic()
        for inv in self.inverters.values():
            if inv.key in self._failsafe_done or inv.blocked or not self._reachable(inv):
                continue
            limit = self._limit(inv)
            if limit is None or not inv.rate.allow(now):
                continue
            tol = alg.ack_tolerance(inv.params.max_w)
            if action == FAILSAFE_MAX:
                target = inv.params.max_w
                needed = limit < target - tol
            else:
                target = max(
                    inv.params.min_w,
                    inv.params.max_w * float(self.cfg[CONF_FALLBACK_PCT]) / 100,
                )
                needed = limit > target + tol
            if needed:
                _LOGGER.warning(
                    "%s: grid measurement lost, limit set to %.0f W", inv.name, target
                )
                if not await self._send(inv, target, limit, "failsafe"):
                    continue
            self._failsafe_done.add(inv.key)

    # ---------------------------------------------------------------- metrics

    @callback
    def _update_metrics(self, grid: float | None = None) -> None:
        if grid is None:
            grid = self._valid_grid()
        self.grid = grid
        self._prepare()
        active = [inv for inv in self.inverters.values() if inv.active]
        self.production = sum(inv.ac for inv in active)
        self.reserve = sum(
            max(0.0, inv.params.max_w - (inv.tracked or 0.0)) for inv in active
        )
        self.throttled = any(
            inv.saturated > 0
            and inv.tracked is not None
            and inv.tracked < inv.params.max_w - alg.ack_tolerance(inv.params.max_w)
            for inv in active
        )
        self.surplus = max(0.0, -grid) if grid is not None else 0.0
        if not self.enabled:
            self.status = STATUS_DISABLED
        elif grid is None:
            self.status = STATUS_GRID_UNAVAILABLE
        elif not active:
            self.status = STATUS_IDLE
        elif self.rate_limited_at is not None and time.monotonic() - self.rate_limited_at < 60:
            self.status = STATUS_RATE_LIMITED
        elif self.mode == MODE_OBSERVATION:
            self.status = STATUS_OBSERVING
        else:
            self.status = STATUS_REGULATING
        async_dispatcher_send(self.hass, self.signal)

    def decision_attributes(self) -> dict[str, Any]:
        """Attributes of the last decision that asked for a command."""
        decision = self.last_action
        if decision is None:
            return {}
        return {
            "time": self.last_action_time.isoformat() if self.last_action_time else None,
            "mode": self.mode,
            "branch": str(decision.branch),
            "grid": round(decision.grid, 1),
            "ceiling": None if decision.ceiling is None else round(decision.ceiling, 1),
            "need": None if decision.need is None else round(decision.need, 1),
            "inverters": {
                self.inverters[d.key].name: {
                    "active": d.active,
                    "old": d.old,
                    "new": d.new,
                    "saturated": d.saturated,
                    "send": d.send,
                    "reason": d.reason,
                }
                for d in decision.inverters.values()
            },
        }

    def diagnostics(self) -> dict[str, Any]:
        """Internal state for the diagnostics download."""
        now = time.monotonic()
        return {
            "mode": self.mode,
            "enabled": self.enabled,
            "status": self.status,
            "grid": self.grid,
            "grid_failed": self._grid_failed,
            "ceiling": self.ceiling,
            "commands_today": self.commands_today,
            "last_decision": self.describe(self.last_decision)
            if self.last_decision
            else None,
            "last_action": self.decision_attributes(),
            "inverters": {
                inv.name: {
                    "params": {
                        k: v for k, v in asdict(inv.params).items() if k != "key"
                    },
                    "blocked": inv.blocked,
                    "active": inv.active,
                    "tracked": inv.tracked,
                    "commanded": inv.commanded,
                    "pending": inv.pending,
                    "computed": inv.computed,
                    "saturated": inv.saturated,
                    "efficiency": inv.efficiency,
                    "oscillating": inv.oscillating,
                    "commands_last_hour": inv.commands_last_hour(now),
                }
                for inv in self.inverters.values()
            },
        }
