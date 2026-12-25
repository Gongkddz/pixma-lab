"""Windows usbprint read-only probes for Canon service mode.

`probe` sends only the standard class IOCTL IOCTL_USBPRINT_GET_1284_ID.
`vendor-read` sends only the verified read-only vendor GET 0x8a request.
No vendor SET command and no printer configuration write exists in this module.
"""

from __future__ import annotations

import ctypes
import re
import sys
from dataclasses import dataclass
from typing import Any
from uuid import UUID

GUID_DEVINTERFACE_USBPRINT = UUID("28d78fad-5a12-11d1-ae5b-0000f803a8c2")
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x01
FILE_SHARE_WRITE = 0x02
OPEN_EXISTING = 3
ERROR_NO_MORE_ITEMS = 259
IOCTL_USBPRINT_GET_1284_ID = 0x220034
IOCTL_USBPRINT_VENDOR_GET_COMMAND = 0x22003C
VENDOR_GET_8A_REQUEST = b"\x8a\x00\x00"

CANON_VID = "04A9"
MP288_NORMAL_PID = "1746"
MP288_SERVICE_PID = "12FE"

_PATH_RE = re.compile(
    r"vid_([0-9a-f]{4})&pid_([0-9a-f]{4})(?:&mi_[0-9a-f]{2})?#([^#]+)#",
    re.IGNORECASE,
)


def _require_windows() -> None:
    if sys.platform != "win32":
        raise OSError("Windows usbprint probe is only available on Windows.")


@dataclass(frozen=True)
class UsbprintInterface:
    path: str
    vid: str
    pid: str
    instance_suffix: str

    @property
    def vid_pid(self) -> str:
        return f"{self.vid}:{self.pid}"

    @property
    def is_mp288_service_mode(self) -> bool:
        return self.vid == CANON_VID and self.pid == MP288_SERVICE_PID

    @property
    def is_mp288_normal_mode(self) -> bool:
        return self.vid == CANON_VID and self.pid == MP288_NORMAL_PID

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "vid": self.vid,
            "pid": self.pid,
            "vid_pid": self.vid_pid,
            "instance_suffix": self.instance_suffix,
            "is_mp288_service_mode": self.is_mp288_service_mode,
        }


def parse_usbprint_path(path: str) -> UsbprintInterface | None:
    match = _PATH_RE.search(path)
    if not match:
        return None
    vid, pid, suffix = match.groups()
    return UsbprintInterface(path=path, vid=vid.upper(), pid=pid.upper(), instance_suffix=suffix)


def _setupapi_types():
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("InterfaceClassGuid", GUID),
            ("Flags", wintypes.DWORD),
            ("Reserved", ctypes.c_void_p),
        ]

    return GUID, SP_DEVICE_INTERFACE_DATA


def _guid_from_uuid(value: UUID, guid_type):
    raw = value.bytes_le
    guid = guid_type()
    guid.Data1 = int.from_bytes(raw[0:4], "little")
    guid.Data2 = int.from_bytes(raw[4:6], "little")
    guid.Data3 = int.from_bytes(raw[6:8], "little")
    guid.Data4[:] = raw[8:16]
    return guid


def find_usbprint_interfaces() -> list[UsbprintInterface]:
    """Enumerate present usbprint device interfaces (SetupAPI, read-only)."""
    _require_windows()
    from ctypes import wintypes

    GUID, SP_DEVICE_INTERFACE_DATA = _setupapi_types()
    setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.POINTER(GUID),
        wintypes.LPCWSTR,
        wintypes.HWND,
        wintypes.DWORD,
    ]
    setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.POINTER(GUID),
        wintypes.DWORD,
        ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ]
    setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
    setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
    setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
    setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

    guid = _guid_from_uuid(GUID_DEVINTERFACE_USBPRINT, GUID)
    info_set = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    invalid = ctypes.c_void_p(-1).value
    if info_set in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())

    interfaces: list[UsbprintInterface] = []
    try:
        index = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = ctypes.sizeof(data)
            ctypes.set_last_error(0)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                info_set, None, ctypes.byref(guid), index, ctypes.byref(data)
            ):
                error = ctypes.get_last_error()
                if error == ERROR_NO_MORE_ITEMS:
                    break
                raise ctypes.WinError(error)
            index += 1
            required = wintypes.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                info_set, ctypes.byref(data), None, 0, ctypes.byref(required), None
            )
            if not required.value:
                continue
            detail = ctypes.create_string_buffer(required.value)
            ctypes.c_uint32.from_buffer(detail).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                info_set, ctypes.byref(data), detail, required.value, ctypes.byref(required), None
            ):
                continue
            path = ctypes.wstring_at(ctypes.addressof(detail) + 4)
            parsed = parse_usbprint_path(path)
            if parsed is not None:
                interfaces.append(parsed)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info_set)
    return interfaces


@dataclass(frozen=True)
class ServiceId:
    raw: bytes
    prefix: bytes
    text: str
    fields: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_length": len(self.raw),
            "prefix_hex": self.prefix.hex(),
            "raw_hex": self.raw.hex(),
            "text": self.text,
            "fields": self.fields,
        }


def parse_ieee1284_id(raw: bytes) -> ServiceId:
    """Parse Canon's GET_1284_ID response, preserving an observed prefix.

    MP288 service mode returned two leading bytes (a7 a7) followed by the ASCII
    1284 identifier. The prefix is preserved verbatim rather than guessed away.
    """
    starts = [pos for marker in (b"MFG:", b"MANUFACTURER:") if (pos := raw.find(marker)) >= 0]
    if not starts:
        raise ValueError("IEEE-1284 device ID marker not found")
    start = min(starts)
    prefix = raw[:start]
    payload = raw[start:].split(b"\x00", 1)[0]
    text = payload.decode("ascii", errors="replace").strip()
    fields: dict[str, str] = {}
    for item in text.split(";"):
        if ":" in item:
            key, value = item.split(":", 1)
            fields[key.strip()] = value.strip()
    return ServiceId(raw=raw, prefix=prefix, text=text, fields=fields)


def read_ieee1284_id(path: str) -> bytes:
    """Send only IOCTL_USBPRINT_GET_1284_ID to an already-open usbprint path.

    Caller must pass a verified service-mode interface. Requires no administrator
    rights on the tested MP288.
    """
    _require_windows()
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    kernel32.DeviceIoControl.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.CreateFileW(
        path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        output = ctypes.create_string_buffer(4096)
        returned = wintypes.DWORD()
        ok = kernel32.DeviceIoControl(
            handle,
            IOCTL_USBPRINT_GET_1284_ID,
            None,
            0,
            output,
            len(output),
            ctypes.byref(returned),
            None,
        )
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        return output.raw[: returned.value]
    finally:
        kernel32.CloseHandle(handle)


def read_vendor_get_8a(path: str) -> bytes:
    """Send only the verified read-only vendor GET 0x8a request.

    The request is exactly three bytes (0x8a, wValue=0x0000); no SET payload is
    ever sent. Caller must pass a verified service-mode interface. The response
    is raw/opaque and has no assigned semantics in this project.
    """
    _require_windows()
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    kernel32.DeviceIoControl.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    handle = kernel32.CreateFileW(
        path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        request = ctypes.create_string_buffer(VENDOR_GET_8A_REQUEST)
        output = ctypes.create_string_buffer(256)
        returned = wintypes.DWORD()
        ok = kernel32.DeviceIoControl(
            handle,
            IOCTL_USBPRINT_VENDOR_GET_COMMAND,
            request,
            len(VENDOR_GET_8A_REQUEST),
            output,
            len(output),
            ctypes.byref(returned),
            None,
        )
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())
        return output.raw[: returned.value]
    finally:
        kernel32.CloseHandle(handle)
