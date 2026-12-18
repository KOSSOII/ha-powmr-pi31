"""Serial selector regression tests for two identical CH340 adapters."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

folder = Path(__file__).resolve().parents[1] / "custom_components" / "powmr_pi31"
package = types.ModuleType("powmr_ports_test")
package.__path__ = [str(folder)]
sys.modules[package.__name__] = package
ports = importlib.import_module("powmr_ports_test.serial_ports")

P0 = "/dev/ttyUSB0"
P1 = "/dev/ttyUSB1"
A0 = "/dev/serial/by-path/usb-2-1.1"
A1 = "/dev/serial/by-path/usb-2-1.4"
ID = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"


def device(path, location):
    return types.SimpleNamespace(
        device=path, vid=0x1A86, pid=0x7523, serial_number=None,
        description="USB Serial", location=location,
    )


class SerialPortsTest(unittest.TestCase):
    def setUp(self):
        fake = types.ModuleType("serial")
        fake_tools = types.ModuleType("serial.tools")
        fake_tools.list_ports = types.SimpleNamespace(
            comports=lambda: [device(P0, "2-1.1"), device(P1, "2-1.4")]
        )
        fake.tools = fake_tools
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {"serial": fake, "serial.tools": fake_tools}).start()
        self.glob = patch.object(ports.glob, "glob", side_effect=lambda pattern: {
            "/dev/ttyUSB[0-9]*": [P0, P1],
            "/dev/ttyACM[0-9]*": [],
            "/dev/serial/by-path/*": [A0, A1],
            "/dev/serial/by-id/*": [ID],
        }.get(pattern, [])).start()
        patch.object(ports.os.path, "realpath", side_effect=lambda p: {
            A0: P0, A1: P1, ID: P1,
        }.get(p, p)).start()

    def test_duplicate_ch340_choices(self):
        result = ports.port_choices()
        values = [o["value"] for o in result]
        self.assertEqual(values, [A0, A1, P0, P1, ID])
        self.assertIn("duplicate USB ID", result[-1]["label"])
        self.assertIn("→ /dev/ttyUSB1", result[-1]["label"])
        self.assertIsNone(ports.single_physical_default(result))

    def test_one_physical_adapter(self):
        self.assertEqual(ports.single_physical_default([
            {"value": A1}, {"value": P1}, {"value": ID},
        ]), A1)

    def test_preserve_missing_configured_port(self):
        current = "/dev/ttyUSB99"
        self.assertEqual(ports.port_choices(current)[-1]["value"], current)

    def test_valid_device_paths(self):
        for p in (P0, P1, A0, ID, "/dev/ttyACM0", "/dev/ttyS0"):
            self.assertTrue(ports.valid_path(p))
        for p in ("/dev/mem", "/dev/mmcblk0", "/etc/passwd", "/dev/serial/by-id/../foo"):
            self.assertFalse(ports.valid_path(p))


if __name__ == "__main__":
    unittest.main()
