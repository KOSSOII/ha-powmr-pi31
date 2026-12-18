# Changelog

## 0.1.3 — 2026-12-18

- Add estimated output AC current, output power factor and battery charge/discharge powers.
- Add a fault-mode binary sensor based on QMOD.
- Allow a one-second polling interval while keeping two seconds as the default.
- Add staggered read-only QPIWS, Q1, QET, QLT and QPIGS2 probes; retain response status and recognized raw payloads in diagnostics.
- Add disabled-by-default experimental fan speed, charging stage and energy counters.
- Disable raw QPIGS/QPIRI and status-flag sensors by default for new installations. Existing registry choices are preserved.
- Add local light/dark integration brand assets (original inverter illustration, not the manufacturer's official logo).
- Expand protocol and transport regression tests.

## 0.1.2 — 2026-12-18

- Prepare the integration for installation from a custom Home Assistant Marketplace repository.
- Add repository metadata and public installation documentation.
- Remove the actual serial-number response from tests and redact QID replies in debug logs.
- Preserve the initial configuration flow and entity IDs.

## 0.1.1

- Show both raw USB adapters and their by-id/by-path aliases.
- Reconfigure port and baud without removing the device.

## 0.1.0

- Initial local PI31 read-only integration and protocol tests.
