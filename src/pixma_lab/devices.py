"""Read-only Canon USB device enumeration.

This module never opens the printer for I/O and never sends a command to it.
Mode labels are inferences from known USB IDs, not a protocol handshake.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CANON_VID = "04A9"

# Publicly observed in this project on Windows, 2026-12-26.
KNOWN_WINDOWS_IDS: dict[tuple[str, str], tuple[str, str]] = {
    ("04A9", "1746"): ("normal", "Canon PIXMA MP280 series (MP287/MP288 family, normal mode)"),
    # Observed live on 2026-12-26 when the P10-fault MP288 was put in service mode.
    ("04A9", "12FE"): ("service", "Canon service mode (MP288 observed; single usbprint interface)"),
}

_USB_INSTANCE_RE = re.compile(
    r"^USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})(?:&MI_(\d{2}))?\\",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DeviceInfo:
    friendly_name: str
    instance_id: str
    vid: str
    pid: str
    interface: int | None
    mode: str
    family: str

    @property
    def vid_pid(self) -> str:
        return f"{self.vid}:{self.pid}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "friendly_name": self.friendly_name,
            "instance_id": self.instance_id,
            "vid": self.vid,
            "pid": self.pid,
            "vid_pid": self.vid_pid,
            "interface": self.interface,
            "mode": self.mode,
            "family": self.family,
            "mode_note": "inferred from USB ID; no service-mode handshake was performed",
        }


def parse_windows_instance(instance_id: str, friendly_name: str = "") -> DeviceInfo | None:
    """Parse a Windows USB instance ID; return None for non-USB/composite-parent entries."""
    match = _USB_INSTANCE_RE.match(instance_id.strip())
    if not match:
        return None
    vid, pid, interface_text = match.groups()
    vid = vid.upper()
    pid = pid.upper()
    interface = int(interface_text) if interface_text is not None else None
    mode, family = KNOWN_WINDOWS_IDS.get((vid, pid), ("unknown", "unclassified Canon USB device"))
    clean_name = " ".join((friendly_name or "Canon USB device").split())
    return DeviceInfo(
        friendly_name=clean_name,
        instance_id=instance_id,
        vid=vid,
        pid=pid,
        interface=interface,
        mode=mode,
        family=family,
    )


def _enumerate_linux() -> list[tuple[str, str]]:
    root = Path("/sys/bus/usb/devices")
    found: list[tuple[str, str]] = []
    if not root.is_dir():
        return found
    for entry in sorted(root.iterdir()):
        vid_file = entry / "idVendor"
        pid_file = entry / "idProduct"
        if not vid_file.is_file() or not pid_file.is_file():
            continue
        try:
            vid = vid_file.read_text(encoding="ascii").strip().upper()
            pid = pid_file.read_text(encoding="ascii").strip().upper()
        except OSError:
            continue
        if vid != CANON_VID:
            continue
        name = ""
        for attr in ("product", "manufacturer"):
            candidate = entry / attr
            if candidate.is_file():
                try:
                    name = candidate.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    name = ""
            if name:
                break
        found.append((f"USB\\VID_{vid}&PID_{pid}\\{entry.name}", name or "Canon USB device"))
    return found


def enumerate_canon_devices() -> list[DeviceInfo]:
    """Return present Canon USB devices. Strictly read-only and best-effort."""
    if sys.platform == "win32":
        from ._windows_usb import enumerate_windows_usb

        raw = enumerate_windows_usb()
    elif sys.platform.startswith("linux"):
        raw = _enumerate_linux()
    else:
        return []

    devices: list[DeviceInfo] = []
    seen: set[str] = set()
    for instance_id, friendly_name in raw:
        parsed = parse_windows_instance(instance_id, friendly_name)
        if parsed is None or parsed.vid != CANON_VID:
            continue
        key = parsed.instance_id.upper()
        if key in seen:
            continue
        seen.add(key)
        devices.append(parsed)
    devices.sort(key=lambda d: (d.vid, d.pid, -1 if d.interface is None else d.interface, d.instance_id))
    return devices
