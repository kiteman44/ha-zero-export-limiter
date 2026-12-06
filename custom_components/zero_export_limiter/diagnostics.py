"""Diagnostics download (entity ids are redacted)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import ZeroExportConfigEntry
from .const import (
    CONF_AC_SENSOR,
    CONF_DC_SENSOR,
    CONF_EXPORT_SENSORS,
    CONF_GRID_SENSORS,
    CONF_IMPORT_SENSORS,
    CONF_INPUT_SENSORS,
    CONF_LIMIT_ENTITY,
    CONF_PRODUCING,
    CONF_REACHABLE,
)

TO_REDACT = {
    CONF_AC_SENSOR,
    CONF_DC_SENSOR,
    CONF_EXPORT_SENSORS,
    CONF_GRID_SENSORS,
    CONF_IMPORT_SENSORS,
    CONF_INPUT_SENSORS,
    CONF_LIMIT_ENTITY,
    CONF_PRODUCING,
    CONF_REACHABLE,
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZeroExportConfigEntry
) -> dict[str, Any]:
    """Configuration and internal state."""
    return {
        "data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": async_redact_data(dict(entry.options), TO_REDACT),
        "inverters": [
            async_redact_data(dict(sub.data), TO_REDACT)
            for sub in entry.subentries.values()
        ],
        "state": entry.runtime_data.diagnostics(),
    }
