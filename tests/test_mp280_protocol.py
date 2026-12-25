from __future__ import annotations

import pytest

from pixma_lab.mp280_protocol import (
    Mp280Eeprom,
    assemble_eeprom_text,
    build_envelope,
    decrypt3,
    derive_session_seed,
    encrypt3,
    parse_eeprom_fields,
)


def test_seed_derivation_matches_captured_v3400_sessions() -> None:
    # GET 0x82 replies captured from the official tool; seeds were read from 0x409ba0.
    assert derive_session_seed(bytes.fromhex("879a2a")) == 0x00D3CA79
    assert derive_session_seed(bytes.fromhex("4bc953")) == 0x00800600
    assert derive_session_seed(bytes.fromhex("505953")) == 0x00101D00


def test_seed_derivation_rejects_wrong_keyword_length() -> None:
    with pytest.raises(ValueError, match="3-byte"):
        derive_session_seed(b"\x01\x02")


def test_type3_encrypt_matches_captured_vectors() -> None:
    seed = 0x00323F64
    vectors = [
        (
            "0012011079ddd0acc00081349c0028bfb39eb74e",
            "bfe2cbd6ec346768e433493ff2223c69e21315d9",
        ),
        (
            "001201157951d06dc07e81349ccd28bfb39eb74e",
            "bfe2cbd6ec346768e433373af2223c696ede1518",
        ),
    ]
    for plain_hex, cipher_hex in vectors:
        plain = bytes.fromhex(plain_hex)
        cipher = bytes.fromhex(cipher_hex)
        assert encrypt3(plain, seed) == cipher
        assert decrypt3(cipher, seed) == plain


def test_type3_roundtrip_for_all_shift_branches() -> None:
    data = bytes(range(20))
    for seed in (0x00D3CA79, 0x00101D00, 0x00800600, 0x00000000, 0xFFFFFFFF):
        cipher = encrypt3(data, seed)
        assert cipher != data
        assert decrypt3(cipher, seed) == data


def test_type3_rejects_non_20_byte_blocks() -> None:
    with pytest.raises(ValueError, match="20 bytes"):
        encrypt3(b"\x00" * 19, 1)
    with pytest.raises(ValueError, match="20 bytes"):
        decrypt3(b"\x00" * 21, 1)


def test_envelope_matches_captured_official_bytes() -> None:
    selector_random = bytes.fromhex("79ddd0acc00081349c0028bfb39eb74e")
    selector_env = build_envelope(bytes.fromhex("000401100000"), selector_random)
    assert selector_env.hex() == "0012011079ddd0acc00081349c0028bfb39eb74e"
    query_random = bytes.fromhex("7951d06dc07e81349ccd28bfb39eb74e")
    query_env = build_envelope(bytes.fromhex("00020115"), query_random)
    assert query_env.hex() == "001201157951d06dc07e81349ccd28bfb39eb74e"


def test_envelope_scatter_order_for_selector_payload() -> None:
    env = build_envelope(bytes.fromhex("00040110077c"), bytes(16))
    assert env[13] == 0x07  # frame[4] goes to env[4+9]
    assert env[9] == 0x7C  # frame[5] goes to env[4+5]
    assert env[5] == 0xDD
    assert env[7] == 0x00


def test_envelope_only_accepts_the_fixed_read_commands() -> None:
    with pytest.raises(ValueError, match="unsupported"):
        build_envelope(bytes.fromhex("000401260000"), bytes(16))
    with pytest.raises(ValueError, match="16 bytes"):
        build_envelope(bytes.fromhex("000401100000"), bytes(15))


def test_clear_main_envelope_and_cipher_match_captured_dry_run() -> None:
    captured_env = bytes.fromhex("0012010de624ea00000159726d19f0c75bc8b546")
    env = build_envelope(bytes.fromhex("0004010d0000"), captured_env[4:])
    assert env == captured_env
    assert env[7] == 0 and env[8] == 0 and env[9] == 0x01
    assert encrypt3(env, 0x00DE9324).hex() == "625de84a737e5b27327a095a35a4f36a7fc58d08"


def test_assemble_strips_first_block_header_and_trailing_nuls() -> None:
    first = bytes.fromhex("027401150000") + b"MP280 DEMO 123"
    second = b"D=001.5\r\nX=1\n" + b"\x00" * (20 - len(b"D=001.5\r\nX=1\n"))
    assert len(first) == 20 and len(second) == 20
    text = assemble_eeprom_text([first, second])
    assert text == "MP280 DEMO 123D=001.5\r\nX=1\n"
    assert text.index("MP280") == 0


def test_assemble_accepts_marker_without_nul_and_ignores_post_reset_garbage() -> None:
    head = bytes.fromhex("027401150000") + b"MP280 DEMO 123"
    data = b"D=000.2\n\rDF=00499\n\r\n\r\n\r"
    raw = data + b"fhhhjjjmmm"
    second = raw[:20].ljust(20, b"\x00")
    third = raw[20:].ljust(20, b"\x00")
    text = assemble_eeprom_text([head, second, third])
    assert text.endswith("\n\r\n\r\n\r")
    assert "fhhh" not in text


def test_assemble_rejects_non_20_byte_block() -> None:
    with pytest.raises(ValueError, match="20 bytes"):
        assemble_eeprom_text([b"\x00" * 19])


def test_parse_eeprom_fields_from_synthetic_text() -> None:
    text = (
        "MP280     SN=DEMO1234 CHN V1.050 ST=2016/08/26-19:00 LPT=2024/06/19-01:29\r\n"
        "D=020.7\r\nDF=00003\r\nPC(M=011 R=007)\r\nTPAGE(TTL=24687 COPY=03657)\r\n"
        "CH_BK=146\r\nCH_CL=084\r\nSC(TTL=04430 PC=01141 COPY=03289)\r\n"
    )
    fields = parse_eeprom_fields(text)
    assert fields["model"] == "MP280"
    assert fields["serial"] == "DEMO1234"
    assert fields["region"] == "CHN"
    assert fields["firmware"] == "1.050"
    assert fields["D_percent"] == 20.7
    assert fields["DF"] == "00003"
    assert fields["CH_BK"] == "146"
    assert fields["PC"] == "M=011 R=007"
    assert fields["TPAGE"] == "TTL=24687 COPY=03657"
    assert fields["SC"] == "TTL=04430 PC=01141 COPY=03289"
    # Real dumps use "\n\r" line separators; parsing must survive that too.
    assert parse_eeprom_fields(text.replace("\r\n", "\n\r"))["D_percent"] == 20.7
    assert parse_eeprom_fields(text.replace("\r\n", "\n\r"))["DF"] == "00003"


def test_parse_extended_eeprom_fields_from_synthetic_text() -> None:
    text = (
        "MP280     SN=DEMO1234 CHN V1.050 ST=2019/03/22-14:53 LPT=2026/12/26-04:46\n\r"
        "D=010.0\n\rDF=00009\n\r"
        "ER(ER0=1688 ER1=1000 ER2=5100 ER3=1000 ER4=5100\n\r"
        "   ER5=1401 ER6=1300 ER7=5100 ER8=1688 ER9=1300)\n\r"
        "PC(M=010 R=012 T=128 D=002 C=051 I=007)\n\r"
        "TPAGE(TTL=06277 COPY=00266)\n\r"
        "CH_NEW_BK=(STD=00000 MINI=00001)\n\rCH_NEW_CL=(STD=00001 MINI=00001)\n\r"
        "CH_BK=036\n\rCH_CL=056\n\rIL(BK=6 Y=6 M=6 C=6)\n\r"
        "P_ON(S=00450)\n\rA_REG=0\n\rM_REG=0\n\rIF(USB2=1)\n\r"
        "ASF PAGE(All=06277 PP=04281 Photo1=01893 Photo2=00000 Photo3=00086\n\r"
        "         Matto=00000 PC=00000 EV=00000)\n\r"
        "EDGE=01470\n\rL=00000\n\r4x6+KG=00101\n\r"
        "INK_OFF(BK=1 CL=1)\n\rSC(TTL=00340 PC=00063 COPY=00277)\n\r\n\r\n\r"
    )
    fields = parse_eeprom_fields(text)
    assert fields["D_percent"] == 10.0
    assert fields["DF"] == "00009"
    assert fields["ER0"] == "1688" and fields["ER9"] == "1300"
    assert fields["CH_NEW_BK_STD"] == "00000"
    assert fields["CH_NEW_BK_MINI"] == "00001"
    assert fields["CH_NEW_CL_STD"] == "00001"
    assert fields["CH_NEW_CL_MINI"] == "00001"
    assert fields["IL_BK"] == fields["IL_Y"] == fields["IL_M"] == fields["IL_C"] == "6"
    assert fields["P_ON"] == "S=00450"
    assert fields["IF_USB2"] == "1"
    assert fields["ASF_All"] == "06277"
    assert fields["ASF_PP"] == "04281"
    assert fields["ASF_Photo1"] == "01893"
    assert fields["ASF_Matto"] == "00000"
    assert fields["ASF_EV"] == "00000"
    assert fields["INK_OFF_BK"] == "1"
    assert fields["INK_OFF_CL"] == "1"


def test_eeprom_snapshot_serializes_without_claiming_a_write() -> None:
    snapshot = Mp280Eeprom(
        keyword=b"\x4b\xc9\x53",
        seed=0x00800600,
        selector_ack=b"\x00" * 20,
        blocks=(b"\x00" * 20,),
        text="MP280 demo",
        fields={"model": "MP280"},
    )
    payload = snapshot.to_dict({"vid_pid": "04A9:12FE"})
    assert payload["ok"] is True
    assert payload["read_only"] is True
    assert payload["seed"] == "0x00800600"
    assert payload["block_count"] == 1
    assert payload["interface"]["vid_pid"] == "04A9:12FE"
