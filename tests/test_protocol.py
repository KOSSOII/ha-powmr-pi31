"""Regression tests using frames captured on POW-HVM3.5KW-24V."""
import contextlib
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

# Load protocol and transport without requiring a live Home Assistant instance.
folder = Path(__file__).resolve().parents[1] / "custom_components" / "powmr_pi31"
package = types.ModuleType("powmr_pi31_test")
package.__path__ = [str(folder)]
sys.modules[package.__name__] = package
protocol = importlib.import_module("powmr_pi31_test.protocol")
transport = importlib.import_module("powmr_pi31_test.transport")

PI = bytes.fromhex("28 50 49 33 31 8A 2A 0D")
QPIGS_PAYLOAD = "(236.0 49.9 236.0 49.9 0283 0214 008 453 28.20 000 100 0048 0000 000.0 00.00 00000 01010101 00 00 00001 110"
QPIGS = QPIGS_PAYLOAD.encode() + bytes.fromhex("5F 9F 0D")
QPIRI_PAYLOAD = "(230.0 15.2 230.0 50.0 15.2 3500 3500 24.0 24.0 23.0 28.2 27.0 3 20 020 0 1 1 1 01 0 0 27.0 0 1"
QPIRI = QPIRI_PAYLOAD.encode() + bytes.fromhex("B3 36 0D")
QMOD = bytes.fromhex("28 4C 06 07 0D")
QID = bytes.fromhex("28 54 45 53 54 30 30 30 30 30 30 30 30 30 31 B0 83 0D")  # Synthetic serial; not a real device ID
QVFW = bytes.fromhex("28 56 45 52 46 57 3A 30 30 31 33 38 2E 30 31 7E 1C 0D")
QVFW2 = bytes.fromhex("28 56 45 52 46 57 32 3A 30 30 30 30 30 2E 30 30 B6 DB 0D")


class FakePort:
    def __init__(self, responses):
        self.responses = responses
        self.buffer = bytearray()
        self.writes = []

    @property
    def in_waiting(self):
        return len(self.buffer)

    def reset_input_buffer(self):
        self.buffer.clear()

    def write(self, packet):
        self.writes.append(packet)
        self.buffer.extend(self.responses.get(packet, b""))
        return len(packet)

    def flush(self):
        pass

    def read(self, count):
        count = min(count, 7)  # split packets across reads
        part = bytes(self.buffer[:count])
        del self.buffer[:count]
        return part


class ProtocolTest(unittest.TestCase):
    def test_requests(self):
        for command, hx in {
            "QPI": "51 50 49 BE AC 0D",
            "QID": "51 49 44 D6 EA 0D",
            "QVFW": "51 56 46 57 62 99 0D",
            "QVFW2": "51 56 46 57 32 C3 F5 0D",
            "QPIGS": "51 50 49 47 53 B7 A9 0D",
            "QMOD": "51 4D 4F 44 49 C1 0D",
        }.items():
            self.assertEqual(protocol.request(command), bytes.fromhex(hx))

    def test_no_write_commands(self):
        with self.assertRaises(ValueError):
            protocol.request("POP02")

    def test_captured_responses(self):
        self.assertEqual(protocol.decode(PI), "PI31")
        self.assertEqual(protocol.decode(QVFW), "VERFW:00138.01")
        self.assertEqual(protocol.decode(QVFW2), "VERFW2:00000.00")
        self.assertEqual(protocol.decode(QID), "TEST0000000001")
        self.assertEqual(protocol.decode(QMOD), "L")
        self.assertEqual(protocol.decode(QPIGS), QPIGS_PAYLOAD[1:])
        self.assertEqual(protocol.decode(QPIRI), QPIRI_PAYLOAD[1:])

    def test_crc_rejects_damage(self):
        with self.assertRaises(protocol.ProtocolError):
            protocol.decode(PI[:-3] + b"\x00\x00\r")

    def test_status_fields(self):
        s = protocol.parse_status(protocol.decode(QPIGS))
        expected = {
            "grid_voltage": 236.0, "grid_frequency": 49.9,
            "output_voltage": 236.0, "output_active_power": 214,
            "output_apparent_power": 283, "output_load": 8,
            "bus_voltage": 453, "battery_voltage": 28.2,
            "battery_soc": 100, "battery_charge_current": 0,
            "battery_discharge_current": 0, "inverter_temperature": 48,
            "pv_power": 1, "battery_power": 0, "ac_charging": True,
            "pv_charging": False, "float_charging": True,
        }
        for key, value in expected.items():
            self.assertEqual(s[key], value, key)

    def test_ratings(self):
        s = protocol.parse_rating(protocol.decode(QPIRI))
        self.assertEqual(s["rated_output_active_power"], 3500)
        self.assertEqual(s["battery_cutoff_voltage"], 23)
        self.assertEqual(s["battery_bulk_voltage"], 28.2)
        self.assertEqual(s["battery_float_voltage"], 27)
        self.assertEqual(s["max_ac_charge_current"], 20)

    def test_signed_power(self):
        p = QPIGS_PAYLOAD[1:].split()
        p[15] = "00010"
        s = protocol.parse_status(" ".join(p))
        self.assertEqual(s["battery_current"], -10)
        self.assertEqual(s["battery_power"], -282)

    def test_corrupt_or_malformed_status(self):
        for data in ("PI31", "0 0 0", QPIGS_PAYLOAD[1:].replace("28.20", "NaN")):
            with self.assertRaises(protocol.ProtocolError):
                protocol.parse_status(data)

    def test_fragmented_echo_and_noise(self):
        pkt = protocol.request("QPI")
        fp = FakePort({pkt: b"junk" + pkt + b"(badAA\r" + PI})
        self.assertEqual(transport.query(fp, "QPI", 0.05), "PI31")

    def test_wrong_response_rejected(self):
        fp = FakePort({protocol.request("QPIGS"): PI})
        with self.assertRaises(protocol.ProtocolError):
            transport.query(fp, "QPIGS", 0.005)

    def test_probe_and_poll(self):
        fp = FakePort({protocol.request(k): v for k, v in {
            "QPI": PI, "QPIGS": QPIGS, "QID": QID, "QVFW": QVFW,
            "QPIRI": QPIRI, "QMOD": QMOD,
        }.items()})
        with patch.object(transport, "open_port", lambda *_: contextlib.nullcontext(fp)):
            self.assertEqual(transport.probe("/dev/fake", 2400)["firmware"], "00138.01")
            client = transport.InverterClient("/dev/fake", 2400)
            s = client.read()
            self.assertEqual(s["mode"], "Line")
            self.assertEqual(s["battery_float_voltage"], 27)
            fp.writes.clear()
            client.read()
            self.assertEqual(fp.writes, [protocol.request("QPIGS"), protocol.request("QMOD")])

    def test_timeout_and_reconnect(self):
        fp = FakePort({protocol.request("QPIGS"): QPIGS,
                       protocol.request("QMOD"): QMOD, protocol.request("QPIRI"): QPIRI})
        with patch.object(transport, "open_port", side_effect=transport.ConnectionError("disconnected")):
            client = transport.InverterClient("/dev/fake", 2400)
            with self.assertRaises(transport.ConnectionError):
                client.read()
        with patch.object(transport, "open_port", lambda *_: contextlib.nullcontext(fp)):
            self.assertEqual(client.read()["grid_voltage"], 236)

if __name__ == "__main__":
    unittest.main()
