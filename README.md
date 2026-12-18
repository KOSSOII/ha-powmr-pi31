# PowMr PI31 for Home Assistant

A local, read-only Home Assistant integration for PowMr inverters using Voltronic-style PI31 ASCII commands over a USB–RS485 adapter.

**Development preview (0.1.x).** This project is community-maintained and is not affiliated with PowMr or Home Assistant. The original inverter returned valid protocol frames over RS485; the decoder and serial transport have automated regression tests. The full integration and measurement mapping still require on-device validation.

## Compatibility

Initial target:

- PowMr POW-HVM3.5KW-24V, firmware `00138.01`.
- PI31 protocol (ASCII, adjusted CRC-16/XMODEM).
- USB–RS485 converter, 2400 baud, 8 data bits, no parity, 1 stop bit.
- Home Assistant 2026.12 (targeted; not independently tested in a running HA instance).

Other PI30/PI31 models may respond, but their field layouts and flags may differ. This is **not Modbus RTU**.

Use the same communication port and inverter communication mode that already respond to PI31 queries. Do not connect a USB–RS485 adapter to a powered RS232/Wi-Fi connector. Do not put two active masters on the same RS485 bus or disrupt BMS communications.

## Features

- Local polling, no cloud, MQTT, or ESPHome required.
- Serial device chooser with direct Linux serial paths, USB identifiers, and physical USB paths.
- User-selectable baud rate; optional detection on the selected port only.
- CRC validation for every response and no inverter configuration writes.
- Automatic retries after the adapter/inverter comes back online.
- In-place serial connection reconfiguration without changing existing entity IDs.
- English and Russian setup dialogs.
- Grid presence binary sensor, operating mode, input/output voltage and frequency, output W/VA, load, battery voltage/current/SOC, PV telemetry and read-only settings.

<!-- ha-marketplace:exclude-start -->
## Install through Home Assistant Marketplace

1. Open **Settings > Marketplace > Add from link**.
2. Enter `https://github.com/KOSSOII/ha-powmr-pi31`.
3. If prompted, connect GitHub and select **Integration** as the type.
4. Install PowMr PI31 and restart Home Assistant if requested.
5. Open **Settings > Devices & services > Add integration > PowMr PI31**.

### Manual installation

Copy the directory `custom_components/powmr_pi31` into the Home Assistant configuration directory, then restart Home Assistant. Add PowMr PI31 from the integrations screen. No edits to configuration.yaml are required.
<!-- ha-marketplace:exclude-end -->

## Configure

Choose only the serial adapter connected to the inverter, not another USB coordinator.

| Parameter | Default |
|---|---|
| Serial port | Select the connected adapter |
| Baud | 2400 (8N1) |
| Polling interval | 2 seconds |
| Grid presence threshold | 100 V |

The setup sends QPI and QPIGS and checks the responses. QID and QVFW are queried for device identity and firmware. The integration sends only the supported read-only queries.

Prefer a verified `/dev/serial/by-path/...` when several identical USB converters do not have unique serial identifiers. Otherwise a stable unique `/dev/serial/by-id/...` is usually suitable. The raw names `/dev/ttyUSB0`, `/dev/ttyUSB1` may change after reboot.

To change the connection, open the integration entry menu and choose **Reconfigure**. The old settings are preserved if the connection test fails. Configure the interval and threshold from the integration's options.

## Measurements and limitations

| Query | Use |
|---|---|
| QPI, QID, QVFW | Protocol and device identity during setup |
| QPIGS | Main telemetry |
| QMOD | Operating mode |
| QPIRI | Read-only configuration and rating information, around once a minute |

Grid presence means measured grid voltage is at or above the configured threshold, not that the grid meets all quality requirements. The mode reported by QMOD is separate. Battery net current uses charge minus discharge; estimated battery power is voltage times that net current. The inverter's SOC may differ from the BMS SOC.

Main telemetry becomes unavailable when communication fails rather than being set to zero. Optional query failures do not prevent main telemetry polling. The actual polling interval may increase with timeouts. Several lower-priority diagnostic entities are disabled by default.

Temperature, PV fields and flags follow the conventional PI30/PI31 layout and must be compared with the physical device before relying on them. Not all inverter firmware variants report identical data. Do not use this integration as a safety/protection system or as a replacement for BMS protection.

## Troubleshooting

- Verify the USB device is accessible to Home Assistant Core.
- Confirm the inverter responds at 2400 8N1 in the selected communication mode.
- Confirm the adapter and A/B wiring against the inverter documentation.
- Do not run another serial consumer on the same port.
- Enable debug logging for the integration from the HA integration menu; the logs contain frame-level details (QID reply redacted).
- Download integration diagnostics if reporting a problem. Check the contents of logs and diagnostics for private data before sharing publicly.

## Development and tests

Run the protocol regression and port-selection tests with Python 3.12 or newer:

```sh
python -m unittest discover -s tests -v
```

The tests cover CRC, captured protocol layouts, fragmented responses, echo, malformed frames, connection recovery using a fake serial port, and selection of two identical USB adapters. The QID fixture is synthetic; it contains no real device identifier. A running Home Assistant instance and physical inverter are required for end-to-end testing.

See [issues](https://github.com/KOSSOII/ha-powmr-pi31/issues) for bugs and feature requests.

## License

MIT. See [LICENSE](LICENSE).
