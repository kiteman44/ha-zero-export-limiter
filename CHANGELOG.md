# Changelog

## 0.2.0 — 2026-12-11 (pre-release)

- Sidebar panel (administrators only): live flow diagram, today's chart,
  *Mode* and *Regulation* controls, all settings with plain-language
  explanations and recommended values, per-inverter settings. en/fr/de.
- Websocket commands `zero_export_limiter/info` and `zero_export_limiter/save`;
  saving validates everything first and applies all changes or none.
- New icon in the panel's style (sun with circuit-trace rays, export stopped
  by a limit bar), with a dark-theme variant.
- Inverter fields share their validation bounds between the config flow and
  the panel.

## 0.1.1 — 2026-12-06 (pre-release)

- `tools/compare_reference.py`: compare observation-mode decisions with the
  limits applied by the controller currently in charge.
- Icon shipped in the integration `brand/` folder.
- README in French and German; requirements, settings reference, FAQ,
  troubleshooting.
- Fix: reconfiguring an inverter failed with a server error (infinite
  recursion in the subentry flow).

## 0.1.0 — 2026-12-06 (pre-release)

- First version: water-filling per-panel ceiling, import confirmation,
  command tracking, observation mode, failsafe, rate limit, en/fr/de.
