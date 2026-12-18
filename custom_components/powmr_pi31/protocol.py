"""Read-only Voltronic PI31 framing and PowMr response decoding."""
from binascii import crc_hqx
import math
import re

READ_COMMANDS = frozenset(("QPI", "QID", "QVFW", "QVFW2", "QPIGS", "QMOD", "QPIRI"))


class ProtocolError(Exception):
    """Invalid, missing or unexpected inverter response."""


class UnsupportedCommand(ProtocolError):
    """The inverter sent a verified NAK."""


def crc_bytes(payload: bytes) -> bytes:
    crc = crc_hqx(payload, 0)
    return bytes(b + 1 if b in (0x28, 0x0D, 0x0A) else b
                 for b in crc.to_bytes(2, "big"))


def request(command: str) -> bytes:
    if command not in READ_COMMANDS:
        raise ValueError("Only supported read-only query commands are allowed")
    payload = command.encode("ascii")
    return payload + crc_bytes(payload) + b"\r"


def decode(frame: bytes) -> str:
    if len(frame) < 5 or frame[:1] != b"(" or frame[-1:] != b"\r":
        raise ProtocolError("Invalid PI31 frame")
    payload = frame[:-3]
    if crc_bytes(payload) != frame[-3:-1]:
        raise ProtocolError("CRC mismatch")
    try:
        value = payload[1:].decode("ascii")
    except UnicodeDecodeError as err:
        raise ProtocolError("Non-ASCII payload") from err
    if not value or any(not 32 <= ord(c) <= 126 for c in value):
        raise ProtocolError("Invalid response payload")
    if value == "NAK":
        raise UnsupportedCommand("NAK")
    return value


FIELDS = (
    "grid_voltage", "grid_frequency", "output_voltage", "output_frequency",
    "output_apparent_power", "output_active_power", "output_load",
    "bus_voltage", "battery_voltage", "battery_charge_current", "battery_soc",
    "inverter_temperature", "pv_current", "pv_voltage", "scc_battery_voltage",
    "battery_discharge_current",
)
RATING_FIELDS = (
    "rated_grid_voltage", "rated_grid_current", "rated_output_voltage",
    "rated_output_frequency", "rated_output_current", "rated_output_apparent_power",
    "rated_output_active_power", "rated_battery_voltage", "battery_recharge_voltage",
    "battery_cutoff_voltage", "battery_bulk_voltage", "battery_float_voltage",
    "battery_type_code", "max_ac_charge_current", "max_total_charge_current",
    "input_range_code", "output_priority_code", "charger_priority_code",
)


def number(value: str) -> float | int:
    try:
        x = float(value)
    except ValueError as err:
        raise ProtocolError("Invalid numeric field") from err
    if not math.isfinite(x):
        raise ProtocolError("Non-finite numeric field")
    return x if "." in value or not x.is_integer() else int(x)


def parse_status(payload: str) -> dict:
    p = payload.split()
    if len(p) < 17 or not re.fullmatch(r"[01]{8}", p[16]):
        raise ProtocolError("Unexpected QPIGS layout")
    data = dict(zip(FIELDS, map(number, p[:16])))
    if not 0 <= data["battery_soc"] <= 100 or not 0 <= data["output_load"] <= 200:
        raise ProtocolError("Unexpected percentage in QPIGS")
    if any(data[k] < 0 for k in FIELDS if k != "inverter_temperature"):
        raise ProtocolError("Negative unsigned measurement")
    flags = p[16]
    data.update(
        status_flags=flags,
        load_on=flags[3] == "1",
        charging=flags[5] == "1",
        pv_charging=flags[6] == "1",
        ac_charging=flags[7] == "1",
        battery_current=round(data["battery_charge_current"] - data["battery_discharge_current"], 2),
        raw_qpigs=payload,
    )
    data["battery_power"] = round(data["battery_voltage"] * data["battery_current"], 1)
    if len(p) >= 20:
        data["pv_power"] = number(p[19])
    if len(p) >= 21 and re.fullmatch(r"[01]{3}", p[20]):
        data["extra_status_flags"] = p[20]
        data["float_charging"] = p[20][0] == "1"
    return data


def parse_rating(payload: str) -> dict:
    p = payload.split()
    if len(p) < len(RATING_FIELDS):
        raise ProtocolError("Unexpected QPIRI layout")
    data = dict(zip(RATING_FIELDS, map(number, p[:len(RATING_FIELDS)])))
    data["raw_qpiri"] = payload
    return data


MODES = {
    "P": "Power on", "S": "Standby", "L": "Line", "B": "Battery",
    "F": "Fault", "H": "Power saving", "D": "Shutdown", "Y": "Bypass",
}


def parse_mode(payload: str) -> dict:
    if not re.fullmatch(r"[A-Z]", payload):
        raise ProtocolError("Unexpected QMOD response")
    return {"mode_code": payload, "mode": MODES.get(payload, payload),
            "battery_mode": payload == "B", "line_mode": payload == "L"}


def validate(command: str, payload: str) -> None:
    """Reject unrelated valid-CRC frames (e.g. a delayed prior response)."""
    if command == "QPIGS":
        parse_status(payload)
    elif command == "QPIRI":
        parse_rating(payload)
    elif command == "QMOD":
        parse_mode(payload)
    elif command == "QPI" and not re.fullmatch(r"PI[0-9]+", payload):
        raise ProtocolError("Unexpected protocol ID")
    elif command == "QID" and not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", payload):
        raise ProtocolError("Unexpected device serial")
    elif command == "QVFW" and not re.fullmatch(r"VERFW:[A-Za-z0-9. _-]+", payload):
        raise ProtocolError("Unexpected firmware response")
    elif command == "QVFW2" and not re.fullmatch(r"VERFW2:[A-Za-z0-9. _-]+", payload):
        raise ProtocolError("Unexpected secondary firmware response")
