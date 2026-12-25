from __future__ import annotations

from pixma_lab import devices
from pixma_lab.devices import DeviceInfo, enumerate_canon_devices, parse_windows_instance


def test_known_mp288_family_interface() -> None:
    parsed = parse_windows_instance(
        "USB\\VID_04A9&PID_1746&MI_01\\6&66F63D8&1&0001",
        "Canon MP280 series",
    )
    assert parsed is not None
    assert parsed.vid_pid == "04A9:1746"
    assert parsed.interface == 1
    assert parsed.mode == "normal"
    assert "MP280" in parsed.family
    assert parsed.to_dict()["mode_note"]


def test_unknown_canon_pid_is_not_marked_service() -> None:
    parsed = parse_windows_instance("USB\\VID_04A9&PID_9999\\serial", "Canon mystery")
    assert parsed is not None
    assert parsed.mode == "unknown"
    assert parsed.interface is None


def test_observed_mp288_service_mode_pid_is_recognized() -> None:
    parsed = parse_windows_instance("USB\\VID_04A9&PID_12FE\\A160BC", "Canon Device")
    assert parsed is not None
    assert parsed.vid_pid == "04A9:12FE"
    assert parsed.mode == "service"
    assert parsed.interface is None


def test_non_usb_or_malformed_instances_are_ignored() -> None:
    assert parse_windows_instance("USBPRINT\\CANONMP280_SERIES\\USB005") is None
    assert parse_windows_instance("USB\\VID_04A9&PID_1746&MI_1\\oops") is None
    assert parse_windows_instance("HID\\VID_04A9&PID_1746\\x") is None


def test_linux_style_instance_with_serial_is_supported() -> None:
    parsed = parse_windows_instance("USB\\VID_04A9&PID_1746\\1-1", "Canon MP280 series")
    assert parsed is not None
    assert parsed.vid_pid == "04A9:1746"


def test_enumeration_filters_canon_and_keeps_duplicate_models(monkeypatch) -> None:
    raw = [
        ("USB\\VID_04A9&PID_1746&MI_01\\printer-A", "Canon MP280 A"),
        ("USB\\VID_04A9&PID_1746&MI_01\\printer-B", "Canon MP280 B"),
        ("USB\\VID_1234&PID_5678\\other", "Not Canon"),
    ]
    monkeypatch.setattr(devices.sys, "platform", "linux")
    monkeypatch.setattr(devices, "_enumerate_linux", lambda: raw)
    result = enumerate_canon_devices()
    assert len(result) == 2
    assert all(isinstance(item, DeviceInfo) for item in result)
    assert {item.friendly_name for item in result} == {"Canon MP280 A", "Canon MP280 B"}
