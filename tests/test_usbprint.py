from __future__ import annotations

import pytest

from pixma_lab.windows_usbprint import parse_ieee1284_id, parse_usbprint_path


def test_parse_service_mode_interface_path() -> None:
    parsed = parse_usbprint_path(
        r"\\?\usb#vid_04a9&pid_12fe#0123abcd#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}"
    )
    assert parsed is not None
    assert parsed.vid_pid == "04A9:12FE"
    assert parsed.instance_suffix.lower() == "0123abcd"
    assert parsed.is_mp288_service_mode is True
    assert parsed.is_mp288_normal_mode is False


def test_parse_normal_mode_interface_path_is_not_service() -> None:
    parsed = parse_usbprint_path(
        r"\\?\usb#vid_04a9&pid_1746&mi_01#7&1234&0&0001#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}"
    )
    assert parsed is not None
    assert parsed.pid == "1746"
    assert parsed.is_mp288_normal_mode is True
    assert parsed.is_mp288_service_mode is False


def test_parse_ieee1284_response_with_observed_prefix() -> None:
    text = (
        "MFG:Canon;CMD:BJL,BJRaster3,BSCCe,IVEC,IVECPLI;SOJ:TXT01;MDL:Device;"
        "CLS:PRINTER;DES:Canon Device;VER:1.050;STA:10;FSI:00;HRI:CHN;"
        "MSI:DAT,E1,HASF;PDR:7;PSE:DEMO1234;"
    )
    raw = b"\xa7\xa7" + text.encode("ascii")
    parsed = parse_ieee1284_id(raw)
    assert parsed.prefix == b"\xa7\xa7"
    assert parsed.raw == raw
    assert parsed.fields["MFG"] == "Canon"
    assert parsed.fields["MDL"] == "Device"
    assert parsed.fields["DES"] == "Canon Device"
    assert parsed.fields["VER"] == "1.050"
    assert parsed.fields["STA"] == "10"
    assert parsed.fields["PDR"] == "7"
    assert parsed.to_dict()["raw_length"] == len(raw)


def test_parse_ieee1284_stops_at_nul_and_accepts_manufacturer_marker() -> None:
    parsed = parse_ieee1284_id(b"MANUFACTURER:Canon;MDL:Demo;\x00garbage")
    assert parsed.prefix == b""
    assert parsed.text == "MANUFACTURER:Canon;MDL:Demo;"
    assert parsed.fields["MDL"] == "Demo"


def test_parse_ieee1284_rejects_unexpected_payload() -> None:
    with pytest.raises(ValueError, match="marker"):
        parse_ieee1284_id(b"\x00\x01not a device id")


def test_parse_usbprint_path_rejects_unrelated_path() -> None:
    assert parse_usbprint_path(r"\\?\USB\VID_04A9&PID_1746") is None
