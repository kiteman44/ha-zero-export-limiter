"""Config flow, subentries and control loop inside Home Assistant."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.zero_export_limiter import controller as controller_module
from custom_components.zero_export_limiter.const import DEFAULTS, DOMAIN

GRID = "sensor.grid_power"
LIMIT = "number.inv_limit_nonpersistent_absolute"
AC = "sensor.inv_power"
W = {"unit_of_measurement": "W"}

SETTINGS_INPUT = {
    "regulation": {
        k: DEFAULTS[k]
        for k in (
            "margin", "jump", "period", "periodic_deviation", "forced_interval",
            "initial_delay", "immediate_export", "immediate_import", "confirm_delay",
            "settle_time",
        )
    },
    "safety": {
        k: DEFAULTS[k]
        for k in (
            "max_commands", "stale_timeout", "failsafe_action", "fallback_percent",
            "stop_action", "start_mode",
        )
    },
    "advanced": {k: DEFAULTS[k] for k in ("eta_default", "eta_min", "eta_max", "dc_min")},
}

INVERTER = {
    "name": "Inv",
    "limit_entity": LIMIT,
    "max_power": 1000,
    "min_limit": 30,
    "inputs": 1,
    "ac_sensor": AC,
}


def _states(hass: HomeAssistant, grid: Any, limit: Any = 1000, ac: Any = 600) -> None:
    hass.states.async_set(GRID, grid, W)
    hass.states.async_set(
        LIMIT, limit, {**W, "friendly_name": "Inv Limit NonPersistent Absolute"}
    )
    hass.states.async_set(AC, ac, W)


async def _setup(hass: HomeAssistant, **options: Any) -> MockConfigEntry:
    data = {
        **DEFAULTS,
        "grid_mode": "net",
        "grid_sensors": [GRID],
        "initial_delay": 0,
        "confirm_delay": 0,
        "start_mode": "active",
        **options,
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Zero Export Limiter",
        data=data,
        subentries_data=[
            ConfigSubentryData(
                data=INVERTER, subentry_type="inverter", title="Inv", unique_id=None
            )
        ],
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


# ------------------------------------------------------------------- flows


async def test_config_flow(hass: HomeAssistant) -> None:
    _states(hass, 100)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"grid_mode": "net", "invert": False}
    )
    assert result["step_id"] == "grid"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"grid_sensors": [GRID]}
    )
    assert result["step_id"] == "settings"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], SETTINGS_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["grid_sensors"] == [GRID]
    assert result["data"]["margin"] == 15
    assert result["data"]["max_commands"] == 6


async def test_subentry_refuses_persistent_limit(hass: HomeAssistant) -> None:
    _states(hass, 100)
    hass.states.async_set("number.inv_limit_persistent_absolute", 1000, W)
    entry = await _setup(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "inverter"), context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    bad = {**INVERTER, "name": "Other",
           "limit_entity": "number.inv_limit_persistent_absolute",
           "thresholds": {}}
    result = await hass.config_entries.subentries.async_configure(result["flow_id"], bad)
    assert result["errors"] == {"limit_entity": "persistent_limit"}
    # the limit already used by the first inverter is refused too
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {**INVERTER, "name": "Other", "thresholds": {}}
    )
    assert result["errors"] == {"limit_entity": "limit_already_used"}


async def test_subentry_add_inverter(hass: HomeAssistant) -> None:
    _states(hass, 100)
    hass.states.async_set("number.b_limit_nonpersistent_absolute", 500, W)
    hass.states.async_set("sensor.b_power", 100, W)
    entry = await _setup(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "inverter"), context={"source": "user"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {
            "name": "B",
            "limit_entity": "number.b_limit_nonpersistent_absolute",
            "max_power": 500,
            "inputs": 1,
            "ac_sensor": "sensor.b_power",
            "thresholds": {},
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["min_limit"] == 15  # 3 % of 500
    await hass.async_block_till_done()
    assert len(entry.runtime_data.inverters) == 2


async def test_subentry_reconfigure(hass: HomeAssistant) -> None:
    _states(hass, 100)
    entry = await _setup(hass)
    subentry_id = next(iter(entry.subentries))
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "inverter"),
        context={"source": "reconfigure", "subentry_id": subentry_id},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    # its own limit entity is not "already used"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {**INVERTER, "min_limit": 40, "thresholds": {"down_threshold": 12}},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    data = entry.subentries[subentry_id].data
    assert data["min_limit"] == 40
    assert data["down_threshold"] == 12


async def test_options_flow(hass: HomeAssistant) -> None:
    _states(hass, 100)
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"grid_mode": "net", "invert": False}
    )
    assert result["step_id"] == "grid"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"grid_sensors": [GRID]}
    )
    assert result["step_id"] == "settings"
    settings = {**SETTINGS_INPUT, "regulation": {**SETTINGS_INPUT["regulation"], "margin": 25}}
    result = await hass.config_entries.options.async_configure(result["flow_id"], settings)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["margin"] == 25


# ------------------------------------------------------------------ control


async def test_export_lowers_limit(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 300)
    await _setup(hass)
    hass.states.async_set(GRID, -200, W)  # export 200 W: immediate reaction
    await hass.async_block_till_done()
    assert len(calls) == 1
    # 600 W produced, -200 W grid, margin 15 -> 385 W
    assert calls[0].data == {"entity_id": LIMIT, "value": 385}
    state = hass.states.get("sensor.inv_computed_limit")
    assert state is not None and float(state.state) == 385


async def test_import_raises_saturated_inverter(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 0, limit=400, ac=399)
    await _setup(hass)
    hass.states.async_set(GRID, 300, W)
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["value"] == 685  # 400 + (300 - 15)


async def test_observation_mode_sends_nothing(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 300)
    await _setup(hass, start_mode="observation")
    hass.states.async_set(GRID, -200, W)
    await hass.async_block_till_done()
    assert calls == []
    state = hass.states.get("sensor.inv_computed_limit")
    assert float(state.state) == 385
    assert hass.states.get("sensor.zero_export_limiter_status").state == "observing"


async def test_rate_limit(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 300, limit=1000, ac=900)
    await _setup(hass, max_commands=2)
    limit = 1000
    for i in range(5):
        hass.states.async_set(GRID, -300 - i * 50, W)
        await hass.async_block_till_done()
        if calls:
            limit = calls[-1].data["value"]
            hass.states.async_set(LIMIT, limit, W)
            hass.states.async_set(AC, limit, W)
            await hass.async_block_till_done()
    assert len(calls) == 2


async def test_grid_lost_applies_fallback(hass: HomeAssistant, freezer) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 100, limit=1000, ac=200)
    await _setup(hass)
    hass.states.async_set(GRID, "unavailable")
    await hass.async_block_till_done()
    assert calls == []
    freezer.tick(timedelta(seconds=200))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["value"] == 30  # fallback 0 % -> minimum limit
    assert hass.states.get("sensor.zero_export_limiter_status").state == "grid_unavailable"


async def test_unload_sets_max(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 100, limit=400, ac=200)
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert [c.data["value"] for c in calls] == [1000]


# --------------------------------------------------------- fresh readings


def _apply_limit(hass: HomeAssistant, value: Any) -> None:
    hass.states.async_set(
        LIMIT, value, {**W, "friendly_name": "Inv Limit NonPersistent Absolute"}
    )


async def _lowered_once(hass: HomeAssistant) -> tuple[MockConfigEntry, list]:
    """One export decision sent: 600 W produced, 100 W exported, limit 485 W."""
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 100, 600, 600)
    entry = await _setup(hass)
    hass.states.async_set(GRID, -100, W)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data["value"] for c in calls] == [485]
    return entry, calls


async def _settle(seconds: float) -> None:
    await asyncio.sleep(seconds)


async def test_waits_for_fresh_reading(hass: HomeAssistant) -> None:
    """The old AC power must not be combined with the new grid power."""
    _, calls = await _lowered_once(hass)
    _apply_limit(hass, 485)
    hass.states.async_set(GRID, -30, W)  # the AC sensor still shows 600 W
    await _settle(0.8)
    assert len(calls) == 1
    hass.states.async_set(AC, 485, W)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data["value"] for c in calls] == [485, 440]


async def test_large_export_does_not_wait(hass: HomeAssistant) -> None:
    _, calls = await _lowered_once(hass)
    hass.states.async_set(GRID, -30, W)
    await _settle(0.1)
    assert len(calls) == 1
    hass.states.async_set(GRID, -300, W)  # beyond immediate_export
    await _settle(0.2)
    assert len(calls) == 2


async def test_fresh_reading_wait_is_bounded(hass: HomeAssistant, monkeypatch) -> None:
    """An inverter that never reports again must not stall the regulation."""
    monkeypatch.setattr(controller_module, "FRESH_TIMEOUT", 1.0)
    _, calls = await _lowered_once(hass)
    hass.states.async_set(GRID, -140, W)  # below immediate_export
    await _settle(0.3)
    assert len(calls) == 1
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data["value"] for c in calls] == [485, 445]


async def test_observation_mode_never_waits(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "number", "set_value")
    _states(hass, 100, 600, 600)
    entry = await _setup(hass, start_mode="observation")
    hass.states.async_set(GRID, -100, W)
    await hass.async_block_till_done(wait_background_tasks=True)
    inv = next(iter(entry.runtime_data.inverters.values()))
    assert inv.computed == 485
    assert not inv.awaiting_reading
    assert not calls
