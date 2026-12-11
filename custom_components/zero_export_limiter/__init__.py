"""Zero Export Limiter: zero-export control of micro-inverters."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .controller import ZeroExportController
from .panel import async_remove_panel, async_setup_panel

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

type ZeroExportConfigEntry = ConfigEntry[ZeroExportController]


async def async_setup_entry(hass: HomeAssistant, entry: ZeroExportConfigEntry) -> bool:
    """Set up the controller and its entities."""
    controller = ZeroExportController(hass, entry)
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.async_start()
    await async_setup_panel(hass)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZeroExportConfigEntry) -> bool:
    """Stop the controller (applying the stop action) and unload entities."""
    if entry.disabled_by is not None:
        async_remove_panel(hass)
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the sidebar panel with the integration."""
    async_remove_panel(hass)


async def _async_update_listener(
    hass: HomeAssistant, entry: ZeroExportConfigEntry
) -> None:
    """Options or inverters changed: reload without resetting the limits."""
    entry.runtime_data.skip_stop_action = True
    await hass.config_entries.async_reload(entry.entry_id)
