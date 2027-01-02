# Zero Export Limiter

**English** · [Français](README.fr.md) · [Deutsch](README.de.md)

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
- **Fresh readings**: after a command, the next computation waits (15 s at most)
  until the inverters report their new power. The grid sensor reacts first, and
  mixing new and old readings overcorrects. An export above the *immediate
  export* threshold is never delayed.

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

## Requirements

- Home Assistant 2025.3 or later (2026.3 or later to display the icon).
- A grid power sensor that updates often: every few seconds is ideal, and
  gaps of more than a minute slow the regulation down.
- For each inverter, a **non-persistent** power limit exposed as a `number`
  entity in watts. With OpenDTU over MQTT this is usually
  `number.<inverter>_limit_nonpersistent_absolute`. Limits in percent are not
  supported.
- Recommended: one DC power sensor per input, so that capped panels are
  detected precisely, and *reachable* / *producing* binary sensors.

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

Settings can be changed later with *Configure*; inverters with their own
*Reconfigure* menu.

### Sidebar panel

The integration adds a **Zero Export Limiter** page to the sidebar
(administrators only). It shows:

- a live diagram of the power flows between the panels, the inverters, the
  house and the grid, with each inverter's current limit,
  in five styles to choose from above it (the *House* style also follows the
  sun and your weather entity, if any);
- today's chart of grid power and production, with exported energy;
- the *Mode* and *Regulation* controls;
- every setting, grouped by purpose, with a plain-language explanation, what
  happens when it is raised or lowered, and the recommended value;
- the inverters' own settings.

Changes are checked, then saved all together or not at all; the integration
reloads and keeps regulating. The panel never writes an inverter limit
itself. Adding an inverter or changing the grid sensors still goes through
*Settings → Devices & services*. Flow animations follow the system's
*reduce motion* preference and can be switched on or off at the bottom of the
page.

### Settings reference

| Setting | Default | Meaning |
|---|---|---|
| Target margin | 15 W | Grid power aimed at. Positive = keep a small import so that nothing is exported. |
| Grid jump | 20 W | A grid change at least this large triggers an evaluation. |
| Periodic check | 10 s | Interval of the periodic evaluation. |
| Periodic deviation | 40 W | The periodic check acts only if the grid is this far from the target… |
| Forced interval | 30 s | …or if no evaluation happened for this long. |
| Initial delay | 5 s | Wait before acting, to let the measurement settle. |
| Immediate export / import | 150 W / 1000 W | Above these, the initial delay is skipped. |
| Import confirmation | 10 s | An import must last this long before a limit is raised (short loads are ignored). |
| Settling time | 5 s | No raise on an inverter for this long after a command. |
| Max commands per minute | 6 (1–8) | Per inverter. Protects the inverter and the radio link. |
| Grid timeout | 180 s | Grid sensor silent or unavailable for this long = lost. |
| Action on grid loss | fallback | `fallback` (lower to the fallback limit), `freeze` (keep), `max`. |
| Fallback limit | 0 % | Percent of maximum, never below the inverter minimum. |
| Action on stop | max | `max` (limits back to maximum) or `keep`. |
| Start mode | observation | Mode used when the integration is first set up. |
| Efficiency (advanced) | 0.95 (0.85–1.00) | AC/DC efficiency estimate used to convert panel power to AC. |
| Minimum DC (advanced) | 50 W | Below this DC power, the default efficiency is used. |

Per inverter (*thresholds* section), the defaults depend on whether
per-input sensors are configured:

| Threshold | Per-input sensors | AC power only |
|---|---|---|
| Lower when the change is at least | 8 W | 10 W |
| Raise when the change is at least | 20 W | 10 W |
| Panel capped if within | 8 W | 15 W |
| … or within (% of its share) | 10 % | 12 % |

## Migrating from an automation or script

1. Keep your current automation running.
2. Add the integration in **observation** mode with the same inverters. It
   computes and logs the commands it would send, without sending anything.
3. After a sunny day with some export, compare both controllers with
   `tools/compare_reference.py` (see [Development](#development)) or by
   looking at the *Computed limit* sensors next to your limit entities.
4. Disable your automation, then set *Mode* to **Active**. Never let both
   control the same inverter.
5. To go back, set *Mode* to *Observation* (limits return to maximum) and
   re-enable your automation.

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

## FAQ

**Why an integration rather than an automation?**
The control logic is the same, but the integration keeps its state in memory
(last command, acknowledgement, settling, confirmation window, rate limit),
handles sensor loss and restarts explicitly, is configured from the UI, and
is covered by automated tests. An automation is easier to tweak on the spot
but harder to read, test and share.

**Is it faster than an automation?**
Not with the default settings, which reproduce a proven automation. Reaction
time is limited by the hardware: the meter update rate and the inverter, which
takes a few seconds to receive, apply and confirm a new limit. You can shorten
the initial delay and the confirmation window, but going faster than the
inverter responds makes the limit oscillate. Use observation mode and the
*Last command* / *Tracked limit* sensors to see how fast your inverters react.

**Does it write to the inverter's flash memory?**
Only if you select a persistent limit entity, which the configuration tries to
refuse. Use the non-persistent limit.

**What happens when Home Assistant restarts?**
On stop, limits are set back to maximum (unless *Action on stop* is `keep`).
On start, the mode and the regulation switch are restored, and regulation
resumes at the first grid measurement.

**Can I use the surplus for an EV, a water heater or a battery?**
The integration only limits production. Use the *Throttling*, *Limit reserve*
and *Available surplus* entities in your own automations to start or raise a
load; the integration then raises the limits on its own as consumption grows.

**Does it work with a battery or a hybrid inverter?**
It controls only inverters exposing a power limit. A battery that charges
from export or discharges to cover import also acts on the grid power: both
controllers may fight. This setup is not tested.

**Single-phase or three-phase?**
Both. With one sensor per phase, the **sum** is regulated. If your meter or
contract counts export per phase without netting, one phase may still
export while another imports.

**Several inverters of different sizes?**
Yes. They are handled together through the common per-panel ceiling, so
panels are capped evenly whatever inverter they are connected to.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Status `idle` | No inverter is active: not reachable, not producing, or limit unreadable. Normal at night. |
| Status `grid_unavailable` | The grid sensor is unavailable or has not reported for the grid timeout. |
| Status `rate_limited` | The command limit per minute was reached. Often a sign of oscillation. |
| *Oscillating* is on | The limit goes up and down repeatedly: increase the thresholds or the margin, or check the meter update rate. |
| *Computed limit* stays empty | No command was needed yet, or the inverter is not active. |
| Inverter refused during setup | The limit entity looks persistent, is in percent, or is already used by another inverter. |

Download the **diagnostics** (integration page → ⋮) when reporting an issue:
entity ids are redacted.

## Limitations

- Power limits in percent and persistent limits are not supported.
- One controller per Home Assistant instance.
- The regulation needs a reasonably fast grid sensor; with updates every
  minute or more, export will be corrected late.
- Per-phase export (without netting) is not regulated phase by phase.

## Removal

Delete the integration from *Settings → Devices & services*. With the default
*Action on stop*, the limits go back to maximum. Then remove it from HACS (or
delete `custom_components/zero_export_limiter`) and restart Home Assistant.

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
- `tools/compare_reference.py` compares the commands decided in observation
  mode with the limits actually applied by the controller in charge (read-only,
  from the history). Run it with `--help` for the mapping file format.
- `tools/make_logo.py` draws the light and dark icons in `custom_components/zero_export_limiter/brand/`.

```bash
pip install -r requirements_test.txt
pytest
```

## License

MIT
