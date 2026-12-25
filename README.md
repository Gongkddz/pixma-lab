<p align="center">
  <img src="docs/assets/banner.svg" alt="Pixma Lab — open maintenance workbench for Canon PIXMA MP288" width="100%">
</p>

<h1 align="center">Pixma Lab</h1>

<p align="center"><strong>把佳能 PIXMA 的维修权，拿回自己手里。</strong><br>
一个面向 Canon PIXMA MP288 的开源、可审计、证据优先的维修实验台。</p>

<p align="center">
  <a href="https://github.com/Gongkddz/pixma-lab/actions/workflows/ci.yml"><img src="https://github.com/Gongkddz/pixma-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/Gongkddz/pixma-lab/releases"><img src="https://img.shields.io/github/v/release/Gongkddz/pixma-lab?include_prereleases&label=preview&color=2bb8b0" alt="Preview release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-f2a65a.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/status-research%20preview-6ee7d9" alt="Research preview">
</p>

> [!WARNING]
> **当前是研究预览版。** 最新预览版（以 [Releases](https://github.com/Gongkddz/pixma-lab/releases)
> 为准）支持只读设备枚举、标准 1284 探测、只读 EEPROM 信息读取（含废墨 D 值）、
> **受控废墨计数器清零**（`clear-counter`：默认干跑，`--apply` + 确认，自动备份，单次写入后读回）
> 与自更新。请先物理检查废墨垫/外接废墨瓶；P10 机的 `P10` 是打印头电压异常（B200），
> 不是废墨满，硬件故障时官方与本项目清零都会被打印机拒绝。

> [!TIP]
> **新来的开发者、研究者或下一位 agent：请先读 [HANDBOOK.md](HANDBOOK.md)。**
> 它是本项目的 MP288 服务模式工具书：已验证的 USBPRINT/Type3/EEPROM/清零协议、
> EEPROM 字段词典、官方 Service Tool 功能矩阵、Frida 实验方法、走过的弯路与最佳实践、
> 明确列出的未知问题。**参与开发或让 agent 接手前，再读 [AGENTS.md](AGENTS.md)**
> 的安全不变量、目录地图与文档同步矩阵。README 讲产品怎么用，HANDBOOK 讲事实、
> 方法与本项目的边界。

## 这是什么

喷墨打印机的“废墨清零”不是魔法：固件在非易失性存储里累计废墨估计值，达到阈值
就锁机；授权维修工具在**维修模式**下把计数复位。问题是，这些工具通常闭源、不对外
发布，网络上的“万能清零软件”又来源不明。

**Pixma Lab 想把这件事变成可以公开检查、重复验证的工程。** 项目从两台 MP288 出发：
一台正常机作为只读基线，一台 `P10` 故障机承担更深入的诊断试验。我们先读懂维修模式
的 USB 服务通信，验证废墨计数器读取与安全复位，再逐步探测喷头清洁、EEPROM 信息、
面板自检等可能的服务功能。做到多少写多少，绝不先画按钮再补证据。

<sub>**English:** Pixma Lab is an open, safety-gated maintenance workbench for the Canon PIXMA MP288. This preview ships read-only USB discovery, a standard 1284 probe, a read-only Type3 EEPROM reader (including the waste-ink D value), a gated Clear Ink Counter command verified on a healthy printer, and a self-updater. Start with the [MP288 Service Mode Handbook](HANDBOOK.md) for the verified protocol, field dictionary, lab methods and known unknowns.</sub>

## 现在能做什么

| 能力 | 状态 | 说明 |
|---|:---:|---|
| 只读列出 Canon USB 设备 | 已实现 | Windows SetupAPI / Linux sysfs；不向打印机发送命令 |
| 只读监视 USB 节点变化 `watch` | 已实现 | 记录维修模式重枚举前后的快照与新增/移除；可写 JSONL |
| 只读探测维修模式 `probe` | 已实现（Windows） | 仅对 `04A9:12FE` 发送标准 `GET_1284_ID`；普通模式不发送 |
| 本机自检 `doctor` | 已实现 | 显示版本、运行形态、数据目录与设备推断 |
| 从本仓库检查预览更新 | 已实现 | 查询 `Gongkddz/pixma-lab` 的 GitHub Releases；支持语义化版本与预发布通道 |
| 校验下载与自定义目录下载 | 已实现 | 强制核对 `SHA256SUMS.txt`；默认缓存到本地数据目录 |
| Windows 单文件自更新 | 实验性 | 校验后由辅助进程等待退出、替换 exe、保留 `.bak` |
| 只读 EEPROM 信息 `eeprom-read` | 已实现（Windows） | MP288 维修模式 `04A9:12FE`；握手取会话 seed、固定 selector/query、Type3 解密 32 块；只读 |
| 受控废墨计数器清零 `clear-counter` | 已实现（Windows） | MP280 白名单；默认 dry-run；`--apply` + 输入 `CLEAR`（或 `--yes`）；自动备份；固定 `cmd 0x0D` 单次写入、写后读回 |
| 其他 EEPROM 写入 / 配置修改 | 未实现 | 在证据、备份、回滚、真机读回全部满足前不会开放 |

完整阶段与退出条件见 [Roadmap](docs/ROADMAP.md)；想了解协议、字段、实验方法和坑，
从 **[HANDBOOK.md](HANDBOOK.md)** 开始；逐实验的协议证据见
[Protocol evidence ledger](docs/PROTOCOL.md)；每次发布与自更新的真实执行记录见
[Verification log](docs/VERIFICATION.md)。

## 下载与运行

前往 **[GitHub Releases](https://github.com/Gongkddz/pixma-lab/releases)** 下载
Windows x64 便携包 `pixma-lab-windows-x64.zip`。解压到**你自己可写的目录**
（不要放在 `C:\Program Files`，也不要用管理员运行），在 PowerShell 中：

```powershell
cd .\pixma-lab
.\pixma-lab.exe version
.\pixma-lab.exe doctor
.\pixma-lab.exe devices
.\pixma-lab.exe watch --jsonl .\service-mode-watch.jsonl
```

正常机在线时，`devices` 应能读到 `04A9:1746` 的 MP280 系列接口条目。注意：
`mode=normal` 只是根据 USB ID 推断；**维修模式的 PID 必须真机实测，不能从 G 系列照抄。**
`watch` 会在终端打印初始快照；保持它运行后再按维修模式组合键，任何 USB 节点的新增、
移除都会带时间戳显示并追加到 JSONL（`Ctrl+C` 停止）。它只读，不进入维修模式，也不写 EEPROM。
进入维修模式后（UNIT-B P10 实测为 `04A9:12FE`）可运行 `.\pixma-lab.exe probe` 发送标准
只读 IEEE-1284 标识请求，确认通信；不会发送任何厂商写入命令。普通模式下 `probe` 会拒绝请求。
只读读取 EEPROM（包括 `D=020.7` 这类废墨估计值）可运行：

```powershell
.\pixma-lab.exe eeprom-read
.\pixma-lab.exe eeprom-read --json
```

`eeprom-read` 只发送固定的只读会话：`0x81` 握手、selector `0x10 0000`、query `0x15`
与 `0x86` 轮询；它没有清零、EEPROM 写入或任意命令参数路径。首次真机验证的 P10 读到
32 个 20B 数据块，`MP280 / V1.050 / D=020.7 / DF=00003`，与官方 Service Tool v3400
的 `EEPROM Information` 窗口逐字段一致。

受控清零（默认只读预览；真写前请先做物理废墨处理并备份）：

```powershell
.\pixma-lab.exe clear-counter            # 只读预览并自动保存写前 EEPROM 备份
.\pixma-lab.exe clear-counter --apply    # 写入前还需在终端输入 CLEAR 确认
```

`--apply` 最多发送一条固定的 Clear Ink Counter（Main）写命令，不重试，写后立即读回；
`--yes` 仅用于自动化跳过输入确认，仍必须同时加 `--apply`。健康正常机实测 D 从
`53.1%` 降到 `0.0%`，断电重启后仍为接近 0（0.2%，来自主人随后复印一张的正常耗墨）；
P10 的 B200 故障机会被打印机拒绝（官方 error 009），这不是命令失败而是硬件故障拦截。

### 检查与安装更新

```powershell
.\pixma-lab.exe update check
.\pixma-lab.exe update download
.\pixma-lab.exe update install
```

- 更新源硬编码为本仓库 `Gongkddz/pixma-lab`，不需要 token，也不依赖自建服务器。
- 当前为预览版时默认接受 prerelease；也可用 `--stable` / `--prerelease` 显式选择。
- `download` 会验证 zip 的 SHA-256 并检查压缩包结构；哈希不符立即删除并拒绝。
- 网络抖动、SSL 提前断开或响应体截断会自动退避重试；最终仍必须通过 SHA-256 校验。
- `install` 只支持可写目录中的便携 exe：下载、校验后把新 exe 暂存为 `.new`，由
  PowerShell 辅助进程在当前进程退出后换入，旧版本保留为 `pixma-lab.exe.bak`。
  安装后程序会退出，请重新启动新版验证：`.\pixma-lab.exe version`。
- **alpha.1 / alpha.2 的安装辅助脚本有缺陷，不能靠自身更新。** 如果正在用这两个旧
  预览版，请手动下载 alpha.3 或更新版本；从 alpha.3 起辅助脚本已修复。
- 源码运行（`python -m pixma_lab`）不能自替换，请用 `git pull`。

**实机验收：** `alpha.3 → alpha.4`、`alpha.4 → alpha.5`、`alpha.5 → alpha.6` 与
`alpha.6 → alpha.7` 均已通过真实 GitHub 自更新。更新后的 exe 哈希与
官方 Release 包内 exe 逐字节一致，旧版保留为 `pixma-lab.exe.bak`。完整记录见
[VERIFICATION.md](docs/VERIFICATION.md)。

所有命令均可加 `--json`（`version`、`doctor`、`devices`、`update check/download`）
便于脚本化。本地缓存/日志在 `%LOCALAPPDATA%\pixma-lab`；可用环境变量
`PIXMA_LAB_HOME` 覆盖，便于隔离测试。

## 安全边界

- 当前预览**不写打印机**。不要用来源不明的“清零工具”与它混用，也不要从非本仓库的
  Release 下载更新。
- 废墨计数器只是估计值。真正维护需要检查/更换废墨垫或接外置废墨瓶；只清零会让
  饱和的海绵继续吸墨，存在漏墨与腐蚀风险。
- `P10` 是 VH monitor error / B200，先按硬件故障排查墨盒、打印头、触点与逻辑板，
  不是计数器问题。详见 [Hardware ledger](docs/HARDWARE.md)。
- 写入功能的开发门槛写在 [AGENTS.md](AGENTS.md) 与 [SECURITY.md](SECURITY.md)：
  机型白名单、证据分级、EEPROM 备份、dry-run、单次写入预算、写后读回。任何一项
  不满足，就不进稳定或预览发布包。

## 开发

需要 Python 3.11+ 与 [uv](https://docs.astral.sh/uv/)；运行时零第三方依赖。

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest
uv run pixma-lab doctor
uv run pixma-lab devices --json
```

构建 Windows x64 预览包（须在 Windows 上运行）：

```powershell
uv run python scripts/build_release.py
# release/pixma-lab-windows-x64.zip
# release/SHA256SUMS.txt
```

版本、发布与自更新端到端验收见 [Release runbook](docs/RELEASE.md)。

## 项目结构

```text
pixma-lab/
├─ src/pixma_lab/        CLI、只读设备发现、GitHub 更新器
├─ tests/                不依赖打印机与网络的单元测试
├─ scripts/              发布构建与校验
├─ docs/                 路线图、架构、ADR、硬件/协议账本、发布手册
├─ captures/             抓包登记（原始抓包不入库）
├─ launcher.py           PyInstaller 入口
├─ pyproject.toml        PEP 621 元数据与工具配置
└─ .github/             CI、tag 发布、Dependabot、Issue/PR 模板
```

更细的分层与未来服务层设计见 [Architecture](docs/ARCHITECTURE.md)。

## 路线图摘要

1. **M0 工程地基**：仓库、CLI、测试、发布与自更新（当前预览）。
2. **M1 只读摸清维修模式**：正常机与 P10 机的 PID、端点、EEPROM 信息打印。
3. **M2 本机服务通信**：抓包对照、协议解析、只读废墨计数。
4. **M3 首个受控写入**：物理废墨处理 → 备份 → 单次复位 → 重启读回。
5. **M4 更多功能**：只读诊断、清洁、自检等逐项评估。
6. **M5 更好用**：图形界面、双语输出、可回滚更新体验。

详见 [docs/ROADMAP.md](docs/ROADMAP.md)。

## 贡献与研究伦理

欢迎真机只读报告、协议分析、测试与文档。**不要提交**未经验证的写入命令、原始
Canon 二进制/维修工具、破解程序、密钥、个人路径或未脱敏抓包。详见
[CONTRIBUTING.md](CONTRIBUTING.md) 与 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

只操作你拥有或获授权的设备；进入维修模式会改变打印机状态，写入 EEPROM 有损坏
风险。安全漏洞请按 [SECURITY.md](SECURITY.md) 私下报告。

## 许可证与致谢

本项目原创代码以 [MIT License](LICENSE) 发布。感谢并引用以下公开工作：

- [canon-megatank-reset](https://github.com/Jesssullivan/canon-megatank-reset)
  （Jess Sullivan；代码 zlib，文档 CC-BY-4.0）：G 系列维护协议逆向、抓包与安全门设计。
- [canon-g6000-win](https://github.com/Frelsi778877/canon-g6000-win)（zlib）：
  G6000 Windows 原生实现参考。
- Canon PIXMA MP280/MP287/MP288 服务参考手册与社区维修知识。

这些上游项目的真机结论只适用于其验证机型；Pixma Lab 不把 G 系列 PID、命令或加密
当作 MP288 的事实。第三方归属与范围说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
和 [prior-art.md](docs/research/prior-art.md)。

---

<p align="center"><sub>Made with care for repairable hardware. 不夸大，不盲写，每一步留下证据。</sub></p>
