"""Minimal read-only USB enumeration through SetupAPI (no third-party packages)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

DIGCF_PRESENT = 0x00000002
DIGCF_ALLCLASSES = 0x00000004
ERROR_NO_MORE_ITEMS = 259
SPDRP_DEVICEDESC = 0x00000000
SPDRP_FRIENDLYNAME = 0x0000000C


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("ClassGuid", _GUID),
        ("DevInst", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


def _registry_property(
    setupapi: ctypes.WinDLL,
    info_set: int,
    dev_info: _SP_DEVINFO_DATA,
    prop: int,
    buffer: ctypes.Array[ctypes.c_wchar],
) -> str:
    prop_type = wintypes.DWORD()
    required = wintypes.DWORD()
    ok = setupapi.SetupDiGetDeviceRegistryPropertyW(
        info_set,
        ctypes.byref(dev_info),
        prop,
        ctypes.byref(prop_type),
        ctypes.cast(buffer, ctypes.c_void_p),
        ctypes.sizeof(buffer),
        ctypes.byref(required),
    )
    if not ok:
        return ""
    return str(buffer.value or "").strip()


def enumerate_windows_usb() -> list[tuple[str, str]]:
    """Enumerate present USB device interfaces, returning (instance_id, friendly_name)."""
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        # The structures are naturally aligned by ctypes, but this project only ships x64.
        raise OSError("Pixma Lab currently supports 64-bit Windows only.")

    setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.c_void_p,
        wintypes.LPCWSTR,
        wintypes.HWND,
        wintypes.DWORD,
    ]
    setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    setupapi.SetupDiEnumDeviceInfo.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(_SP_DEVINFO_DATA),
    ]
    setupapi.SetupDiEnumDeviceInfo.restype = wintypes.BOOL
    setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SP_DEVINFO_DATA),
        wintypes.LPWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    setupapi.SetupDiGetDeviceInstanceIdW.restype = wintypes.BOOL
    setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SP_DEVINFO_DATA),
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    setupapi.SetupDiGetDeviceRegistryPropertyW.restype = wintypes.BOOL
    setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
    setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL

    info_set = setupapi.SetupDiGetClassDevsW(
        None, None, None, DIGCF_PRESENT | DIGCF_ALLCLASSES
    )
    invalid = ctypes.c_void_p(-1).value
    if info_set in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())

    results: list[tuple[str, str]] = []
    try:
        index = 0
        while True:
            dev_info = _SP_DEVINFO_DATA()
            dev_info.cbSize = ctypes.sizeof(_SP_DEVINFO_DATA)
            ctypes.set_last_error(0)
            if not setupapi.SetupDiEnumDeviceInfo(info_set, index, ctypes.byref(dev_info)):
                error = ctypes.get_last_error()
                if error == ERROR_NO_MORE_ITEMS:
                    break
                raise ctypes.WinError(error)
            index += 1

            instance_buffer = ctypes.create_unicode_buffer(1024)
            required = wintypes.DWORD()
            if not setupapi.SetupDiGetDeviceInstanceIdW(
                info_set,
                ctypes.byref(dev_info),
                instance_buffer,
                len(instance_buffer),
                ctypes.byref(required),
            ):
                continue
            instance_id = str(instance_buffer.value or "")
            if not instance_id.upper().startswith("USB\\VID_"):
                continue

            name_buffer = ctypes.create_unicode_buffer(512)
            friendly = _registry_property(
                setupapi, info_set, dev_info, SPDRP_FRIENDLYNAME, name_buffer
            )
            if not friendly:
                desc_buffer = ctypes.create_unicode_buffer(512)
                friendly = _registry_property(
                    setupapi, info_set, dev_info, SPDRP_DEVICEDESC, desc_buffer
                )
            results.append((instance_id, friendly))
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info_set)
    return results
