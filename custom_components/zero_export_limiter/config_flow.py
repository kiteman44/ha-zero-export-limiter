"""Config flow, options flow and inverter subentries."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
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
    CONF_NAME,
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
    DEFAULT_MIN_LIMIT_RATIO,
    DEFAULTS,
    DOMAIN,
    FAILSAFE_FALLBACK,
    FAILSAFE_FREEZE,
    FAILSAFE_MAX,
    GRID_MODE_NET,
    GRID_MODE_SPLIT,
    MODE_ACTIVE,
    MODE_OBSERVATION,
    SECTION_ADVANCED,
    SECTIONS,
    STOP_KEEP,
    STOP_MAX,
    SUBENTRY_INVERTER,
)
from .validation import looks_persistent, unit_factor

SECTION_THRESHOLDS = "thresholds"
TITLE = "Zero Export Limiter"

POWER_SENSOR = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class=[SensorDeviceClass.POWER, SensorDeviceClass.APPARENT_POWER],
    )
)
POWER_SENSORS = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class=[SensorDeviceClass.POWER, SensorDeviceClass.APPARENT_POWER],
        multiple=True,
    )
)


def _number(
    low: float, high: float, step: float = 1, unit: str | None = None
) -> NumberSelector:
    config = NumberSelectorConfig(min=low, max=high, step=step, mode=NumberSelectorMode.BOX)
    if unit is not None:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


def _select(options: list[str], key: str) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=options, translation_key=key, mode=SelectSelectorMode.DROPDOWN
        )
    )


SETTING_SELECTORS: dict[str, Any] = {
    CONF_MARGIN: _number(-500, 500, 1, "W"),
    CONF_JUMP: _number(1, 500, 1, "W"),
    CONF_PERIOD: _number(2, 60, 1, "s"),
    CONF_PERIODIC_DEVIATION: _number(0, 500, 1, "W"),
    CONF_FORCED: _number(10, 300, 1, "s"),
    CONF_INITIAL_DELAY: _number(0, 30, 0.5, "s"),
    CONF_IMMEDIATE_EXPORT: _number(0, 5000, 1, "W"),
    CONF_IMMEDIATE_IMPORT: _number(0, 20000, 1, "W"),
    CONF_CONFIRM: _number(0, 30, 0.5, "s"),
    CONF_SETTLE: _number(0, 60, 0.5, "s"),
    CONF_MAX_COMMANDS: _number(1, 8, 1),
    CONF_STALE: _number(30, 1800, 1, "s"),
    CONF_FAILSAFE: _select([FAILSAFE_FALLBACK, FAILSAFE_FREEZE, FAILSAFE_MAX], "failsafe_action"),
    CONF_FALLBACK_PCT: _number(0, 100, 1, "%"),
    CONF_STOP_ACTION: _select([STOP_MAX, STOP_KEEP], "stop_action"),
    CONF_START_MODE: _select([MODE_OBSERVATION, MODE_ACTIVE], "start_mode"),
    CONF_ETA_DEFAULT: _number(0.5, 1, 0.01),
    CONF_ETA_MIN: _number(0.5, 1, 0.01),
    CONF_ETA_MAX: _number(0.5, 1, 0.01),
    CONF_DC_MIN: _number(0, 1000, 1, "W"),
}

INVERTER_SELECTORS: dict[str, Any] = {
    CONF_MAX_POWER: _number(1, 100000, 1, "W"),
    CONF_MIN_LIMIT: _number(0, 100000, 1, "W"),
    CONF_INPUTS: _number(1, 6, 1),
    CONF_DOWN_THRESHOLD: _number(0, 500, 1, "W"),
    CONF_UP_THRESHOLD: _number(0, 500, 1, "W"),
    CONF_SAT_ABS: _number(0, 500, 1, "W"),
    CONF_SAT_REL: _number(0, 50, 1, "%"),
}

INTEGER_SETTINGS = {CONF_MAX_COMMANDS, CONF_FALLBACK_PCT}


# --------------------------------------------------------------------- helpers


def _flatten(user_input: dict[str, Any]) -> dict[str, Any]:
    """Merge section dictionaries into one flat dictionary."""
    out: dict[str, Any] = {}
    for key, value in user_input.items():
        if isinstance(value, dict):
            out.update(value)
        else:
            out[key] = value
    return out


def _grid_mode_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_GRID_MODE, default=current.get(CONF_GRID_MODE, GRID_MODE_NET)
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[GRID_MODE_NET, GRID_MODE_SPLIT],
                    translation_key="grid_mode",
                    mode=SelectSelectorMode.LIST,
                )
            ),
            vol.Required(
                CONF_INVERT, default=current.get(CONF_INVERT, False)
            ): BooleanSelector(),
        }
    )


def _grid_schema(mode: str, current: dict[str, Any]) -> vol.Schema:
    if mode == GRID_MODE_SPLIT:
        return vol.Schema(
            {
                vol.Required(
                    CONF_IMPORT_SENSORS, default=current.get(CONF_IMPORT_SENSORS, [])
                ): POWER_SENSORS,
                vol.Required(
                    CONF_EXPORT_SENSORS, default=current.get(CONF_EXPORT_SENSORS, [])
                ): POWER_SENSORS,
            }
        )
    return vol.Schema(
        {
            vol.Required(
                CONF_GRID_SENSORS, default=current.get(CONF_GRID_SENSORS, [])
            ): POWER_SENSORS
        }
    )


def _validate_grid(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    for key in (CONF_GRID_SENSORS, CONF_IMPORT_SENSORS, CONF_EXPORT_SENSORS):
        if key not in data:
            continue
        if not data[key]:
            errors[key] = "sensor_required"
            continue
        for entity_id in data[key]:
            state = hass.states.get(entity_id)
            if state is not None and unit_factor(
                state.attributes.get("unit_of_measurement")
            ) is None:
                errors[key] = "not_power_unit"
    return errors


def _settings_schema(current: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {}
    for name, keys in SECTIONS.items():
        inner = {
            vol.Required(key, default=current.get(key, DEFAULTS[key])): SETTING_SELECTORS[
                key
            ]
            for key in keys
        }
        fields[vol.Required(name)] = section(
            vol.Schema(inner), {"collapsed": name == SECTION_ADVANCED}
        )
    return vol.Schema(fields)


def clean_settings(data: dict[str, Any]) -> dict[str, Any]:
    for key in INTEGER_SETTINGS:
        if key in data:
            data[key] = int(data[key])
    return data


def validate_settings(data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if data[CONF_ETA_MIN] > data[CONF_ETA_MAX]:
        errors["base"] = "eta_bounds"
    return errors


# ------------------------------------------------------------------ main flow


class ZeroExportConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create the controller: grid measurement, then global settings."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options: same steps as the creation."""
        return ZeroExportOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Inverters are subentries."""
        return {SUBENTRY_INVERTER: InverterSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how the grid is measured."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_grid()
        return self.async_show_form(step_id="user", data_schema=_grid_mode_schema({}))

    async def async_step_grid(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select the grid sensor(s)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_grid(self.hass, user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_settings()
        return self.async_show_form(
            step_id="grid",
            data_schema=_grid_schema(self._data[CONF_GRID_MODE], user_input or {}),
            errors=errors,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Global regulation and safety settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = clean_settings(_flatten(user_input))
            errors = validate_settings(data)
            if not errors:
                self._data.update(data)
                return self.async_create_entry(title=TITLE, data=self._data)
        return self.async_show_form(
            step_id="settings", data_schema=_settings_schema({}), errors=errors
        )


class ZeroExportOptionsFlow(OptionsFlow):
    """Change the grid measurement and the global settings."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @property
    def _current(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.config_entry.data, **self.config_entry.options}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Grid measurement mode."""
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_grid()
        return self.async_show_form(
            step_id="init", data_schema=_grid_mode_schema(self._current)
        )

    async def async_step_grid(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Grid sensor(s)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_grid(self.hass, user_input)
            if not errors:
                self._data.update(user_input)
                return await self.async_step_settings()
        return self.async_show_form(
            step_id="grid",
            data_schema=_grid_schema(
                self._data[CONF_GRID_MODE], user_input or self._current
            ),
            errors=errors,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Global settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = clean_settings(_flatten(user_input))
            errors = validate_settings(data)
            if not errors:
                self._data.update(data)
                for key in (CONF_GRID_SENSORS, CONF_IMPORT_SENSORS, CONF_EXPORT_SENSORS):
                    self._data.setdefault(key, [])
                return self.async_create_entry(data=self._data)
        return self.async_show_form(
            step_id="settings", data_schema=_settings_schema(self._current), errors=errors
        )


# ------------------------------------------------------------------ inverters


def _inverter_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME): TextSelector(),
            vol.Required(CONF_LIMIT_ENTITY): EntitySelector(
                EntitySelectorConfig(domain="number")
            ),
            vol.Required(CONF_MAX_POWER): INVERTER_SELECTORS[CONF_MAX_POWER],
            vol.Optional(CONF_MIN_LIMIT): INVERTER_SELECTORS[CONF_MIN_LIMIT],
            vol.Required(CONF_INPUTS, default=1): INVERTER_SELECTORS[CONF_INPUTS],
            vol.Required(CONF_AC_SENSOR): POWER_SENSOR,
            vol.Optional(CONF_INPUT_SENSORS): POWER_SENSORS,
            vol.Optional(CONF_DC_SENSOR): POWER_SENSOR,
            vol.Optional(CONF_REACHABLE): EntitySelector(
                EntitySelectorConfig(domain="binary_sensor")
            ),
            vol.Optional(CONF_PRODUCING): EntitySelector(
                EntitySelectorConfig(domain="binary_sensor")
            ),
            vol.Required(SECTION_THRESHOLDS): section(
                vol.Schema(
                    {
                        vol.Optional(key): INVERTER_SELECTORS[key]
                        for key in (
                            CONF_DOWN_THRESHOLD,
                            CONF_UP_THRESHOLD,
                            CONF_SAT_ABS,
                            CONF_SAT_REL,
                        )
                    }
                ),
                {"collapsed": True},
            ),
        }
    )


class InverterSubentryFlow(ConfigSubentryFlow):
    """Add or reconfigure an inverter."""

    def _validate(self, data: dict[str, Any]) -> dict[str, str]:
        errors: dict[str, str] = {}
        limit_entity = data[CONF_LIMIT_ENTITY]
        state = self.hass.states.get(limit_entity)
        name = state.name if state else None
        unit = state.attributes.get("unit_of_measurement") if state else None
        if looks_persistent(limit_entity, name):
            errors[CONF_LIMIT_ENTITY] = "persistent_limit"
        elif unit == "%":
            errors[CONF_LIMIT_ENTITY] = "percent_limit"
        elif unit not in (None, "W"):
            errors[CONF_LIMIT_ENTITY] = "limit_unit"
        current_id = (
            self._get_reconfigure_subentry().subentry_id
            if self.source == "reconfigure"
            else None
        )
        for sub_id, sub in self._get_entry().subentries.items():
            if sub_id != current_id and sub.data.get(CONF_LIMIT_ENTITY) == limit_entity:
                errors[CONF_LIMIT_ENTITY] = "limit_already_used"
        if data[CONF_MIN_LIMIT] >= data[CONF_MAX_POWER]:
            errors[CONF_MIN_LIMIT] = "min_max"
        inputs = data.get(CONF_INPUT_SENSORS) or []
        if inputs and len(inputs) != data[CONF_INPUTS]:
            errors[CONF_INPUT_SENSORS] = "inputs_mismatch"
        return errors

    @staticmethod
    def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
        data = _flatten(user_input)
        data[CONF_INPUTS] = int(data[CONF_INPUTS])
        if data.get(CONF_MIN_LIMIT) is None:
            data[CONF_MIN_LIMIT] = round(data[CONF_MAX_POWER] * DEFAULT_MIN_LIMIT_RATIO)
        return {k: v for k, v in data.items() if v not in (None, "", [])}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add an inverter."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = self._normalize(user_input)
            errors = self._validate(data)
            if not errors:
                return self.async_create_entry(title=data[CONF_NAME], data=data)
        schema = _inverter_schema()
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change an inverter."""
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = self._normalize(user_input)
            errors = self._validate(data)
            if not errors:
                return self.async_update_and_abort(
                    self._get_entry(), subentry, title=data[CONF_NAME], data=data
                )
        current = dict(user_input or subentry.data)
        thresholds = {
            k: current.pop(k)
            for k in (CONF_DOWN_THRESHOLD, CONF_UP_THRESHOLD, CONF_SAT_ABS, CONF_SAT_REL)
            if k in current
        }
        current[SECTION_THRESHOLDS] = thresholds
        schema = self.add_suggested_values_to_schema(_inverter_schema(), current)
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
        )
