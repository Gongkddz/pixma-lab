# AGENTS.md — pixma-lab

本文件是项目内 coding agent 的入口。先读“安全不变量”和“文档同步矩阵”，再动代码或打印机。
跨项目通用约定见工作区根 `AGENTS.md` 与 `~/.dsh/AGENTS.md`。

## 1. 项目定位

`pixma-lab` 是佳能 PIXMA MP288 的开源维修实验台。首个目标是恢复维修模式下的
USB 服务通信，验证废墨计数器读取与复位；随后探测喷头清洁、EEPROM 信息、
面板自检等可行功能。Windows 便携 CLI 是首个交付形态。

仓库：<https://github.com/Gongkddz/pixma-lab>

## 2. 安全不变量

1. **不盲写。** 任何 EEPROM/计数器写入必须建立在已捕获、已对照的协议证据上，
   并在写入前提供可恢复备份。禁止猜测请求码后直接对打印机试验。
2. **先处理物理废墨。** 废墨计数器复位只解除软件锁定，不能代替清理/更换废墨垫
   或外接废墨瓶。README 与 CLI 的帮助必须保留此警告。
3. **机型白名单。** 写入前校验 USB VID/PID、维修模式身份和表内机型；未知机型拒绝写入。
4. **写入预算。** 对同一台测试机一次只允许一个写入目标；写后必须重启并读回验证。
5. **测试机优先。** 正常机只用于只读基线；有故障的机器承担风险性写入试验。
6. **不携带私密数据。** 不提交密钥、个人路径、原始抓包中的无关数据、Canon 专有
   二进制或破解软件。第三方协议、代码与文档保留归属和许可证。
7. **P10 不是废墨错误。** MP288 的 `P10` 对应 VH monitor error / B200（打印头电压
   异常），`P07` 才是废墨满。不要把两者混为软件计数问题。

## 3. 目录与文件地图

| 路径 | 作用 | 入库 |
|---|---|---|
| `src/pixma_lab/` | 运行时源码：CLI、只读设备发现、GitHub 更新器 | 是 |
| `tests/` | pytest 单元测试（不需要连接打印机） | 是 |
| `scripts/build_release.py` | PyInstaller 构建、便携 zip、SHA-256 | 是 |
| `docs/ROADMAP.md` | 阶段、里程碑与退出条件 | 是 |
| `docs/HARDWARE.md` | 测试机台账、只读硬件事实 | 是（脱敏） |
| `docs/PROTOCOL.md` | 协议状态、抓包索引与已验证证据 | 是 |
| `docs/RELEASE.md` | 预览版发布与自更新验收流程 | 是 |
| `docs/releases/` | 各 tag 的 Release Notes | 是 |
| `docs/research/` | 公开资料调研与引用 | 是 |
| `captures/README.md` | 抓包目录说明 | 是 |
| `captures/private/` | 原始抓包/未脱敏数据 | 否 |
| `state/`、`secrets/` | 本地运行状态与凭据 | 否 |

## 4. 版本与发布

- 分支 `main` 为唯一发布分支。提交信息遵循 Conventional Commits 语义：
  `feat:`、`fix:`、`docs:`、`test:`、`build:`、`chore:`。
- 首个基线 tag 为 `v0.0.0`；预览 tag 使用 `v0.1.0-alpha.N` 这样的 SemVer。
- `pyproject.toml` 使用 PEP 440 规范形式（如 `0.1.0a1`），运行时
  `pixma_lab._version.__version__` 使用展示形式（如 `0.1.0-alpha.1`），测试保证二者一致。
- 推送 `v*` tag 触发 `.github/workflows/release.yml`：跑测试 → 构建 Windows x64
  便携包 → 生成 `SHA256SUMS.txt` → 创建 prerelease。发布产物不提交到源码树。
- 程序的更新源硬编码为 `Gongkddz/pixma-lab`。不要改成测试仓库；测试通过依赖注入或 mock 完成。
- 每次发布后按 `docs/RELEASE.md` 做：草稿/正式状态、资产和校验和核对；预览期至少做一次
  “旧预览版从 GitHub 更新到新预览版”的端到端验收。

## 5. 文档同步矩阵

| 改动 | 必须同步 |
|---|---|
| CLI 命令/选项 | `README.md`、`docs/ROADMAP.md` 对应状态、`CHANGELOG.md` |
| 更新器行为/资产名 | `docs/RELEASE.md`、`README.md`、`CHANGELOG.md` |
| 新硬件事实/故障码 | `docs/HARDWARE.md`、`docs/PROTOCOL.md`、相关研究笔记 |
| 依赖/构建方式 | `pyproject.toml`、`scripts/build_release.py`、`.github/workflows/*`、README |
| 新功能或安全门槛 | `AGENTS.md`、`SECURITY.md`、测试；必要时 `docs/adr/` |

## 6. 本地验证

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest
uv run pixma-lab doctor
```

仅构建：`uv run python scripts/build_release.py`。发布前必须确认构建产物在
`release/pixma-lab-windows-x64.zip`，且 `release/SHA256SUMS.txt` 与 zip 实际哈希一致。
