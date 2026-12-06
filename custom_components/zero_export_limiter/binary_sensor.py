"""Binary sensors of Zero Export Limiter."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ZeroExportConfigEntry
from .entity import InverterEntity, ZeroExportEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZeroExportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the binary sensors."""
    controller = entry.runtime_data
    async_add_entities([ThrottledBinarySensor(controller, "throttled")])
    for inv in controller.inverters.values():
        async_add_entities(
            [
                ActiveBinarySensor(controller, inv, "active"),
                OscillatingBinarySensor(controller, inv, "oscillating"),
            ],
            config_subentry_id=inv.key,
        )


class ThrottledBinarySensor(ZeroExportEntity, BinarySensorEntity):
    """On when production is held back by a limit."""

    @property
    def is_on(self) -> bool:
        return self.controller.throttled


class ActiveBinarySensor(InverterEntity, BinarySensorEntity):
    """On when the inverter takes part in the regulation."""

    @property
    def is_on(self) -> bool:
        return self.inv.active


class OscillatingBinarySensor(InverterEntity, BinarySensorEntity):
    """On when the limit of the inverter is oscillating."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool:
        return self.inv.oscillating
