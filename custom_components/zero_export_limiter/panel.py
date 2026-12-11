"""Sidebar panel: live view and settings."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import NumberSelector, Selector
from homeassistant.loader import async_get_integration

from .config_flow import (
    INVERTER_SELECTORS,
    SETTING_SELECTORS,
    clean_settings,
    validate_settings,
)
from .const import (
    CONF_AC_SENSOR,
    CONF_DOWN_THRESHOLD,
    CONF_EXPORT_SENSORS,
    CONF_GRID_MODE,
    CONF_GRID_SENSORS,
    CONF_IMPORT_SENSORS,
    CONF_INPUT_SENSORS,
    CONF_INPUTS,
    CONF_INVERT,
    CONF_LIMIT_ENTITY,
    CONF_MAX_POWER,
    CONF_MIN_LIMIT,
    CONF_SAT_ABS,
    CONF_SAT_REL,
    CONF_UP_THRESHOLD,
    DEFAULT_MIN_LIMIT_RATIO,
    DEFAULTS,
    DOMAIN,
    GRID_MODE_SPLIT,
    INVERTER_DEFAULTS_AC,
    INVERTER_DEFAULTS_PER_INPUT,
    SUBENTRY_INVERTER,
)
from .controller import merged_config

PANEL_URL = "zero-export-limiter"
STATIC_URL = f"/{DOMAIN}_panel"
DATA_READY = f"{DOMAIN}_panel_ready"
THRESHOLDS = (CONF_DOWN_THRESHOLD, CONF_UP_THRESHOLD, CONF_SAT_ABS, CONF_SAT_REL)


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Serve the files, register the commands and show the sidebar entry."""
    if not hass.data.get(DATA_READY):
        hass.data[DATA_READY] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
        )
        websocket_api.async_register_command(hass, ws_info)
        websocket_api.async_register_command(hass, ws_save)
    if PANEL_URL in hass.data.get(frontend.DATA_PANELS, {}):
        return
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="zero-export-limiter-panel",
        module_url=f"{STATIC_URL}/panel.js?v={version}",
        sidebar_title="Zero Export Limiter",
        sidebar_icon="mdi:solar-power",
        require_admin=True,
    )


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the sidebar entry."""
    if PANEL_URL in hass.data.get(frontend.DATA_PANELS, {}):
        frontend.async_remove_panel(hass, PANEL_URL)


def _describe(selector: Selector) -> dict[str, Any]:
    config = selector.config
    if isinstance(selector, NumberSelector):
        return {
            "min": config["min"],
            "max": config["max"],
            "step": config.get("step", 1),
            "unit": config.get("unit_of_measurement", ""),
        }
    return {"options": list(config["options"])}


def _loaded_entry(hass: HomeAssistant) -> ConfigEntry | None:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0] if entries else None


def _inverter_defaults(data: dict[str, Any]) -> dict[str, Any]:
    thresholds = (
        INVERTER_DEFAULTS_PER_INPUT if data.get(CONF_INPUT_SENSORS) else INVERTER_DEFAULTS_AC
    )
    return {
        CONF_MIN_LIMIT: round(data[CONF_MAX_POWER] * DEFAULT_MIN_LIMIT_RATIO),
        **dict(zip(THRESHOLDS, thresholds, strict=True)),
    }


def _info(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    cfg = merged_config(entry)
    registry = er.async_get(hass)

    def entity(domain: str, unique_id: str) -> str | None:
        return registry.async_get_entity_id(domain, DOMAIN, unique_id)

    split = cfg.get(CONF_GRID_MODE) == GRID_MODE_SPLIT
    inverters = []
    for sub_id, sub in entry.subentries.items():
        if sub.subentry_type != SUBENTRY_INVERTER:
            continue
        data = dict(sub.data)
        defaults = _inverter_defaults(data)
        values = {
            key: data[key] if data.get(key) is not None else defaults.get(key)
            for key in INVERTER_SELECTORS
        }
        inverters.append(
            {
                "id": sub_id,
                "name": sub.title,
                "ac_sensor": data[CONF_AC_SENSOR],
                "limit_entity": data[CONF_LIMIT_ENTITY],
                "last_command": entity("sensor", f"{sub_id}_last_command"),
                "values": values,
                "defaults": defaults,
            }
        )
    prefix = entry.entry_id
    return {
        "settings": {
            key: {**_describe(sel), "value": cfg[key], "default": DEFAULTS[key]}
            for key, sel in SETTING_SELECTORS.items()
        },
        "inverter_fields": {key: _describe(sel) for key, sel in INVERTER_SELECTORS.items()},
        "inverters": inverters,
        "grid": {
            "signed": [] if split else list(cfg.get(CONF_GRID_SENSORS, [])),
            "import": list(cfg.get(CONF_IMPORT_SENSORS, [])) if split else [],
            "export": list(cfg.get(CONF_EXPORT_SENSORS, [])) if split else [],
            "invert": bool(cfg[CONF_INVERT]),
        },
        "entities": {
            "status": entity("sensor", f"{prefix}_status"),
            "grid_power": entity("sensor", f"{prefix}_grid_power"),
            "production": entity("sensor", f"{prefix}_production"),
            "exported": entity("sensor", f"{prefix}_energy_exported_today"),
            "mode": entity("select", f"{prefix}_mode"),
            "regulation": entity("switch", f"{prefix}_regulation"),
        },
    }


def _checked(
    selectors: dict[str, Any], changes: dict[str, Any], errors: dict[str, str], prefix: str = ""
) -> dict[str, Any]:
    """Validate values with the selectors of the config flow."""
    out: dict[str, Any] = {}
    for key, value in changes.items():
        if key not in selectors:
            errors[prefix + key] = "invalid"
            continue
        try:
            out[key] = selectors[key](value)
        except vol.Invalid:
            errors[prefix + key] = "invalid"
    return out


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/info"})
@callback
def ws_info(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send the settings and the entities shown by the panel."""
    entry = _loaded_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "Integration not loaded")
        return
    connection.send_result(msg["id"], _info(hass, entry))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/save",
        vol.Optional("settings", default=dict): {str: object},
        vol.Optional("inverters", default=dict): {str: {str: object}},
    }
)
@callback
def ws_save(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Validate every change, then store all of them (or none)."""
    entry = _loaded_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "Integration not loaded")
        return
    errors: dict[str, str] = {}
    settings = clean_settings(_checked(SETTING_SELECTORS, msg["settings"], errors))
    errors.update(validate_settings({**merged_config(entry), **settings}))

    updates = []
    for sub_id, changes in msg["inverters"].items():
        sub = entry.subentries.get(sub_id)
        if sub is None or sub.subentry_type != SUBENTRY_INVERTER:
            errors[sub_id] = "invalid"
            continue
        prefix = f"{sub_id}:"
        data = {**sub.data, **_checked(INVERTER_SELECTORS, changes, errors, prefix)}
        data[CONF_INPUTS] = int(data[CONF_INPUTS])
        # a threshold left at its default keeps following that default
        defaults = _inverter_defaults(data)
        for key in THRESHOLDS:
            if key in changes and data.get(key) == defaults[key]:
                data.pop(key)
        if data[CONF_MIN_LIMIT] >= data[CONF_MAX_POWER]:
            errors[prefix + CONF_MIN_LIMIT] = "min_max"
        inputs = data.get(CONF_INPUT_SENSORS) or []
        if inputs and len(inputs) != data[CONF_INPUTS]:
            errors[prefix + CONF_INPUTS] = "inputs_mismatch"
        updates.append((sub, data))

    if not errors:
        for sub, data in updates:
            hass.config_entries.async_update_subentry(entry, sub, data=data)
        if settings:
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, **settings}
            )
    connection.send_result(msg["id"], {"errors": errors})
