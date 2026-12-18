# PI31 telemetry research

The captured QPI reply from POW-HVM3.5KW-24V firmware 00138.01 identifies PI31. Its validated QPIGS response matches the conventional PI30/PI31 field order. Related Voltronic-style implementations are valuable references but do not establish support or units on this particular firmware.

## References

- [ESPHome PipSolar](https://esphome.io/components/pipsolar/): standard QPIGS measurements, QPIRI settings and QPIWS status/fault flags.
- [Solar2MQTT Q1 parser](https://github.com/softwarecrash/Solar2MQTT/blob/main/src/PI_Serial/Q1.h) and [PowMr supplementary scheduler](https://github.com/softwarecrash/Solar2MQTT/blob/main/src/PI_Serial/PowMrPiSupplementScheduler.h): Q1 is used on certain PowMr devices, but variants have different field counts.
- [MPP Solar](https://github.com/jblance/mpp-solar): community implementations and protocol documents for multiple Voltronic-compatible variants, including Q1 and extended energy queries.
- [Voltronic solar inverter HA integration protocol notes](https://github.com/SergeyAnokhin/hacs-voltronic-solar-inverter/blob/main/docs/inverter-protocol.md): another 24 V model uses a different 18-field Q1 layout and additional H-family commands such as HGRID. These are not confirmed on the PowMr PI31 and are not sent by this integration.

## Supplemental queries sent by this integration

| Command | Potential telemetry | Implementation |
|---|---|---|
| QPIWS | Warning/fault bit string | Validate and retain raw bit string; do not assign individual bits yet |
| Q1 | Supplementary current/voltage, temperatures, fan and charge stage (variant-dependent) | Recognize 13/17/18/22/27-field variants; only fan speed and stage decoded for the selected documented layouts, experimental and disabled by default |
| QET | Cumulative PV generation | Eight-digit Wh candidate, experimental and disabled by default |
| QLT | Cumulative load energy | Eight-digit Wh candidate, experimental and disabled by default |
| QPIGS2 | Extended status, potentially extra MPPT channels or L2 values | Retain recognizable numeric frames; no assumed mapping |

The raw recognized responses are exported in `last_data.extra_queries`. The model-specific format or even command support must be verified against real responses. An explicit NAK disables a command until reload; no valid reply produces a five-minute retry delay.

## What QPIGS already tells us

For the captured values 236.0 V, 283 VA and 214 W, output RMS current is approximately 1.199 A and output power factor is approximately 0.756. These are derived from reported measurements (not direct current/PF fields). The actual AC input current and input active power are not exposed by the confirmed QPIGS layout; do not substitute rated grid current from QPIRI, or assume that output AC watts equal grid input watts.

The integration does not change any inverter settings. No proprietary H-family queries are sent.
