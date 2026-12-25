# AGENTS.md — pixma-lab

本文件是项目内 coding agent 的入口。**先按“优先阅读顺序”读文档，再读安全不变量、
目录地图和文档同步矩阵，然后才动代码或打印机。**
跨项目通用约定见工作区根 `AGENTS.md` 与 `~/.dsh/AGENTS.md`。

## 0. 优先阅读顺序（新会话/新 agent 必读）

1. **[HANDBOOK.md](HANDBOOK.md)** —— 唯一的工具书入口：已验证协议、EEPROM 字段词典、
   官方 Service Tool 功能矩阵、Frida 实验方法、踩坑记录、2 分钟接手清单。
   先读 §0–§10，再决定要不要碰打印机。
2. **本文件 (AGENTS.md)** —— 硬约束、目录地图、文档同步矩阵。
3. [README.md](README.md) —— 产品能做什么、下载与运行、安全边界。
4. 最新证据：**[docs/PROTOCOL.md](docs/PROTOCOL.md)** 最新段 +
   **[docs/VERIFICATION.md](docs/VERIFICATION.md)** 最新段 + [docs/HARDWARE.md](docs/HARDWARE.md)
   （先看 `devices` 的实际输出，不假设当前接的是哪台机器）。
5. 需要动某个命令时再读源码：[mp280_protocol.py](src/pixma_lab/mp280_protocol.py)、
   [windows_usbprint.py](src/pixma_lab/windows_usbprint.py)、[cli.py](src/pixma_lab/cli.py)；
   更细的静态逆向在 [docs/research/v3400-static-analysis.md](docs/research/v3400-static-analysis.md)。

**证据冲突规则**：最新、可重复的真机读回与测试向量 > `VERIFICATION.md`/`PROTOCOL.md`
的已验证记录 > `HANDBOOK.md` > 旧研究笔记 / 旧发布记录。发现冲突要立即更新文档，
不要只改代码。`HANDBOOK.md` 是叙事与工具书，`PROTOCOL.md`/`VERIFICATION.md` 是追加式
证据账本；不要用旧账本的“当时状态”覆盖最新已验证事实。

## 1. 项目定位与当前状态

`pixma-lab` 是佳能 PIXMA MP280/MP288 的开源、可审计、证据优先维修实验台。它同时
承担两件事：**可运行的工具**（当前 Windows 便携 CLI，未来现代化 GUI）与
**公开的研究工具书**（让后来者不用从零猜）。仓库：<https://github.com/Gongkddz/pixma-lab>

当前预览：`v0.1.0-alpha.10`（2026-12-26）。

**已真机验证并实现：**

- `devices` / `watch` / `doctor`：只读设备枚举、变化监视、自检。
- `probe`：只对维修模式发送标准 1284 只读请求。
- `vendor-read`：只发送固定 `GET 0x8a 00 00` 原始读取。
- `eeprom-read`：握手 → `0x82` 会话关键字 → seed → 固定 selector `0x10` / query `0x15`
  → 解密 32 个 20B 块 → 完整 EEPROM 文本（含 `D_percent` 等字段）。
- `clear-counter`：受控的 Clear Ink Counter Main（固定 `cmd 0x0D payload 0000`）。
  默认只读 dry-run；`--apply` + 终端输入 `CLEAR`（或显式 `--yes --apply`）才写；
  写前自动保存完整 EEPROM JSON 备份，单次写入、不重试、写后立即读回。
- 健康正常机 D `53.1 → 0.0`，DF `00000 → 01000`；断电重启回普通模式并复印一页正常，
  再进维修模式 D=`0.2`（复印耗墨）、DF=`00499`，清零持久化。

**尚未实现/未验证（不要假定存在）：**

- 其他 EEPROM/配置写入、校准、清洁、打印诊断、喷头/传感器功能；没有通用恢复/回滚
  写入（目前备份只能作为证据或人工恢复资料）。
- 完整 Service Tool 功能重写、现代化 GUI、跨机型支持（只对 MP280/MP288 family 的
  Type3 路径做了真机验证；Type1/Type2 仅静态/候选）。
- P10 的 Clear 因 `error 009`（B200 等其它故障）被打印机拒绝，不是已验证成功；
  Ink Sensor / Head Temp Sensor 在 P10 上为 `Error 002` 且无任何 vendor SET。

详细协议、字段与功能矩阵见 [HANDBOOK.md](HANDBOOK.md)。

## 2. 安全不变量（所有 agent/贡献者必须遵守）

1. **不盲写。** 任何 EEPROM/计数器写入必须来自已捕获、已对照的协议证据，并有测试向量。
   当前**唯一**允许的打印机写入路径是 `clear-counter` 内部的固定 `cmd 0x0D payload 0000`；
   不得通过修改参数、脚本或调试工具把它变成通用写入口。
2. **写入门槛。** 新增/修改写功能必须：白名单（当前 EEPROM `model == MP280`）、
   维修模式身份、默认 dry-run、显式 `--apply` + 二次确认（终端 `CLEAR` 或自动化
   `--yes --apply`）、写前完整 EEPROM 备份、单次写入预算、不重试、写后立即读回、
   断电重启再读回。写入失败要保留失败日志，不得自动重试或盲目换命令。
3. **物理废墨优先。** 清零只解除软件计数锁定，不代替清理/更换废墨垫或外接废墨瓶；
   README、CLI 帮助、HANDBOOK 必须保留警告。
4. **双测试机与回归可用。** 主人授权 P10 故障机与一台正常机做测试；正常机必须测试后
   仍能正常使用。测试结束（或不再需要维修模式）时把正常机断电重启回普通
   `04A9:1746`，不要让它留在维修模式。
5. **设备身份先确认。** 两台机器在维修模式下都枚举为 `04A9:12FE`。不能凭 PID 猜现在
   接的是哪台；先 `devices --json`，再用只读 `eeprom-read --json` 的私有输出识别序列号/
   D 值/机型，或询问主人。公开文档/测试不得写真实序列号或实例标识。
6. **P10/错误码边界。** MP288 `P10` 是 VH monitor error / B200（打印头电压异常），
   `P07` 才是废墨满。官方 `error 009` = 打印机还有其它故障（P10 的 B200 符合），
   不是协议/实现失败；`Error 002`（Ink Sensor/Head Temp Sensor）是工具本地能力拒绝，
   无 vendor 帧。不要对故障机反复重发写入。
7. **不携带私密数据。** 不提交密钥、个人路径、真实序列号/Instance ID、`PSE` 原值、
   原始抓包、Canon 专有二进制或破解软件。公开测试使用合成文本/脱敏向量；真实原始证据
   只放 gitignored 的 `captures/private/`、`state/`。
8. **第三方工具。** 官方 Service Tool v3400 只作为**已获主人明确授权时的主机实验对
   照工具**，放在 gitignored 的 `state/host-capture/`，绝不提交/分发二进制。运行前仅做
   静态导入/行为检查与哈希记录；这些检查不是“绝对安全”的证明，不要把它当作通用默认行为。
9. **不要再绕 VM 支线。** 本项目已知：Windows Sandbox 在当前预览构建上反复
   vGPU/HNS 失效，WSL 内 QEMU 无 /dev/kvm，已清理。对已有授权的官方工具实验，直接用
   主机 + Frida（见 HANDBOOK §10）是有效路径；只有在确实要运行完全未知二进制/主人明确
   要求隔离时再考虑隔离环境。
10. **不擅自打印/清洁/校准。** Test Print、Nozzle Check、Cleaning、Deep Cleaning、
    Panel Check、校准页等可能耗墨/进纸/改校准；除非有明确授权与证据，不点击、不实现。
    读取/检查前先看 HANDBOOK 的功能矩阵状态。

## 3. 目录与文件地图

| 路径 | 作用 | 入库 |
|---|---|---|
| `HANDBOOK.md` | **工具书 + 实验手册 + 踩坑记录**（事实/未知/接手清单） | 是 |
| `README.md` | 产品首页、快速开始、功能表、安全提醒 | 是 |
| `CHANGELOG.md` | Keep a Changelog；每版新增/验证/修复 | 是 |
| `AGENTS.md` | 本文件：硬约束、优先阅读、目录、文档矩阵 | 是 |
| `SECURITY.md` | 安全模型与写入边界 | 是 |
| `CONTRIBUTING.md` | 贡献流程与硬件测试伦理 | 是 |
| `docs/PROTOCOL.md` | 协议证据账本（已验证/候选/负结果） | 是 |
| `docs/VERIFICATION.md` | 真实实验记录、读回、哈希、发布验收 | 是 |
| `docs/HARDWARE.md` | 测试机台账、硬件/服务模式事实 | 是（脱敏） |
| `docs/ARCHITECTURE.md` | 当前架构、模块边界、安全层 | 是 |
| `docs/ROADMAP.md` | 阶段/里程碑/未解问题 | 是 |
| `docs/RELEASE.md` | 预览版发布与自更新验收流程 | 是 |
| `docs/releases/` | 各版本的 Release Notes | 是 |
| `docs/research/` | 公开资料调研、v3400 静态逆向笔记 | 是 |
| `docs/adr/` | 设计决定记录 | 是 |
| `docs/assets/`, `docs/banner`等 | 文档徽章/占位图 | 是 |
| `src/pixma_lab/` | Python 运行时：CLI、设备、USBPRINT、Type3 协议、更新器 | 是 |
| `src/pixma_lab/mp280_protocol.py` | **权威协议实现**：seed/envelope/Type3/EEPROM/清零 | 是 |
| `src/pixma_lab/windows_usbprint.py` | SetupAPI、标准1284、Vendor GET0x8a | 是 |
| `tests/test_mp280_protocol.py` | 真实捕获向量 + 加密/envelope/解析测试 | 是 |
| `tests/` 其他 | CLI/devices/monitor/updater/usbprint/version 单测 | 是 |
| `scripts/build_release.py` | PyInstaller 构建、zip、SHA-256 | 是 |
| `captures/README.md` | 公开抓包目录说明 | 是 |
| `captures/private/` | 原始抓包、截图、私有 JSON、参考仓库（gitignored） | 否 |
| `captures/private/third-party/` | 反编译结果、静态分析脚本、私有探针（gitignored） | 否 |
| `state/` | 临时输出、Frida/官方工具运行目录、实验 JSON、备份（gitignored） | 否 |
| `secrets/` | 凭据（永不入库） | 否 |
| `%LOCALAPPDATA%\pixma-lab\backups\` | `clear-counter` 写前备份与结果（或 `PIXMA_LAB_HOME`） | 否（用户本机） |

运行产物 `release/`、`dist/`、`build/` 不入库。`captures/private/` 与 `state/` 即使
本地存在也不代表公开仓库包含它们。

## 4. 实验与新功能开发流程

**先查现成资料，再捕获验证，最后实现**；不要重走已排除的坑（详见 HANDBOOK §10.6）。

1. **查表**：HANDBOOK 功能矩阵/PROTOCOL 是否已有该按钮、命令码、负结果（例如 P10
   error 009、Ink/Head Temp Sensor error 002）。未知则登记假设。
2. **只读优先**：能用 `devices`、`probe`、`eeprom-read` 得到的先只读；先保存基线。
3. **官方工具对照**（仅在主人授权时）：使用 `state/host-capture/` 的 x86 Frida
   17.32.3 + `hook.js`/`all4-hook.js` 捕获；先 logging-only，确认会写的按钮改
   `dryrun-hook.js` 拦截。关键细节（Module 基址 RVA、Frida 17 API、stdout 刷新、路径
   引号、不能二次 attach）见 HANDBOOK §10.2–§10.4。
4. **解密还原**：从日志第一个 `0x82` 响应算 seed → `decrypt3` → block 表/env 还原
   frame/payload；新命令先确认 cmd 和参数，而非猜。
5. **纯函数 + 真向量测试**：新增进 `mp280_protocol.py`、`tests/test_mp280_protocol.py`；
   公开测试用合成/脱敏数据。
6. **写入试验**：先 dry-run/拦截；实现或手动单次写前必须备份；正常机主测试并读回；
   不得自动重试；异常先看 status/官方 UI 再判断。
7. **写证据**：原始 JSON/哈希给私有；更新 HANDBOOK/PROTOCOL/VERIFICATION/ROADMAP；
   失败/负结果同样保留。
8. **发布**：见 §5；每次发布后核对 GitHub Release 资产/哈希/版本与更新检查。

**不要**在未验证前给 CLI 加“万能命令/payload 参数”；当前 CLI 没有任意 vendor
读写参数。不要直接调用私有 `clear_main_counter()` 绕过 CLI 安全门做常规测试。

## 5. 版本与发布

- 分支 `main` 是唯一发布分支；Conventional Commits：`feat:`、`fix:`、`docs:`、
  `test:`、`build:`、`chore:`。一次提交只做一件事。
- 代码或安全门槛变化必须同步升版本：`pyproject.toml` 用 PEP 440（如 `0.1.0a9`），
  `src/pixma_lab/_version.py` 用展示形式（`0.1.0-alpha.9`）；测试保证一致。
- 纯文档提交（仅 docs/README/HANDBOOK/CHANGELOG）可不 bump、不打新 tag；直接推 main。
  发布时打 tag `v0.1.0-alpha.N` 并 push main + tag；`.github/workflows/release.yml`
  会跑 lint/test → 构建 Windows x64 zip → `SHA256SUMS.txt` → prerelease。
- 更新器源硬编码 `Gongkddz/pixma-lab`，不要改成测试仓库；走依赖注入/mock。
- 发布后按 `docs/RELEASE.md` 核对：prerelease 状态、资产 SHA-256、包内 exe 版本与
  哈希、`update check --json`、包内新命令的 dry-run；预览期按流程做旧→新自更新验收
  （如果该版本改了自更新/打包行为必须做）。
- 发布产物不提交源码树；真实设备序列号/私有抓包永远不进 Release。

## 6. 文档同步矩阵

| 改动 | 必须同步 |
|---|---|
| 新协议发现 / 候选命令 / 失败实验 | `HANDBOOK.md` 对应章节、`docs/PROTOCOL.md`、`docs/VERIFICATION.md`、必要时 `docs/research/` |
| 硬件/测试机事实变化 | `docs/HARDWARE.md`、`HANDBOOK.md` §2/字段表、`docs/ROADMAP.md` |
| CLI 命令/选项/输出 | `README.md`、`HANDBOOK.md` 对应命令/安全节、`docs/ROADMAP.md`、`CHANGELOG.md`、`tests/` |
| 写入门槛/安全策略 | `AGENTS.md`、`SECURITY.md`、`README.md`、`HANDBOOK.md`、`tests/` |
| 依赖/构建/打包方式 | `pyproject.toml`、`scripts/build_release.py`、`.github/workflows/*`、`README.md` |
| 更新器行为/资产名 | `docs/RELEASE.md`、`README.md`、`CHANGELOG.md` |
| 新增文档或导航入口 | `README.md` 链接、本文件目录、必要时 `HANDBOOK.md`、`CHANGELOG.md` |
| 发布/验收 | `CHANGELOG.md`、版本两处、`docs/VERIFICATION.md`（资产哈希/包内验证）、必要时 `docs/releases/` |
| 公开文档卫生 | 不写真实序列号/Instance ID/`PSE` 原值、本地用户名/绝对路径、未脱敏日志 |

## 7. 本地验证

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest
uv run pixma-lab doctor
```

当前基线：Ruff 通过、63 项 pytest（含真实捕获向量与 envelope 测试）；不需要连接
打印机或 GitHub 网络。若本机已有 `.venv`，也可用 `.venv/Scripts/python.exe -m pytest`。
仅构建：`uv run python scripts/build_release.py`，发布前确认
`release/pixma-lab-windows-x64.zip` 的 SHA-256 与 `release/SHA256SUMS.txt` 一致。
在没有证据前，**测试不得发送真实 vendor 写命令**；真机命令仅手动运行并先读回备份。

## 8. 现场状态获取与交接清单

1. 先运行 `uv run pixma-lab devices --json`，确认当前连接模式（`1746` 普通或 `12FE` 维修）；
   不要假设当前是 P10 还是正常机——两机维修模式 VID/PID 相同。
2. 维修模式先只读识别：`uv run pixma-lab eeprom-read --json`；真实序列号只留本地/私有。
3. 当前正常机在用完后要断电重启回 `1746`；不要留维修模式，不要忘记读回确认 D 持久化。
4. 任何新发现写入 HANDBOOK/PROTOCOL/VERIFICATION，提交并 push；下一位 agent 依赖这些
   文档而不是对话记忆。
