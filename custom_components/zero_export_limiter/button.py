"""Button: set every limit back to the maximum."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ZeroExportConfigEntry
from .const import DOMAIN, MODE_ACTIVE
from .entity import ZeroExportEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZeroExportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the reset button."""
    async_add_entities([ResetButton(entry.runtime_data, "reset_limits")])


class ResetButton(ZeroExportEntity, ButtonEntity):
    """Sends the maximum non-persistent limit to every reachable inverter."""

    async def async_press(self) -> None:
        if self.controller.mode != MODE_ACTIVE:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="observation_mode"
            )
        await self.controller.async_reset_to_max()
