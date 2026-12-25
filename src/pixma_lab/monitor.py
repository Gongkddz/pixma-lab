"""Read-only polling of Canon USB nodes for service-mode re-enumeration."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .devices import DeviceInfo, enumerate_canon_devices


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _sort_key(device: DeviceInfo) -> tuple[str, str, int, str]:
    return (device.vid, device.pid, -1 if device.interface is None else device.interface, device.instance_id)


@dataclass(frozen=True)
class WatchEvent:
    time: str
    kind: str
    devices: tuple[DeviceInfo, ...]
    added: tuple[DeviceInfo, ...] = ()
    removed: tuple[DeviceInfo, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "ts": self.time,
            "event": self.kind,
            "added": [device.to_dict() for device in self.added],
            "removed": [device.to_dict() for device in self.removed],
            "devices": [device.to_dict() for device in self.devices],
        }


def watch_events(
    enumerator: Callable[[], list[DeviceInfo]] = enumerate_canon_devices,
    *,
    interval: float = 0.5,
    polls: int = 0,
) -> Iterator[WatchEvent]:
    """Yield an initial snapshot, then one event per changed USB node set.

    ``polls=0`` means poll until the caller stops iterating (for example Ctrl+C).
    Only enumerates devices; never opens them for I/O or sends a printer command.
    """
    if interval < 0:
        raise ValueError("interval must be >= 0")
    if polls < 0:
        raise ValueError("polls must be >= 0")
    previous: dict[str, DeviceInfo] = {}
    count = 0
    while True:
        current_list = enumerator()
        current = {device.instance_id: device for device in current_list}
        added = tuple(sorted((d for key, d in current.items() if key not in previous), key=_sort_key))
        removed = tuple(sorted((d for key, d in previous.items() if key not in current), key=_sort_key))
        if count == 0:
            yield WatchEvent(
                time=_now(),
                kind="snapshot",
                devices=tuple(sorted(current.values(), key=_sort_key)),
            )
        elif added or removed:
            yield WatchEvent(
                time=_now(),
                kind="update",
                devices=tuple(sorted(current.values(), key=_sort_key)),
                added=added,
                removed=removed,
            )
        previous = current
        count += 1
        if polls and count >= polls:
            break
        if interval:
            time.sleep(interval)
