# Architecture

> 最后更新：2026-12-26，对应预览 `v0.1.0-alpha.10`。  
> 先读 [HANDBOOK.md](../HANDBOOK.md) 了解已验证协议、实验方法与未解问题。

## 1. 当前交付形态

`pixma-lab` 是一个 Python 3.11+、**零运行时第三方依赖**的跨平台包；Windows 预览版由
PyInstaller 打为单文件 CLI。项目同时维护一份公开的 **MP288 Service Mode Field Guide**
（[HANDBOOK.md](../HANDBOOK.md)），目标是把协议/字段/方法/未知公开给后来者，并在此
基础上继续演进为现代化界面工具（GUI 尚未实现）。

```text
src/pixma_lab/
  _version.py         版本单一来源（展示形式）
  cli.py              argparse、人类可读/JSON 输出、各项命令编排
  devices.py          跨平台只读设备枚举/解析
  monitor.py          watch 轮询与 JSONL 事件
  _windows_usb.py     Windows SetupAPI 只读设备枚举（ctypes）
  windows_usbprint.py usbprint 路径解析、标准 1284、Vendor GET 0x8a
  mp280_protocol.py   ★ 权威协议：seed、envelope、Type3、EEPROM 读、受控清零
  paths.py            本地数据目录/冻结运行形态
  updater.py          GitHub Releases 查询、SemVer、校验下载、延迟自替换
```

## 2. 当前已实现命令（v0.1.0-alpha.10）

### 只读

- `devices` / `watch`：Windows SetupAPI 或 Linux sysfs 枚举与监视；不向打印机发命令。
- `doctor`：本地环境自检，不访问打印机命令通道。
- `probe`：对维修模式 `04A9:12FE` 发送标准 `IOCTL_USBPRINT_GET_1284_ID`。
- `vendor-read`：只发送固定 `GET 0x8a 00 00`，不暴露任意参数。
- `eeprom-read`：完整只读 EEPROM 读取，返回文本与字段 JSON。
  - 会话：`0x81 000003` → `0x82` 三字节关键字 → seed。
  - 读帧：`0x10 0000` selector → ack → `0x15` query → 32 个 20B 块。
  - Type3 解密后组装；兼容 `\n\r\n\r\n\r` 文本结束标记或 NUL，丢弃清零后尾随的残留字节。
- `eeprom-read` 的字段解析定位为“标题与几个稳定字段 + 原始文本”；完整字段含义仍未全部
  证实，见 HANDBOOK §8 的字段词典。

### 唯一受控写入

- `clear-counter`：Clear Ink Counter Main，固定 `cmd 0x0D, payload 0000`。
  - 默认**干跑**：只读 `eeprom-read`，校验白名单 `model == MP280`，保存写前完整 EEPROM
    备份到 `app_data_dir()/backups/eeprom-<serial>-<timestamp>.json`，不写打印机。
  - 真正写入需要 `--apply`，随后还需在终端输入 `CLEAR`；自动化必须显式
    `--yes --apply`（`--yes` 单独使用 exit 2）。
  - 写前只有一次固定写帧；无任意命令/参数，无重试。写前先发 selector `0x10` 并校验 ack。
  - 写后解密响应 status（健康机 0x00，P10 B200 故障为 0x01）并立即只读重读，结果保存在
    备份旁的 `.result.json`。
  - 实测健康机 D `53.1→0.0`、DF `00000→01000`；断电重启并复印一页后 D=`0.2`、DF=`00499`，
    复位持久化；P10 得到官方 `error 009`，D 不变。详细时序/安全门槛见 HANDBOOK §7。

### 尚未实现

- 除 `clear-counter` 外的任何 EEPROM/配置写入、校准、清洁、打印诊断、喷头/传感器功能。
- 通用 EEPROM 恢复/回滚写入（目前只有备份证据；恢复命令尚未设计验证）。
- 现代化 GUI、完整 Service Tool 功能重写、跨机型支持。完整功能矩阵/未知清单见
  HANDBOOK §9/§11。

## 3. 设备发现与身份

- Windows：`SetupDiGetClassDevsW(DIGCF_PRESENT | DIGCF_ALLCLASSES)` → 在线
  `USB\VID_xxxx&PID_xxxx[&MI_nn]\...` 实例 → 友好名。只读，不需要管理员。
- 普通模式 `04A9:1746`（复合设备 + 接口）；维修模式 `04A9:12FE`（单一 usbprint 接口，
  `\\?\usb#vid_04a9&pid_12fe#<instance>#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}`）。
- **两台测试机维修模式 PID 相同**：必须先用只读 `eeprom-read` 或询问主人确认是哪台，
  不能凭 PID 猜测。真实序列号/Instance ID 不写入公开文档或测试。
- Linux：`/sys/bus/usb/devices/*/idVendor` 等只读文件（未验证服务协议）。

## 4. 服务协议层（已实现的安全边界）

- `windows_usbprint.py` 提供底层 Windows IOCTL 常量/枚举/标准 1284/GET 0x8a。
  关键 IOCTL：`0x22003c` Vendor GET、`0x220038` Vendor SET、`0x220034` 标准 1284、
  `0x16000c` 只读文本 ID。
- `mp280_protocol.py` 是**纯 Python 协议权威实现**（零第三方依赖）：
  - 输入固定帧/envelope（仅 0x10、0x15、0x0D 布局），拒绝任意命令；
  - `derive_session_seed`：`out[0]=kw[2]^0x53, out[1]=kw[0]^0x4d, out[2]=kw[1]^0x49`，
    小端组成 seed（每次会话变化）；
  - Type3 20B 块加解密：三张表由 5/7/3 个 seed 分支生成，完整表/算法在
    `mp280_protocol.py`；测试向量在 `tests/test_mp280_protocol.py`；
  - `read_mp280_eeprom()`：固定读序列并解析文本字段；
  - `clear_main_counter()`：固定单次写帧并返回 `ClearOutcome`（seed/env/ct/status）。
- **没有通用“发任意 vendor 命令”的 CLI/API**。新增协议必须先在 HANDBOOK/PROTOCOL 记录
  证据，再实现固定函数并测试；不要为了调试方便开放万能写入口。
- 安全层在 `cli.py` 的 `_cmd_clear_counter` 中实现：白名单、默认干跑、终端确认、自动
  备份、单次写入、写后读回、结果文件；生产 CLI 调用方不应绕过它直接调用
  `clear_main_counter()`。

## 5. 证据与文档体系

| 文档 | 角色 |
|---|---|
| `HANDBOOK.md` | 工具书/实验手册/踩坑记录（面向人，给事实、状态标签、方法、未知） |
| `docs/PROTOCOL.md` | 追加式协议证据账本 |
| `docs/VERIFICATION.md` | 真机/发布/包内验收与哈希 |
| `docs/HARDWARE.md` | 测试机/硬件脱敏台账 |
| `docs/ROADMAP.md` | 阶段与退出条件 |
| `docs/research/v3400-static-analysis.md` | v3400 静态逆向细笔记 |
| `README.md` | 产品首页、快速开始、功能状态 |

证据冲突以最新可重复真机读回/测试向量为准；更新代码/发现时按 AGENTS.md 的文档同步
矩阵一起更新。

## 6. 更新器（未改）

- 仓库常量 `Gongkddz/pixma-lab`；`GET /repos/.../releases?per_page=30`，忽略 draft。
- SemVer 完整比较主/次/修与 prerelease；当前为预览版时默认接受 prerelease。
- 资产：`pixma-lab-windows-x64.zip`、`SHA256SUMS.txt`（必须含 zip 的 SHA-256）。
- `update download` 只下载校验；`update install` 校验后准备 `.new`，由 PowerShell 辅助进程
  在退出后替换 exe、旧版本保留为 `pixma-lab.exe.bak`，失败时尝试回滚。只支持可写便携
  目录中的冻结 exe；源码运行请 `git pull`。

## 7. 本地数据目录

优先级：`PIXMA_LAB_HOME` → Windows `%LOCALAPPDATA%\pixma-lab` → 其他
`$XDG_STATE_HOME/pixma-lab` 或 `~/.local/state/pixma-lab`。  
用途：下载缓存、日志、`backups/eeprom-*.json` 及 `.result.json`（`clear-counter` 写前备份
与结果）。不存凭据。原始抓包/私有实验在仓库内 gitignored 的 `captures/private/`、`state/`。

## 8. 尚未实现的界面/服务层（设计约束）

- 未来做现代化 UI 时，仍复用同一协议模块与安全门：只读/诊断区、维护写入区、危险区
  分离；写入按钮必须保留白名单、dry-run、确认、备份、单次预算、写后读回。
- 目标是在验证全部 Service Tool 功能/字段后提供开源替代；目前只有部分功能和 EEPROM
  读取/清零已验证，不能假装全量兼容。下一步功能清单与未解问题见 HANDBOOK §9/§11。

## 9. 设计决定

- [ADR-0001：Python CLI、零运行时依赖与 PyInstaller](adr/0001-python-cli-and-packaging.md)
- [ADR-0002：GitHub Releases 单一更新渠道与延迟自替换](adr/0002-github-release-updater.md)
- [ADR-0003：证据优先的协议开发与写入安全门](adr/0003-evidence-gated-protocol.md)
