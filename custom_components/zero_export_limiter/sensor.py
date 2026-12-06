"""Sensors of Zero Export Limiter."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import ZeroExportConfigEntry
from .controller import STATUSES, InverterRuntime, ZeroExportController
from .entity import InverterEntity, ZeroExportEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class ControllerSensorDescription(SensorEntityDescription):
    """Sensor reading a value from the controller."""

    value: Callable[[ZeroExportController], Any]


@dataclass(frozen=True, kw_only=True)
class InverterSensorDescription(SensorEntityDescription):
    """Sensor reading a value from one inverter."""

    value: Callable[[InverterRuntime], Any]


def _round(value: float | None, digits: int = 0) -> float | None:
    return None if value is None else round(value, digits)


POWER = {
    "device_class": SensorDeviceClass.POWER,
    "state_class": SensorStateClass.MEASUREMENT,
    "native_unit_of_measurement": UnitOfPower.WATT,
}

CONTROLLER_SENSORS: tuple[ControllerSensorDescription, ...] = (
    ControllerSensorDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUSES,
        value=lambda c: c.status,
    ),
    ControllerSensorDescription(key="grid_power", value=lambda c: _round(c.grid, 1), **POWER),
    ControllerSensorDescription(
        key="production", value=lambda c: _round(c.production, 1), **POWER
    ),
    ControllerSensorDescription(
        key="limit_reserve", value=lambda c: _round(c.reserve), **POWER
    ),
    ControllerSensorDescription(
        key="surplus", value=lambda c: _round(c.surplus, 1), **POWER
    ),
    ControllerSensorDescription(
        key="panel_ceiling",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda c: _round(c.ceiling, 1),
        **POWER,
    ),
)

INVERTER_SENSORS: tuple[InverterSensorDescription, ...] = (
    InverterSensorDescription(
        key="computed_limit", value=lambda i: i.computed, **POWER
    ),
    InverterSensorDescription(
        key="tracked_limit",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda i: _round(i.tracked, 1),
        **POWER,
    ),
    InverterSensorDescription(
        key="saturated_panels",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda i: i.saturated,
    ),
    InverterSensorDescription(
        key="efficiency",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value=lambda i: None if i.efficiency is None else round(i.efficiency * 100, 1),
    ),
    InverterSensorDescription(
        key="last_command",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda i: i.last_command,
    ),
    InverterSensorDescription(
        key="commands_last_hour",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda i: i.commands_last_hour(time.monotonic()),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZeroExportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the sensors."""
    controller = entry.runtime_data
    async_add_entities(
        [ControllerSensor(controller, d) for d in CONTROLLER_SENSORS]
        + [
            LastDecisionSensor(controller, "last_decision"),
            DailyCounterSensor(controller, "commands_today"),
            DailyCounterSensor(controller, "energy_exported_today"),
        ]
    )
    for inv in controller.inverters.values():
        async_add_entities(
            [InverterSensor(controller, inv, d) for d in INVERTER_SENSORS],
            config_subentry_id=inv.key,
        )


class ControllerSensor(ZeroExportEntity, SensorEntity):
    """Value computed by the controller."""

    entity_description: ControllerSensorDescription

    def __init__(
        self, controller: ZeroExportController, description: ControllerSensorDescription
    ) -> None:
        super().__init__(controller, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.controller)


class InverterSensor(InverterEntity, SensorEntity):
    """Value of one inverter."""

    entity_description: InverterSensorDescription

    def __init__(
        self,
        controller: ZeroExportController,
        inv: InverterRuntime,
        description: InverterSensorDescription,
    ) -> None:
        super().__init__(controller, inv, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.inv)


class LastDecisionSensor(ZeroExportEntity, SensorEntity):
    """Summary of the last decision that asked for a command."""

    @property
    def native_value(self) -> datetime | None:
        return self.controller.last_action_time

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.controller.decision_attributes()


class DailyCounterSensor(ZeroExportEntity, RestoreSensor):
    """Counter reset at midnight, restored after a restart."""

    def __init__(self, controller: ZeroExportController, key: str) -> None:
        super().__init__(controller, key)
        self._key = key
        self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        if key == "energy_exported_today":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
            self._attr_suggested_display_precision = 0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_sensor_data()
        state = await self.async_get_last_state()
        if (
            last is not None
            and state is not None
            and last.native_value is not None
            and dt_util.as_local(state.last_changed).date() == dt_util.now().date()
        ):
            restored = float(last.native_value)
            current = getattr(self.controller, self._key)
            setattr(
                self.controller,
                self._key,
                type(current)(max(current, restored)),
            )

    @property
    def native_value(self) -> float | int:
        value = getattr(self.controller, self._key)
        return round(value, 1) if isinstance(value, float) else value
