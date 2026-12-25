"""Command-line interface for Pixma Lab."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ._version import __version__
from .devices import enumerate_canon_devices
from .monitor import WatchEvent, watch_events
from .paths import app_data_dir, executable_path, is_frozen
from .updater import (
    DEFAULT_REPO,
    UpdateError,
    UpdateInfo,
    check_for_update,
    download_update,
    install_update,
)


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _channel_parent() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    group = parent.add_mutually_exclusive_group()
    group.add_argument("--prerelease", action="store_true", help="接受预览版（默认跟随当前版本）")
    group.add_argument("--stable", action="store_true", help="只接受稳定正式版")
    return parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pixma-lab",
        description="Pixma Lab - 佳能 PIXMA MP288 开源维修实验台（只读诊断、受控废墨清零与自更新）",
    )
    parser.add_argument("--version", action="version", version=f"pixma-lab {__version__}")
    sub = parser.add_subparsers(dest="command")

    version_parser = sub.add_parser("version", help="显示版本与运行形态")
    version_parser.add_argument("--json", action="store_true")

    doctor = sub.add_parser("doctor", help="本机只读自检（不联网、不访问打印机命令通道）")
    doctor.add_argument("--json", action="store_true")

    devices = sub.add_parser("devices", help="只读列出当前在线的 Canon USB 设备")
    devices.add_argument("--json", action="store_true")

    watch = sub.add_parser("watch", help="只读监视 Canon USB 节点变化（用于观察维修模式重枚举）")
    watch.add_argument("--interval", type=float, default=0.5, help="轮询间隔秒数（默认 0.5）")
    watch.add_argument("--polls", type=int, default=0, help="最多轮询次数；0 表示持续到 Ctrl+C")
    watch.add_argument("--jsonl", type=str, help="把快照与新增/移除事件追加写入 JSONL 文件")
    watch.add_argument("--json", action="store_true", help="只向 stdout 输出 JSONL 事件，不打印人类说明")

    probe = sub.add_parser("probe", help="只读探测维修模式 MP288 并请求标准 IEEE-1284 设备标识")
    probe.add_argument("--json", action="store_true")

    vendor_read = sub.add_parser(
        "vendor-read",
        help="只发送已验证的只读 Vendor GET 0x8a（3 字节请求头，不发送 SET）",
    )
    vendor_read.add_argument("--json", action="store_true")

    eeprom_read = sub.add_parser(
        "eeprom-read",
        help="只读读取 MP280/MP288 EEPROM 信息（已验证 Type3；不清零、不写入）",
    )
    eeprom_read.add_argument("--json", action="store_true")

    clear_counter = sub.add_parser(
        "clear-counter",
        help="受控清零 MP280 废墨计数器（默认只读预览；需 --apply 才写入）",
    )
    clear_counter.add_argument(
        "--apply",
        action="store_true",
        help="真正写入（不加则只读预览；写入前自动保存 EEPROM 备份；只发一次固定 cmd 0x0D）",
    )
    clear_counter.add_argument(
        "--yes",
        action="store_true",
        help="跳过终端输入 CLEAR 的二次确认（仍需要 --apply）",
    )
    clear_counter.add_argument("--json", action="store_true")

    update = sub.add_parser("update", help="检查/下载/安装本仓库 GitHub Releases 的预览版")
    update_sub = update.add_subparsers(dest="update_action", required=True)

    channel = _channel_parent()
    for name, help_text in (
        ("check", "检查是否有更新"),
        ("download", "下载并校验最新 Release 的 Windows 便携包"),
        ("install", "校验并准备自替换（仅 Windows 便携 exe；退出后生效）"),
    ):
        command = update_sub.add_parser(name, parents=[channel], help=help_text)
        command.add_argument("--json", action="store_true", help="输出机器可读 JSON（install 不支持）")
        if name == "install":
            command.add_argument("--yes", action="store_true", help="跳过交互确认")
    return parser


def _allow_prerelease(args: argparse.Namespace) -> bool | None:
    if getattr(args, "prerelease", False):
        return True
    if getattr(args, "stable", False):
        return False
    return None


def _version_payload() -> dict[str, Any]:
    return {
        "name": "pixma-lab",
        "version": __version__,
        "repo": DEFAULT_REPO,
        "frozen": is_frozen(),
        "executable": str(executable_path()) if executable_path() else None,
    }


def _cmd_version(args: argparse.Namespace) -> int:
    payload = _version_payload()
    if args.json:
        _print_json(payload)
    else:
        print(f"pixma-lab {__version__}")
        print(f"仓库: https://github.com/{DEFAULT_REPO}")
        print("运行形态: 打包 exe" if payload["frozen"] else "运行形态: 源码")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    devices = enumerate_canon_devices()
    payload = {
        **_version_payload(),
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "data_dir": str(app_data_dir()),
        "canon_devices": [device.to_dict() for device in devices],
        "service_mode_validated": False,
        "service_commands_available": False,
    }
    if args.json:
        _print_json(payload)
        return 0
    print("Pixma Lab doctor")
    print(f"  版本: {__version__}")
    print(f"  平台: {payload['platform']} / Python {payload['python']}")
    print(f"  仓库: https://github.com/{DEFAULT_REPO}")
    print(f"  数据目录: {payload['data_dir']}")
    print(f"  Canon USB 设备: {len(devices)} 个节点")
    for device in devices:
        interface = "-" if device.interface is None else f"{device.interface:02d}"
        print(f"    [{device.mode}] {device.family} | {device.vid_pid} | MI {interface}")
    print("  服务模式通信: 未验证；清零写入: 未实现")
    return 0


def _cmd_devices(args: argparse.Namespace) -> int:
    devices = enumerate_canon_devices()
    if args.json:
        _print_json({"count": len(devices), "devices": [device.to_dict() for device in devices]})
        return 0
    if not devices:
        print("没有发现 Canon USB 设备。请确认打印机已开机并用 USB 连接到本机。")
        print("注意：当前只支持 Windows 与 Linux 的只读枚举。")
        return 0
    print(f"发现 {len(devices)} 个 Canon USB 设备节点（只读枚举，未发送任何命令）:")
    for device in devices:
        interface = "-" if device.interface is None else f"{device.interface:02d}"
        print(f"  [{device.mode}] {device.friendly_name}")
        print(f"      {device.vid_pid}  MI {interface}  {device.family}")
        print(f"      {device.instance_id}")
    print("提示：mode=unknown 只表示该 USB ID 尚未录入；不代表设备损坏。")
    return 0


def _describe_device(device) -> str:
    interface = "-" if device.interface is None else f"{device.interface:02d}"
    return f"{device.vid_pid} MI {interface} [{device.mode}] {device.friendly_name} | {device.instance_id}"


def _print_watch_event(event: WatchEvent) -> None:
    if event.kind == "snapshot":
        print(f"[{event.time}] 初始快照: {len(event.devices)} 个节点（只读；未发送任何打印机命令）")
        for device in event.devices:
            print(f"  {_describe_device(device)}")
        return
    print(f"[{event.time}] USB 节点变化: +{len(event.added)} / -{len(event.removed)}")
    for device in event.added:
        print(f"  [新增] {_describe_device(device)}")
    for device in event.removed:
        print(f"  [移除] {_describe_device(device)}")


def _cmd_watch(args: argparse.Namespace) -> int:
    if args.interval < 0 or args.polls < 0:
        print("错误: --interval 与 --polls 不能为负数。", file=sys.stderr)
        return 2
    jsonl_handle = None
    jsonl_path: Path | None = None
    try:
        if args.jsonl:
            jsonl_path = Path(args.jsonl).expanduser().resolve()
            jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            jsonl_handle = jsonl_path.open("a", encoding="utf-8")
        if not args.json:
            print(
                f"只读监视 Canon USB 节点（间隔 {args.interval:g}s；"
                f"{'最多 ' + str(args.polls) + ' 次' if args.polls else 'Ctrl+C 结束'}）"
            )
            if jsonl_path:
                print(f"事件日志: {jsonl_path}")
        for event in watch_events(
            enumerate_canon_devices,
            interval=args.interval,
            polls=args.polls,
        ):
            if jsonl_handle:
                jsonl_handle.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")
                jsonl_handle.flush()
            if args.json:
                print(json.dumps(event.to_dict(), ensure_ascii=False), flush=True)
            else:
                _print_watch_event(event)
        return 0
    except KeyboardInterrupt:
        if not args.json:
            print("\n已停止只读监视。")
        return 0
    except OSError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    finally:
        if jsonl_handle:
            jsonl_handle.close()


def _cmd_probe(args: argparse.Namespace) -> int:
    if sys.platform != "win32":
        print("错误: 当前 probe 仅支持 Windows usbprint。", file=sys.stderr)
        return 1
    try:
        from .windows_usbprint import (
            find_usbprint_interfaces,
            parse_ieee1284_id,
            read_ieee1284_id,
        )

        interfaces = find_usbprint_interfaces()
    except OSError as exc:
        print(f"错误: 枚举 usbprint 接口失败：{exc}", file=sys.stderr)
        return 1
    service = [item for item in interfaces if item.is_mp288_service_mode]
    if not service:
        normal = [item for item in interfaces if item.is_mp288_normal_mode]
        if args.json:
            _print_json(
                {
                    "ok": False,
                    "reason": "service_mode_device_not_found",
                    "normal_mode_detected": bool(normal),
                    "usbprint_interfaces": [item.to_dict() for item in interfaces],
                }
            )
        else:
            print("未发现维修模式 usbprint 设备（04A9:12FE）。")
            if normal:
                print("检测到普通模式 04A9:1746；请先关机并按 MP288 组合键进入维修模式。")
            else:
                print("当前没有匹配的 Canon usbprint 设备。普通模式或未连接时都不会发送 IEEE-1284 请求。")
        return 1

    interface = service[0]
    try:
        raw = read_ieee1284_id(interface.path)
        parsed = parse_ieee1284_id(raw)
    except (OSError, ValueError) as exc:
        if args.json:
            _print_json({"ok": False, "interface": interface.to_dict(), "error": str(exc)})
        else:
            print(f"错误: 标准只读 IEEE-1284 请求失败：{exc}", file=sys.stderr)
        return 1
    payload = {
        "ok": True,
        "interface": interface.to_dict(),
        "request": "IOCTL_USBPRINT_GET_1284_ID (0x220034, read-only standard class request)",
        "ieee1284": parsed.to_dict(),
    }
    if args.json:
        _print_json(payload)
    else:
        print(f"维修模式设备: {interface.vid_pid} | {interface.path}")
        print(f"已收到 IEEE-1284 标识（{len(raw)} 字节，前缀 {parsed.prefix.hex() or '-'}）:")
        for key, value in parsed.fields.items():
            print(f"  {key}: {value}")
        print("只读请求完成；未发送任何厂商写入命令。更多原始数据可用 --json 查看。")
    return 0


def _cmd_vendor_read(args: argparse.Namespace) -> int:
    if sys.platform != "win32":
        print("错误: 当前 vendor-read 仅支持 Windows usbprint。", file=sys.stderr)
        return 1
    try:
        from .windows_usbprint import (
            VENDOR_GET_8A_REQUEST,
            find_usbprint_interfaces,
            read_vendor_get_8a,
        )

        interfaces = find_usbprint_interfaces()
    except OSError as exc:
        print(f"错误: 枚举 usbprint 接口失败：{exc}", file=sys.stderr)
        return 1
    service = [item for item in interfaces if item.is_mp288_service_mode]
    if not service:
        if args.json:
            _print_json(
                {
                    "ok": False,
                    "reason": "service_mode_device_not_found",
                    "usbprint_interfaces": [item.to_dict() for item in interfaces],
                }
            )
        else:
            print("未发现维修模式 usbprint 设备（04A9:12FE）；未发送任何请求。", file=sys.stderr)
        return 1
    interface = service[0]
    try:
        raw = read_vendor_get_8a(interface.path)
    except OSError as exc:
        if args.json:
            _print_json({"ok": False, "interface": interface.to_dict(), "error": str(exc)})
        else:
            print(f"错误: Vendor GET 0x8a 失败：{exc}", file=sys.stderr)
        return 1
    payload = {
        "ok": True,
        "interface": interface.to_dict(),
        "request": "IOCTL_USBPRINT_VENDOR_GET_COMMAND (0x22003c, read-only GET)",
        "request_hex": VENDOR_GET_8A_REQUEST.hex(),
        "response_length": len(raw),
        "response_hex": raw.hex(),
        "note": "raw vendor response; semantics not yet confirmed",
    }
    if args.json:
        _print_json(payload)
    else:
        print(f"维修模式设备: {interface.vid_pid} | {interface.path}")
        print(f"已发送只读 Vendor GET 0x8a（请求 {VENDOR_GET_8A_REQUEST.hex()}，无 SET）")
        print(f"收到 {len(raw)} 字节原始响应: {raw.hex() or '-'}")
        print("响应语义尚未确认；未发送任何 SET 或写入命令。")
    return 0


def _cmd_eeprom_read(args: argparse.Namespace) -> int:
    if sys.platform != "win32":
        print("错误: 当前 eeprom-read 仅支持 Windows usbprint。", file=sys.stderr)
        return 1
    try:
        from .mp280_protocol import read_mp280_eeprom
        from .windows_usbprint import find_usbprint_interfaces

        interfaces = find_usbprint_interfaces()
    except OSError as exc:
        print(f"错误: 枚举 usbprint 接口失败：{exc}", file=sys.stderr)
        return 1
    service = [item for item in interfaces if item.is_mp288_service_mode]
    if not service:
        if args.json:
            _print_json(
                {
                    "ok": False,
                    "reason": "service_mode_device_not_found",
                    "usbprint_interfaces": [item.to_dict() for item in interfaces],
                }
            )
        else:
            print("未发现维修模式 usbprint 设备（04A9:12FE）；未发送任何请求。", file=sys.stderr)
        return 1
    interface = service[0]
    try:
        snapshot = read_mp280_eeprom(interface.path)
    except (OSError, ValueError, TimeoutError) as exc:
        if args.json:
            _print_json({"ok": False, "interface": interface.to_dict(), "error": str(exc)})
        else:
            print(f"错误: MP280 EEPROM 只读请求失败：{exc}", file=sys.stderr)
        return 1
    if args.json:
        _print_json(snapshot.to_dict(interface.to_dict()))
    else:
        print("MP280 EEPROM 读取成功（纯 Python Type3 只读协议；未清零、未写入）")
        print(f"维修模式设备: {interface.vid_pid} | {interface.path}")
        print(
            f"握手 keyword {snapshot.keyword.hex()} → seed 0x{snapshot.seed:08x}；"
            f"解密 {len(snapshot.blocks)} 个 20B 数据块"
        )
        print("--- EEPROM Information ---")
        print(snapshot.text.rstrip("\r\n"))
        print("只读请求完成；未发送废墨清零或 EEPROM 写入命令。")
    return 0


def _cmd_clear_counter(args: argparse.Namespace) -> int:
    if sys.platform != "win32":
        print("错误: 当前 clear-counter 仅支持 Windows usbprint。", file=sys.stderr)
        return 1
    if args.yes and not args.apply:
        print("错误: --yes 必须与 --apply 一起使用；默认仍是从只读预览。", file=sys.stderr)
        return 2
    try:
        from .mp280_protocol import clear_main_counter, read_mp280_eeprom
        from .windows_usbprint import find_usbprint_interfaces

        interfaces = find_usbprint_interfaces()
    except OSError as exc:
        print(f"错误: 枚举 usbprint 接口失败：{exc}", file=sys.stderr)
        return 1
    service = [item for item in interfaces if item.is_mp288_service_mode]
    if not service:
        if args.json:
            _print_json(
                {
                    "ok": False,
                    "reason": "service_mode_device_not_found",
                    "usbprint_interfaces": [item.to_dict() for item in interfaces],
                }
            )
        else:
            print("未发现维修模式 usbprint 设备（04A9:12FE）；未发送任何请求。", file=sys.stderr)
        return 1
    interface = service[0]
    try:
        before = read_mp280_eeprom(interface.path)
    except (OSError, ValueError, TimeoutError) as exc:
        if args.json:
            _print_json({"ok": False, "interface": interface.to_dict(), "error": f"before read: {exc}"})
        else:
            print(f"错误: 写前只读 EEPROM 失败，拒绝继续：{exc}", file=sys.stderr)
        return 1
    if str(before.fields.get("model", "")).upper() != "MP280":
        payload = {
            "ok": False,
            "reason": "unsupported_model",
            "model": before.fields.get("model"),
            "note": "whitelist currently accepts only EEPROM model MP280 (MP288 family)",
        }
        if args.json:
            _print_json(payload)
        else:
            print(f"错误: 机型白名单拒绝（{before.fields.get('model')!r}）；未写入。", file=sys.stderr)
        return 1

    from datetime import datetime

    serial = str(before.fields.get("serial", "unknown"))
    safe_serial = "".join(c for c in serial if c.isalnum() or c in "-_")[:32] or "unknown"
    backup_dir = app_data_dir() / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    backup_path = backup_dir / f"eeprom-{safe_serial}-{stamp}.json"
    backup_path.write_text(
        json.dumps(before.to_dict(interface.to_dict()), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    before_d = before.fields.get("D_percent")

    if not args.apply:
        payload = {
            "ok": True,
            "dry_run": True,
            "written": False,
            "interface": interface.to_dict(),
            "model": before.fields.get("model"),
            "serial": serial,
            "D_percent_before": before_d,
            "DF_before": before.fields.get("DF"),
            "backup_path": str(backup_path),
            "planned_command": "fixed Clear Ink Counter Main envelope: cmd 0x0D payload 0000",
            "note": "只读预览；加 --apply 才会写入，且还需输入 CLEAR 或 --yes",
        }
        if args.json:
            _print_json(payload)
        else:
            print("干跑（未写入任何数据）")
            print(f"设备: {interface.vid_pid} | {before.fields.get('model')} | SN {serial}")
            print(f"当前废墨 D={before_d}% | DF={before.fields.get('DF')}")
            print(f"写前 EEPROM 备份已保存: {backup_path}")
            print("如确认清零，请重新运行并加 --apply（随后还需输入 CLEAR 确认）。")
        return 0

    if not args.yes:
        if not sys.stdin.isatty():
            print("错误: 非交互环境必须显式加 --yes 才能写入。", file=sys.stderr)
            return 1
        print(
            f"即将向 {before.fields.get('model')} SN {serial} 发送一次 Clear Ink Counter 写命令。\n"
            f"当前 D={before_d}%；备份: {backup_path}\n"
            "此操作只复位软件计数器，不清理废墨垫。输入 CLEAR 继续：",
            end="",
            flush=True,
        )
        if input().strip() != "CLEAR":
            print("已取消，未写入。")
            return 2

    try:
        outcome = clear_main_counter(interface.path)
    except (OSError, ValueError, TimeoutError) as exc:
        if args.json:
            _print_json(
                {
                    "ok": False,
                    "written": "attempted_or_unknown",
                    "interface": interface.to_dict(),
                    "backup_path": str(backup_path),
                    "error": str(exc),
                }
            )
        else:
            print(f"错误: 清零写入失败：{exc}；未重试。备份在 {backup_path}", file=sys.stderr)
        return 1
    try:
        after = read_mp280_eeprom(interface.path)
    except (OSError, ValueError, TimeoutError) as exc:
        after = None
        after_error = str(exc)
    else:
        after_error = None
    after_d = after.fields.get("D_percent") if after is not None else None
    success = (
        outcome.status == 0
        and isinstance(before_d, (int, float))
        and isinstance(after_d, (int, float))
        and after_d < before_d
    )
    result = {
        "ok": success,
        "dry_run": False,
        "written": True,
        "retries": 0,
        "interface": interface.to_dict(),
        "backup_path": str(backup_path),
        "D_percent_before": before_d,
        "D_percent_after": after_d,
        "DF_before": before.fields.get("DF"),
        "DF_after": after.fields.get("DF") if after is not None else None,
        "clear_response_status": outcome.status,
        "clear": outcome.to_dict(),
        "after_read_error": after_error,
        "note": "计数器复位只解除软件锁定，不代替清理/更换废墨垫；请断电重启后重新进维修模式读回确认。",
    }
    result_path = backup_path.with_name(backup_path.stem + ".result.json")
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["result_path"] = str(result_path)
    if args.json:
        _print_json(result)
    elif success:
        print("清零完成（单次写入，无重试）")
        print(f"设备: {before.fields.get('model')} SN {serial}")
        print(f"废墨计数 D: {before_d}% → {after_d}% | DF: {before.fields.get('DF')} → {after.fields.get('DF')}")
        print(f"写前备份: {backup_path}")
        print(f"写后结果: {result_path}")
        print("请断电重启，重新进维修模式后用 eeprom-read 再确认是否持久化。")
    else:
        print(
            f"清零未确认成功：响应状态={outcome.status}，D {before_d}% → {after_d}%。"
            "未重试；详见 " + str(result_path),
            file=sys.stderr,
        )
    return 0 if success else 1


def _human_update(info: UpdateInfo) -> None:
    print(f"当前版本: {info.current}")
    print(f"更新渠道: {'预览（含 prerelease）' if info.channel == 'preview' else '稳定版'}")
    print(f"仓库: https://github.com/{info.repo}")
    if info.latest is None:
        print("没有找到符合条件的 Release。")
        return
    print(f"最新版本: {info.latest}")
    if info.has_update:
        print(f"发现更新: {info.tag}  {info.release_url}")
    else:
        print("已经是最新版本。")


def _cmd_update(args: argparse.Namespace) -> int:
    action = args.update_action
    allow = _allow_prerelease(args)
    try:
        if action == "check":
            info = check_for_update(allow_prerelease=allow)
            if args.json:
                _print_json(info.to_dict())
            else:
                _human_update(info)
            return 0

        info = check_for_update(allow_prerelease=allow)
        if action == "download":
            if info.latest is None:
                raise UpdateError("没有可下载的 Release。")
            result = download_update(info)
            if args.json:
                _print_json({**result.to_dict(), "has_update": info.has_update})
            else:
                _human_update(info)
                print(f"已下载并校验: {result.path}")
                print(f"SHA-256: {result.sha256}")
            return 0

        if action == "install":
            if args.json:
                print("提示: install 不支持 --json。", file=sys.stderr)
            if not info.has_update:
                print("没有可安装的新版本。")
                return 0
            if not args.yes:
                print(f"将把当前程序更新到 {info.latest}（{info.tag}）。")
                print(f"发布页: {info.release_url}")
                print("更新包会下载到本机并通过 SHA256SUMS.txt 校验后替换当前 exe。")
                try:
                    answer = input("输入 YES 确认更新: ").strip()
                except EOFError:
                    answer = ""
                if answer != "YES":
                    print("已取消。")
                    return 1
            plan = install_update(info)
            print(f"已下载、校验并准备更新到 {info.latest}。")
            print("本程序退出后，辅助进程会等待并替换 exe；成功后重新运行 pixma-lab version 验证。")
            print(f"备份路径: {plan.backup}")
            print(f"日志: {plan.log_file}")
            return 0
        return 2
    except UpdateError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    # MSYS/Git Bash/CI pipes are UTF-8; avoid GBK mojibake when stdout is redirected.
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    if args.command == "version":
        return _cmd_version(args)
    if args.command == "doctor":
        return _cmd_doctor(args)
    if args.command == "devices":
        return _cmd_devices(args)
    if args.command == "watch":
        return _cmd_watch(args)
    if args.command == "probe":
        return _cmd_probe(args)
    if args.command == "vendor-read":
        return _cmd_vendor_read(args)
    if args.command == "eeprom-read":
        return _cmd_eeprom_read(args)
    if args.command == "clear-counter":
        return _cmd_clear_counter(args)
    if args.command == "update":
        return _cmd_update(args)
    return 2
