"""List USB serial ports without opening or probing them."""
from collections import Counter
import glob
import os
import re


def valid_path(path):
    return bool(re.fullmatch(
        r"/dev/(?:tty(?:USB|ACM|S|AMA|THS)[0-9]+|serial/by-(?:id|path)/[^/]+)", path
    ))


def port_choices(current=None):
    """Keep direct tty names AND aliases; identical CH340s collide on by-id."""
    from serial.tools import list_ports

    devices = {
        p.device: p for p in list_ports.comports()
        if re.fullmatch(r"/dev/tty(?:USB|ACM)[0-9]+", p.device)
    }
    raw_paths = set(devices)
    raw_paths.update(glob.glob("/dev/ttyUSB[0-9]*"))
    raw_paths.update(glob.glob("/dev/ttyACM[0-9]*"))
    physical_paths = sorted(glob.glob("/dev/serial/by-path/*"))
    id_paths = sorted(glob.glob("/dev/serial/by-id/*"))
    signatures = Counter(
        (p.vid, p.pid, p.serial_number)
        for p in devices.values() if p.vid is not None and p.pid is not None
    )
    result = []

    def append(path):
        if any(option["value"] == path for option in result):
            return
        canonical = os.path.realpath(path)
        metadata = devices.get(canonical)
        parts = []
        if metadata:
            if metadata.vid is not None and metadata.pid is not None:
                parts.append(f"{metadata.vid:04x}:{metadata.pid:04x}")
            if metadata.description not in (None, "", "n/a"):
                parts.append(metadata.description)
            if metadata.location:
                parts.append(f"USB {metadata.location}")
        if path != canonical:
            parts.insert(0, f"→ {canonical}")
        if path.startswith("/dev/serial/by-id/") and metadata and signatures[
            (metadata.vid, metadata.pid, metadata.serial_number)
        ] > 1:
            parts.append("duplicate USB ID; prefer by-path")
        label = path + (f"  ({'; '.join(parts)})" if parts else "")
        result.append({"value": path, "label": label})

    for path in physical_paths + sorted(raw_paths) + id_paths:
        append(path)
    if current and not any(o["value"] == current for o in result):
        result.append({"value": current, "label": f"{current} (saved / not detected)"})
    return result


def single_physical_default(choices):
    """Never preselect one adapter if multiple physical serial ports exist."""
    if not choices:
        return None
    if len({os.path.realpath(o["value"]) for o in choices}) != 1:
        return None
    return choices[0]["value"]
