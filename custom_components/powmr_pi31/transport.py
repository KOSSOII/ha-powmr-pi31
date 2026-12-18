"""Blocking serial transport, always used in a Home Assistant executor."""
from contextlib import contextmanager
import logging
import time
from threading import Lock

from .const import BAUD_RATES
from .protocol import (
    ProtocolError, UnsupportedCommand, decode, parse_mode, parse_rating,
    parse_status, parse_extra, EXTRA_COMMANDS, request, validate,
)

_LOGGER = logging.getLogger(__name__)


class ConnectionError(Exception):
    """The serial port or required protocol exchange failed."""


@contextmanager
def open_port(path, baud):
    import serial

    try:
        with serial.Serial(
            port=path, baudrate=baud, bytesize=8, parity="N", stopbits=1,
            timeout=0.05, write_timeout=1, xonxoff=False, rtscts=False,
            dsrdtr=False, exclusive=True,
        ) as port:
            time.sleep(0.03)
            yield port
    except (serial.SerialException, OSError, ValueError) as err:
        raise ConnectionError(f"{path}: {err}") from err


def query(port, command, timeout=1.6):
    """Read a single verified response; skip echo, noise and invalid CRC."""
    packet = request(command)
    port.reset_input_buffer()
    if port.write(packet) != len(packet):
        raise ConnectionError(f"Incomplete write for {command}")
    port.flush()
    deadline = time.monotonic() + timeout
    frame = bytearray()
    last_error = "no valid response"
    raw = bytearray()
    while time.monotonic() < deadline:
        chunk = port.read(min(max(port.in_waiting, 1), 1024))
        if not chunk:
            continue
        raw.extend(chunk[:max(0, 512-len(raw))])
        for b in chunk:
            if b == 0x28:
                frame = bytearray((b,))
            elif frame:
                frame.append(b)
                if b == 0x0D:
                    try:
                        payload = decode(bytes(frame))
                        validate(command, payload)
                    except UnsupportedCommand:
                        raise
                    except ProtocolError as err:
                        last_error = str(err)
                        frame.clear()
                    else:
                        _LOGGER.debug("%s TX=%s RX=%s", command, packet.hex(" "), "[redacted]" if command == "QID" else bytes(frame).hex(" "))
                        return payload
                elif len(frame) > 1024:
                    frame.clear()
    _LOGGER.debug("%s TX=%s RX=%s (%s)", command, packet.hex(" "), "[redacted]" if command == "QID" else raw.hex(" "), last_error)
    raise ProtocolError(f"{command}: {last_error}")


def optional(port, command, parser):
    try:
        return parser(query(port, command))
    except ProtocolError as err:
        _LOGGER.debug("Optional query %s failed: %s", command, err)
        return {}


def probe(path, baud):
    """Verify QPI and QPIGS at the selected rate. Auto scans only this port."""
    errors = []
    for rate in BAUD_RATES if baud == 0 else (baud,):
        try:
            with open_port(path, rate) as port:
                protocol = query(port, "QPI")
                if protocol not in ("PI30", "PI31"):
                    raise ProtocolError(f"Unexpected protocol {protocol}")
                query(port, "QPIGS")
                info = {"protocol": protocol, "baud": rate}
                info.update(optional(port, "QID", lambda p: {"serial": p}))
                info.update(optional(port, "QVFW", lambda p: {"firmware": p.split(":", 1)[1]}))
                return info
        except (ConnectionError, ProtocolError) as err:
            errors.append(f"{rate}: {err}")
    raise ConnectionError("; ".join(errors))


class InverterClient:
    """One exclusive port session per polling batch; reconnect next update."""

    def __init__(self, path, baud):
        self.path = path
        self.baud = baud
        self._lock = Lock()
        self._rating = {}
        self._rating_time = -float("inf")
        self._extra_due = {command: 0.0 for command in EXTRA_COMMANDS}
        self._extra_values = {}
        self._extra_results = {}
        self._extra_cursor = 0

    def probe_connection(self, path, baud):
        """Test a prospective connection without racing the current poll."""
        with self._lock:
            return probe(path, baud)

    def _read_extra(self, port):
        """Run at most one supplementary query per cycle, with round-robin fairness."""
        now = time.monotonic()
        for offset in range(len(EXTRA_COMMANDS)):
            index = (self._extra_cursor + offset) % len(EXTRA_COMMANDS)
            command = EXTRA_COMMANDS[index]
            if now < self._extra_due[command]:
                continue
            self._extra_cursor = (index + 1) % len(EXTRA_COMMANDS)
            try:
                payload = query(port, command, timeout=1.2)
                values = parse_extra(command, payload)
            except UnsupportedCommand:
                self._extra_due[command] = float("inf")  # Explicit NAK: retry only on reload.
                self._extra_values.pop(command, None)
                self._extra_results[command] = {"status": "unsupported (NAK)"}
            except ProtocolError as err:
                self._extra_due[command] = time.monotonic() + 300
                self._extra_values.pop(command, None)
                self._extra_results[command] = {"status": "no valid reply", "detail": str(err)}
            else:
                self._extra_values[command] = values
                self._extra_results[command] = {"status": "ok", "response": payload}
                delay = 30 if command in ("Q1", "QPIWS") else 300
                self._extra_due[command] = time.monotonic() + delay
            break

    def read(self):
        with self._lock, open_port(self.path, self.baud) as port:
            data = parse_status(query(port, "QPIGS"))
            data.update(optional(port, "QMOD", parse_mode))
            now = time.monotonic()
            if now - self._rating_time >= 60:
                self._rating = optional(port, "QPIRI", parse_rating)
                self._rating_time = now
            else:
                self._read_extra(port)
            data.update(self._rating)
            for values in self._extra_values.values():
                data.update(values)
            data["extra_queries"] = {command: dict(result) for command, result in self._extra_results.items()}
            return data
