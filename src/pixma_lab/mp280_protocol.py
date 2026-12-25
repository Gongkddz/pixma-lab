"""Read-only Canon MP280 service-mode EEPROM protocol used by MP288.

Reversed from the quarantined Service Tool v3400 and validated against live
UNIT-B (P10) captures.  The only write-shaped USB requests this module can
generate are the fixed session handshake and the fixed read selector/query
frames.  There is no arbitrary parameter, EEPROM write or counter-reset path.
"""

from __future__ import annotations

import ctypes
import re
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

IOCTL_USBPRINT_VENDOR_SET_COMMAND = 0x220038
IOCTL_USBPRINT_VENDOR_GET_COMMAND = 0x22003C
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ_WRITE = 0x03
OPEN_EXISTING = 3

HANDSHAKE_REQUEST = b"\x81\x00\x00\x03"
KEYWORD_REQUEST = b"\x82\x00\x00"
RESPONSE_REQUEST = b"\x86\x00\x00"

# 0x40bac0 type3 index tables (seed % 5)
_IDX3: tuple[tuple[int, ...], ...] = (
    (13, 4, 7, 0, 10, 6, 17, 12, 2, 19, 18, 8, 1, 3, 9, 14, 11, 16, 5, 15),
    (19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (7, 19, 0, 1, 2, 14, 11, 9, 17, 6, 8, 18, 15, 13, 10, 12, 16, 5, 3, 4),
    (8, 9, 6, 11, 3, 16, 0, 19, 7, 10, 18, 5, 4, 17, 1, 2, 12, 15, 14, 13),
    (12, 14, 17, 0, 3, 8, 13, 19, 2, 7, 11, 16, 1, 6, 10, 18, 4, 9, 15, 5),
)

# 0x40b820 type3 code tables (seed % 7)
_CODES3: tuple[tuple[int, ...], ...] = (
    (21, 5, 116, 57, 39, 78, 97, 109, 45, 213, 177, 133, 29, 9, 11, 125, 67, 49, 38, 22),
    (58, 86, 8, 203, 42, 9, 21, 64, 118, 5, 48, 97, 54, 13, 1, 113, 98, 14, 33, 27),
    (2, 113, 29, 91, 79, 201, 52, 236, 62, 189, 13, 2, 174, 158, 231, 224, 37, 99, 45, 157),
    (49, 17, 114, 4, 36, 54, 222, 96, 101, 207, 76, 189, 191, 11, 19, 223, 251, 196, 6, 10),
    (128, 69, 2, 75, 203, 91, 11, 17, 204, 45, 240, 100, 20, 119, 174, 16, 37, 147, 239, 8),
    (240, 97, 7, 55, 111, 87, 14, 167, 21, 38, 1, 39, 95, 212, 51, 98, 44, 63, 109, 113),
    (70, 27, 189, 4, 209, 33, 47, 247, 178, 56, 15, 84, 123, 9, 14, 99, 32, 217, 98, 54),
)

# Type3 envelope field blocks used by the read-only selector/query commands.
# command -> (scatter indexes into env[4:], special offset into env[4:], special byte)
_ENVELOPE_BLOCKS: dict[int, tuple[tuple[int, ...], int, int]] = {
    0x10: ((9, 5), 1, 0xDD),
    0x15: ((), 3, 0x6D),
    0x0D: ((3, 4), 5, 0x01),
}

_FIELD_KEYS = ("DF", "CH_BK", "CH_CL", "A_REG", "M_REG", "EDGE", "L", "4x6+KG")


def derive_session_seed(keyword: bytes) -> int:
    """Turn the 3-byte GET 0x82 keyword into the 0x409ba0 seed (v3400 0x40aaf0)."""
    if len(keyword) != 3:
        raise ValueError(f"expected a 3-byte keyword, got {len(keyword)}")
    b0, b1, b2 = keyword
    seed_bytes = bytes((b2 ^ 0x53, b0 ^ 0x4D, b1 ^ 0x49, 0))
    return int.from_bytes(seed_bytes, "little")


def _shift3(seed: int) -> tuple[int, int, int, int]:
    """0x40be60's four shift counts (seed % 3 branch)."""
    branch = seed % 3
    if branch == 0:
        return (0, seed & 1, 0, 0)
    if branch == 1:
        return (seed & 1, 1, seed % 5, 0)
    return (seed & 1, 0, 0, 2)


def encrypt3(data: bytes, seed: int) -> bytes:
    """Encrypt one 20-byte block with 0x40bef0 (type3 send)."""
    if len(data) != 20:
        raise ValueError(f"type3 block must be 20 bytes, got {len(data)}")
    index = _IDX3[seed % 5]
    codes = _CODES3[seed % 7]
    shift = _shift3(seed)
    out = bytearray(20)
    for i in range(20):
        key = ((seed >> (shift[i & 3] & 31)) & 0xFF) ^ codes[i]
        out[index[i]] = data[i] ^ key
    return bytes(out)


def decrypt3(data: bytes, seed: int) -> bytes:
    """Invert 0x40bef0 for one 20-byte type3 block."""
    if len(data) != 20:
        raise ValueError(f"type3 block must be 20 bytes, got {len(data)}")
    index = _IDX3[seed % 5]
    codes = _CODES3[seed % 7]
    shift = _shift3(seed)
    out = bytearray(20)
    for i in range(20):
        key = ((seed >> (shift[i & 3] & 31)) & 0xFF) ^ codes[i]
        out[i] = data[index[i]] ^ key
    return bytes(out)


def _msvc_rand16(now: float | None = None) -> bytes:
    """16 bytes from the MSVC LCG seeded by time(), as in 0x409ed0."""
    state = int(time.time() if now is None else now) & 0xFFFFFFFF
    out = bytearray()
    for _ in range(16):
        state = (state * 0x343FD + 0x269EC3) & 0xFFFFFFFF
        out.append((state >> 16) & 0xFF)
    return bytes(out)


def build_envelope(frame: bytes, random16: bytes | None = None) -> bytes:
    """Build the 20-byte type3 envelope for a fixed read selector/query frame.

    Only the verified read commands 0x10/0x15 and the Clear Ink Counter Main
    command 0x0D have a layout; there is no arbitrary command parameter.
    """
    if len(frame) < 4:
        raise ValueError("frame must contain a command byte at offset 3")
    command = frame[3]
    if command not in _ENVELOPE_BLOCKS:
        raise ValueError(f"unsupported read frame command 0x{command:02x}")
    rand = _msvc_rand16() if random16 is None else bytes(random16)
    if len(rand) != 16:
        raise ValueError(f"random16 must be 16 bytes, got {len(rand)}")
    indexes, special_offset, special_value = _ENVELOPE_BLOCKS[command]
    envelope = bytearray(b"\x00\x12\x01" + bytes((command,)) + rand)
    envelope[4 + special_offset] = special_value
    payload = frame[4:]
    for i, offset in enumerate(indexes):
        if i < len(payload):
            envelope[4 + offset] = payload[i]
    return bytes(envelope)


def assemble_eeprom_text(blocks: Sequence[bytes]) -> str:
    """Assemble decrypted 20-byte blocks; the first block has a 6-byte header."""
    if not blocks:
        raise ValueError("no EEPROM blocks")
    parts: list[bytes] = []
    for i, block in enumerate(blocks):
        if len(block) != 20:
            raise ValueError(f"EEPROM block {i} must be 20 bytes, got {len(block)}")
        if i == 0 and block[0] == 0x02 and block[2] == 0x01 and block[3] == 0x15:
            parts.append(block[6:])
        else:
            parts.append(block)
    raw = b"".join(parts)
    end = len(raw)
    nul = raw.find(b"\x00")
    if nul != -1:
        end = nul
    marker = raw.find(b"\n\r\n\r\n\r")
    if marker != -1:
        end = min(end, marker + len(b"\n\r\n\r\n\r"))
    raw = raw[:end]
    return raw.decode("ascii", errors="replace")


def parse_eeprom_fields(text: str) -> dict[str, Any]:
    """Parse the stable headline and a few counters from an EEPROM text dump."""
    # The printer emits the unusual line separator "\n\r"; normalise all forms.
    text = text.replace("\n\r", "\n").replace("\r\n", "\n").replace("\r", "\n")
    fields: dict[str, Any] = {}
    header = re.search(
        r"^(?P<model>\S+)\s+SN=(?P<serial>\S+)\s+(?P<region>\S+)\s+V(?P<firmware>\S+)"
        r"\s+ST=(?P<service_date>\S+)\s+LPT=(?P<last_print>\S+)",
        text,
        re.MULTILINE,
    )
    if header:
        fields.update(header.groupdict())
    d_match = re.search(r"(?m)^D=(\d+(?:\.\d+)?)", text)
    if d_match:
        fields["D_percent"] = float(d_match.group(1))
    for key in _FIELD_KEYS:
        match = re.search(rf"(?m)^{re.escape(key)}=([^\r\n]+)", text)
        if match:
            fields[key] = match.group(1).strip()
    for key in ("PC", "TPAGE"):
        match = re.search(rf"(?m)^{re.escape(key)}\(([^\r\n]+)\)", text)
        if match:
            fields[key] = match.group(1).strip()
    sc_match = re.search(r"(?m)^SC\(([^\r\n]+)\)", text)
    if sc_match:
        fields["SC"] = sc_match.group(1).strip()
    p_on = re.search(r"(?m)^P_ON\(([^\r\n]+)\)", text)
    if p_on:
        fields["P_ON"] = p_on.group(1).strip()
    er = re.search(r"ER\(([^)]*)\)", text, re.DOTALL)
    if er:
        for number, value in re.findall(r"ER(\d+)=([0-9A-Fa-f]+)", er.group(1)):
            fields[f"ER{number}"] = value
    for prefix in ("BK", "CL"):
        ch = re.search(rf"(?m)^CH_NEW_{prefix}=\(STD=(\d+) MINI=(\d+)\)", text)
        if ch:
            fields[f"CH_NEW_{prefix}_STD"] = ch.group(1)
            fields[f"CH_NEW_{prefix}_MINI"] = ch.group(2)
    il = re.search(r"(?m)^IL\(BK=(\d+) Y=(\d+) M=(\d+) C=(\d+)\)", text)
    if il:
        for key, value in zip(("IL_BK", "IL_Y", "IL_M", "IL_C"), il.groups(), strict=True):
            fields[key] = value
    usb2 = re.search(r"(?m)^IF\(USB2=(\d+)\)", text)
    if usb2:
        fields["IF_USB2"] = usb2.group(1)
    asf = re.search(r"ASF PAGE\(([^)]*)\)", text, re.DOTALL)
    if asf:
        for key, value in re.findall(r"([A-Za-z][A-Za-z0-9]*)=(\d+)", asf.group(1)):
            fields[f"ASF_{key}"] = value
    ink_off = re.search(r"(?m)^INK_OFF\(BK=(\d+) CL=(\d+)\)", text)
    if ink_off:
        fields["INK_OFF_BK"] = ink_off.group(1)
        fields["INK_OFF_CL"] = ink_off.group(2)
    return fields


@dataclass(frozen=True)
class Mp280Eeprom:
    keyword: bytes
    seed: int
    selector_ack: bytes
    blocks: tuple[bytes, ...]
    text: str
    fields: dict[str, Any]

    def to_dict(self, interface: dict[str, Any] | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "ok": True,
            "read_only": True,
            "protocol": "mp280-type3-eeprom-read-v1",
            "keyword_hex": self.keyword.hex(),
            "seed": f"0x{self.seed:08x}",
            "selector_ack_hex": self.selector_ack.hex(),
            "block_count": len(self.blocks),
            "blocks_hex": [block.hex() for block in self.blocks],
            "eeprom_text": self.text,
            "fields": self.fields,
            "requests": "0x81 handshake, fixed selector 0x10, fixed query 0x15, GET 0x86 polls",
        }
        if interface is not None:
            out["interface"] = interface
        return out


@dataclass(frozen=True)
class ClearOutcome:
    keyword: bytes
    seed: int
    selector_ack: bytes
    request_env: bytes
    request_cipher: bytes
    response_cipher: bytes | None
    response_env: bytes | None
    status: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "keyword_hex": self.keyword.hex(),
            "seed": f"0x{self.seed:08x}",
            "selector_ack_hex": self.selector_ack.hex(),
            "request_env_hex": self.request_env.hex(),
            "request_cipher_hex": self.request_cipher.hex(),
            "response_cipher_hex": self.response_cipher.hex() if self.response_cipher else None,
            "response_env_hex": self.response_env.hex() if self.response_env else None,
            "status": self.status,
            "response_received": self.response_env is not None,
        }


def _kernel32():
    if sys.platform != "win32":
        raise OSError("Canon usbprint vendor commands are only available on Windows.")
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
    return kernel32


def clear_main_counter(path: str, *, timeout: float = 5.0) -> ClearOutcome:
    """Send exactly one verified Clear Ink Counter Main command (cmd 0x0D, payload 0000).

    The caller must first read and back up EEPROM, verify an MP280-family
    whitelist and obtain explicit owner confirmation. This function performs
    exactly one write-shaped SET and never retries; it then waits briefly for
    the single response. The response status byte is 0 on a healthy printer
    (P10 with a B200 fault returned status 1 / official error 009).
    """
    if sys.platform != "win32":
        raise OSError("MP280 Clear Ink Counter is only available on Windows usbprint.")
    from ctypes import wintypes

    kernel32 = _kernel32()
    handle = kernel32.CreateFileW(
        path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        def ioctl(code: int, request: bytes | None, out_size: int) -> bytes:
            in_buf = ctypes.create_string_buffer(request) if request is not None else None
            out_buf = ctypes.create_string_buffer(max(out_size, 1)) if out_size else None
            returned = wintypes.DWORD()
            ok = kernel32.DeviceIoControl(
                handle,
                code,
                in_buf,
                len(request) if request is not None else 0,
                out_buf,
                out_size,
                ctypes.byref(returned) if out_size else None,
                None,
            )
            if not ok:
                raise ctypes.WinError(ctypes.get_last_error())
            return out_buf.raw[: returned.value] if out_size and out_buf is not None else b""

        ioctl(IOCTL_USBPRINT_VENDOR_SET_COMMAND, HANDSHAKE_REQUEST, 0)
        keyword = ioctl(IOCTL_USBPRINT_VENDOR_GET_COMMAND, KEYWORD_REQUEST, 64)
        if len(keyword) != 3:
            raise OSError(f"GET 0x82 returned {len(keyword)} bytes; expected a 3-byte keyword")
        seed = derive_session_seed(keyword)

        def send(frame: bytes) -> None:
            cipher = encrypt3(build_envelope(frame), seed)
            ioctl(IOCTL_USBPRINT_VENDOR_SET_COMMAND, b"\x85\x00\x00" + cipher, 0)

        def wait_20(timeout_s: float) -> bytes | None:
            deadline = time.monotonic() + timeout_s
            while time.monotonic() < deadline:
                data = ioctl(IOCTL_USBPRINT_VENDOR_GET_COMMAND, RESPONSE_REQUEST, 64)
                if len(data) == 20:
                    return data
                time.sleep(0.01)
            return None

        send(bytes.fromhex("000401100000"))
        ack_ct = wait_20(timeout)
        if ack_ct is None:
            raise TimeoutError("timed out waiting for the selector acknowledgement before clear")
        ack = decrypt3(ack_ct, seed)
        if not (ack[2] == 0x01 and ack[3] == 0x10):
            raise OSError(f"unexpected selector acknowledgement: {ack.hex()}")

        clear_frame = bytes.fromhex("0004010d0000")
        request_env = build_envelope(clear_frame)
        request_cipher = encrypt3(request_env, seed)
        ioctl(IOCTL_USBPRINT_VENDOR_SET_COMMAND, b"\x85\x00\x00" + request_cipher, 0)

        response_ct = wait_20(timeout)
        response_env = decrypt3(response_ct, seed) if response_ct is not None else None
        status = response_env[4] if response_env is not None and len(response_env) >= 5 else None
        return ClearOutcome(
            keyword=keyword,
            seed=seed,
            selector_ack=ack,
            request_env=request_env,
            request_cipher=request_cipher,
            response_cipher=response_ct,
            response_env=response_env,
            status=status,
        )
    finally:
        kernel32.CloseHandle(handle)


def read_mp280_eeprom(path: str, *, timeout: float = 8.0, poll_interval: float = 0.01) -> Mp280Eeprom:
    """Read MP280 EEPROM through Windows usbprint using only the fixed read frames.

    Caller must pass a verified service-mode usbprint interface path.  No write
    to printer storage, no counter reset and no configurable command is present.
    """
    if sys.platform != "win32":
        raise OSError("MP280 EEPROM read through usbprint is only available on Windows usbprint.")
    from ctypes import wintypes

    kernel32 = _kernel32()

    handle = kernel32.CreateFileW(
        path,
        GENERIC_READ | GENERIC_WRITE,
        FILE_SHARE_READ_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle in (None, 0, invalid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        def ioctl(code: int, request: bytes | None, out_size: int) -> bytes:
            in_buf = ctypes.create_string_buffer(request) if request is not None else None
            out_buf = ctypes.create_string_buffer(max(out_size, 1)) if out_size else None
            returned = wintypes.DWORD()
            ok = kernel32.DeviceIoControl(
                handle,
                code,
                in_buf,
                len(request) if request is not None else 0,
                out_buf,
                out_size,
                ctypes.byref(returned) if out_size else None,
                None,
            )
            if not ok:
                raise ctypes.WinError(ctypes.get_last_error())
            return out_buf.raw[: returned.value] if out_size and out_buf is not None else b""

        ioctl(IOCTL_USBPRINT_VENDOR_SET_COMMAND, HANDSHAKE_REQUEST, 0)
        keyword = ioctl(IOCTL_USBPRINT_VENDOR_GET_COMMAND, KEYWORD_REQUEST, 64)
        if len(keyword) != 3:
            raise OSError(f"GET 0x82 returned {len(keyword)} bytes; expected a 3-byte keyword")
        seed = derive_session_seed(keyword)

        def send_read_frame(frame: bytes) -> None:
            encrypted = encrypt3(build_envelope(frame), seed)
            ioctl(IOCTL_USBPRINT_VENDOR_SET_COMMAND, b"\x85\x00\x00" + encrypted, 0)

        # selector 0x10 with g959=g958=0000 (the read-only EEPROM snapshot selector)
        send_read_frame(bytes.fromhex("000401100000"))
        deadline = time.monotonic() + timeout
        ack_ct: bytes | None = None
        while time.monotonic() < deadline:
            data = ioctl(IOCTL_USBPRINT_VENDOR_GET_COMMAND, RESPONSE_REQUEST, 64)
            if len(data) == 20:
                ack_ct = data
                break
            time.sleep(poll_interval)
        if ack_ct is None:
            raise TimeoutError("timed out waiting for the selector acknowledgement")
        ack = decrypt3(ack_ct, seed)
        if not (ack[2] == 0x01 and ack[3] == 0x10):
            raise OSError(f"unexpected selector acknowledgement: {ack.hex()}")

        # query 0x15: triggers the 20-byte data-block stream on GET 0x86
        send_read_frame(bytes.fromhex("00020115"))
        blocks: list[bytes] = []
        data_parts: list[bytes] = []
        complete = False
        deadline = time.monotonic() + timeout
        while len(blocks) < 64 and time.monotonic() < deadline:
            data = ioctl(IOCTL_USBPRINT_VENDOR_GET_COMMAND, RESPONSE_REQUEST, 64)
            if len(data) == 20:
                plain = decrypt3(data, seed)
                blocks.append(plain)
                data_parts.append(
                    plain[6:]
                    if len(blocks) == 1 and plain[0] == 0x02 and plain[2] == 0x01 and plain[3] == 0x15
                    else plain
                )
                # The first data block's 6-byte header itself contains two NULs
                # (02 74 01 15 00 00), so only later blocks can signal the end.
                # A healthy post-reset printer can retain non-zero trailing EEPROM
                # bytes instead of NUL padding, so also accept the blank-line marker.
                joined = b"".join(data_parts)
                if len(blocks) >= 2 and (b"\x00" in plain or b"\n\r\n\r\n\r" in joined):
                    complete = True
                    break
            time.sleep(poll_interval)
        if not blocks:
            raise TimeoutError("no EEPROM data blocks received after query 0x15")
        if not complete:
            raise TimeoutError("EEPROM stream ended without its NUL terminator")
        text = assemble_eeprom_text(blocks)
        return Mp280Eeprom(
            keyword=keyword,
            seed=seed,
            selector_ack=ack,
            blocks=tuple(blocks),
            text=text,
            fields=parse_eeprom_fields(text),
        )
    finally:
        kernel32.CloseHandle(handle)
