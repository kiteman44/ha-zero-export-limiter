# Zero Export Limiter

Home Assistant integration that keeps grid export close to zero by adjusting
the **non-persistent power limit** of one or more micro-inverters
(Hoymiles through OpenDTU or AhoyDTU, or any inverter exposing a `number`
entity for its power limit in watts).

It runs as a native asynchronous control loop instead of an automation. You
configure it entirely from the UI, and it ships with an **observation mode**
for trying it safely next to your existing setup.

> [!WARNING]
> Only use a **non-persistent** limit. Writing a persistent limit many times a
> day wears out the inverter's flash memory. The integration refuses entities
> that look persistent, but it cannot detect every case: check what you select.

## How it works

- **One ceiling for every panel.** A multi-input inverter splits its limit
  equally between its MPPT inputs. The integration therefore computes a
  single per-panel ceiling `c` and sets each inverter to `inputs × c`. No
  inverter has priority over another.
- **When exporting**, it computes `c` exactly ("water-filling" over every
  panel of every active inverter) so that grid power returns to the target
  margin. In this branch a limit can only go down.
- **When importing** and some panels are capped, it waits a short
  confirmation window and keeps the smallest import seen, so short loads are
  ignored. It then raises only the inverters that have capped panels, by
  `need / number of capped panels` per panel.
- **Inverters left out**: unreachable inverters, inverters that are not
  producing and inverters whose limit cannot be read are ignored.
- **Command tracking**: the last command is used as the current limit until
  the inverter confirms it. This avoids double corrections when the limit
  entity lags. A settling time prevents raises based on stale measurements.

## Safety

- **Lost grid sensor**: if the grid sensor is unavailable or stops reporting,
  the limits are frozen. After a configurable delay, one action is applied:
  lower to a fallback limit (default: the minimum), keep the limits, or set
  them to maximum.
- **Command rate limit**: at most *N* commands per minute and per inverter
  (default 6). Oscillations are detected and reported.
- **Bounds**: the minimum and maximum limits are always respected.
- **Stop action**: when Home Assistant stops, the regulation is switched off
  or observation mode is selected, the limits are set back to maximum. This
  can be disabled.
- **Repairs**: issues are raised for a persistent-looking limit entity and
  for a grid sensor lost for more than 10 minutes.

## Installation

### HACS (custom repository)

1. HACS → ⋮ → *Custom repositories* → add
   `https://github.com/kiteman44/ha-zero-export-limiter`, category *Integration*.
2. Install **Zero Export Limiter** and restart Home Assistant.

### Manual

Copy `custom_components/zero_export_limiter` into your `config/custom_components`
folder and restart Home Assistant.

## Configuration

*Settings → Devices & services → Add integration → Zero Export Limiter*

1. **Grid measurement.** Choose one of:
   - one or more signed power sensors (+ import, − export). With one sensor
     per phase, their sum is regulated;
   - separate import and export sensors (e.g. a smart meter's
     consumption and injection readings).

   An *invert sign* option is available, and kW is converted automatically.
2. **Settings**: target margin, timings, safety. The defaults suit most
   installations.
3. **Add inverter** (repeat for each inverter):
   - **required**: name, non-persistent limit entity (W), maximum power,
     number of MPPT inputs, AC power sensor;
   - **optional**: minimum limit (default 3 % of maximum), one DC power
     sensor per input, total DC power sensor (for the efficiency estimate),
     *reachable* and *producing* binary sensors, thresholds.

   Without per-input sensors, the AC power is split equally between the
   inputs.

The integration starts in **observation** mode. Switch the *Mode* select to
*Active* when you are satisfied with its decisions.

## Entities

| Entity | Description |
|---|---|
| Mode (select) | `observation` (compute and log only) / `active` |
| Regulation (switch) | Turns the regulation on or off |
| Set limits to maximum (button) | Active mode only |
| Status | regulating, observing, idle, grid unavailable, disabled, rate limited |
| Grid power, Production | Net grid power used for regulation, total AC production |
| Throttling (binary) | Some production is held back by a limit |
| Limit reserve | Σ (max − limit): upper bound of the throttled power |
| Available surplus (minimum) | Current export: power you can use without importing |
| Last decision | Time of the last command, with all details as attributes |
| Commands today, Energy exported today | Daily counters |
| Per inverter | Computed limit, regulated, tracked limit, saturated panels, efficiency, last command, commands last hour, oscillating |

`Throttling`, `Limit reserve` and `Available surplus` are designed for your
own automations, such as raising an EV charging current step by step while
production is throttled.

## Logs

```yaml
logger:
  logs:
    custom_components.zero_export_limiter: debug
```

At `info` level, every decision that sends (or would send, in observation
mode) a command is logged on one line.

## Development

- `algorithm.py` holds the pure control logic, without Home Assistant
  imports.
- `tests/test_reference_equivalence.py` replays a real, anonymized day of
  history. On every grid change it checks that the algorithm takes exactly the
  decisions of the reference automation, executed from its own Jinja
  templates.
- `tools/export_history.py` exports and anonymizes your own history for new
  test scenarios. `tools/build_translations.py` generates the `en`, `fr` and
  `de` translations.

```bash
pip install -r requirements_test.txt
pytest
```

## License

MIT
