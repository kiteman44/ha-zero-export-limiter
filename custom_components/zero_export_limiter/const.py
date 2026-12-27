"""Constants for Zero Export Limiter."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "zero_export_limiter"
SUBENTRY_INVERTER: Final = "inverter"

# Grid measurement
CONF_GRID_MODE: Final = "grid_mode"
GRID_MODE_NET: Final = "net"
GRID_MODE_SPLIT: Final = "split"
CONF_GRID_SENSORS: Final = "grid_sensors"
CONF_IMPORT_SENSORS: Final = "import_sensors"
CONF_EXPORT_SENSORS: Final = "export_sensors"
CONF_INVERT: Final = "invert"

# Regulation
CONF_MARGIN: Final = "margin"
CONF_JUMP: Final = "jump"
CONF_PERIOD: Final = "period"
CONF_PERIODIC_DEVIATION: Final = "periodic_deviation"
CONF_FORCED: Final = "forced_interval"
CONF_INITIAL_DELAY: Final = "initial_delay"
CONF_IMMEDIATE_EXPORT: Final = "immediate_export"
CONF_IMMEDIATE_IMPORT: Final = "immediate_import"
CONF_CONFIRM: Final = "confirm_delay"
CONF_SETTLE: Final = "settle_time"

# Safety
CONF_MAX_COMMANDS: Final = "max_commands"
CONF_STALE: Final = "stale_timeout"
CONF_FAILSAFE: Final = "failsafe_action"
CONF_FALLBACK_PCT: Final = "fallback_percent"
CONF_STOP_ACTION: Final = "stop_action"
CONF_START_MODE: Final = "start_mode"

# Efficiency
CONF_ETA_DEFAULT: Final = "eta_default"
CONF_ETA_MIN: Final = "eta_min"
CONF_ETA_MAX: Final = "eta_max"
CONF_DC_MIN: Final = "dc_min"

FAILSAFE_FREEZE: Final = "freeze"
FAILSAFE_MAX: Final = "max"
FAILSAFE_FALLBACK: Final = "fallback"
STOP_KEEP: Final = "keep"
STOP_MAX: Final = "max"
MODE_OBSERVATION: Final = "observation"
MODE_ACTIVE: Final = "active"

SECTION_REGULATION: Final = "regulation"
SECTION_SAFETY: Final = "safety"
SECTION_ADVANCED: Final = "advanced"

DEFAULTS: Final[dict[str, object]] = {
    CONF_INVERT: False,
    CONF_MARGIN: 15,
    CONF_JUMP: 20,
    CONF_PERIOD: 10,
    CONF_PERIODIC_DEVIATION: 40,
    CONF_FORCED: 30,
    CONF_INITIAL_DELAY: 5,
    CONF_IMMEDIATE_EXPORT: 150,
    CONF_IMMEDIATE_IMPORT: 1000,
    CONF_CONFIRM: 10,
    CONF_SETTLE: 5,
    CONF_MAX_COMMANDS: 6,
    CONF_STALE: 180,
    CONF_FAILSAFE: FAILSAFE_FALLBACK,
    CONF_FALLBACK_PCT: 0,
    CONF_STOP_ACTION: STOP_MAX,
    CONF_START_MODE: MODE_OBSERVATION,
    CONF_ETA_DEFAULT: 0.95,
    CONF_ETA_MIN: 0.85,
    CONF_ETA_MAX: 1.0,
    CONF_DC_MIN: 50,
}

SECTIONS: Final[dict[str, tuple[str, ...]]] = {
    SECTION_REGULATION: (
        CONF_MARGIN,
        CONF_JUMP,
        CONF_PERIOD,
        CONF_PERIODIC_DEVIATION,
        CONF_FORCED,
        CONF_INITIAL_DELAY,
        CONF_IMMEDIATE_EXPORT,
        CONF_IMMEDIATE_IMPORT,
        CONF_CONFIRM,
        CONF_SETTLE,
    ),
    SECTION_SAFETY: (
        CONF_MAX_COMMANDS,
        CONF_STALE,
        CONF_FAILSAFE,
        CONF_FALLBACK_PCT,
        CONF_STOP_ACTION,
        CONF_START_MODE,
    ),
    SECTION_ADVANCED: (CONF_ETA_DEFAULT, CONF_ETA_MIN, CONF_ETA_MAX, CONF_DC_MIN),
}

# Inverter subentry
CONF_NAME: Final = "name"
CONF_LIMIT_ENTITY: Final = "limit_entity"
CONF_MAX_POWER: Final = "max_power"
CONF_MIN_LIMIT: Final = "min_limit"
CONF_INPUTS: Final = "inputs"
CONF_AC_SENSOR: Final = "ac_sensor"
CONF_INPUT_SENSORS: Final = "input_sensors"
CONF_DC_SENSOR: Final = "dc_sensor"
CONF_REACHABLE: Final = "reachable_sensor"
CONF_PRODUCING: Final = "producing_sensor"
CONF_DOWN_THRESHOLD: Final = "down_threshold"
CONF_UP_THRESHOLD: Final = "up_threshold"
CONF_SAT_ABS: Final = "saturation_abs"
CONF_SAT_REL: Final = "saturation_rel"

# Defaults by measurement mode: (down, up, sat_abs, sat_rel %)
INVERTER_DEFAULTS_PER_INPUT: Final = (8.0, 20.0, 8.0, 10.0)
INVERTER_DEFAULTS_AC: Final = (10.0, 10.0, 15.0, 12.0)
DEFAULT_MIN_LIMIT_RATIO: Final = 0.03
PRODUCING_AC_THRESHOLD: Final = 5.0
ACK_TIMEOUT: Final = 15.0
# Longest wait, after a command, for inverter readings that reflect it.
FRESH_TIMEOUT: Final = 15.0
FRESH_POLL: Final = 0.5
REPAIR_AFTER: Final = 600.0

SIGNAL_UPDATE: Final = f"{DOMAIN}_update_{{}}"
