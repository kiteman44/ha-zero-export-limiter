"""Mode selector (observation / active)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import ZeroExportConfigEntry
from .const import MODE_ACTIVE, MODE_OBSERVATION
from .entity import ZeroExportEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZeroExportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the mode selector."""
    async_add_entities([ModeSelect(entry.runtime_data, "mode")])


class ModeSelect(ZeroExportEntity, SelectEntity, RestoreEntity):
    """Observation computes and logs only; active sends the limits."""

    _attr_options = [MODE_OBSERVATION, MODE_ACTIVE]

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in self._attr_options:
            await self.controller.async_set_mode(last.state, restoring=True)

    @property
    def current_option(self) -> str:
        return self.controller.mode

    async def async_select_option(self, option: str) -> None:
        await self.controller.async_set_mode(option)
        self.async_write_ha_state()
