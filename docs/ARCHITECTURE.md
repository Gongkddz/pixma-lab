# Architecture

## 1. 当前交付形态

`pixma-lab` 是一个 Python 3.11+ 的 Windows/macOS/Linux 通用包，Windows 预览版
由 PyInstaller 打包成单文件 CLI。当前运行时**零第三方依赖**，方便审计、离线运行，
也为后续实验依赖隔离留出空间。

```text
src/pixma_lab/
  _version.py      版本单一来源（展示形式）
  cli.py           参数解析、人类可读与 JSON 输出
  devices.py       跨平台只读设备模型与解析
  _windows_usb.py  SetupAPI 只读枚举（ctypes，无第三方依赖）
  updater.py       GitHub Releases 查询、SemVer、校验下载、延迟自替换
  paths.py         本地数据目录与运行形态（冻结 exe / 源码）
```

### 已实现（v0.1.0-alpha.1）

- `devices`：Windows 用 SetupAPI 枚举当前在线 USB 设备；Linux 读 sysfs；
  只展示或筛选 Canon `VID_04A9`，并推断普通/维修/未知模式——**推断**不代表真实协议握手。
- `doctor`：本地环境自检，不发起网络请求。
- `update`：与固定仓库 `Gongkddz/pixma-lab` 的 Releases 交互。
- `version`：输出版本、仓库与运行形态。

### 尚未实现

- 服务模式 USB 传输层、会话握手、任何读/写命令、GUI。`docs/PROTOCOL.md` 是唯一
  的协议事实账本，代码不得比账本更“勇敢”。

## 2. 设备发现

- Windows：`SetupDiGetClassDevsW(DIGCF_PRESENT | DIGCF_ALLCLASSES)` → 枚举在线
  `USB\VID_xxxx&PID_xxxx[&MI_nn]\...` 实例 → 读友好名。只读，不需要管理员。
- 已知普通模式：`04A9:1746`（MP280 series / MP28x，本机已见）。
- 服务模式 PID、接口和端点**必须由真机重枚举实测**，禁止从 G 系列照抄。
- Linux：`/sys/bus/usb/devices/*/idVendor` 等只读文件。

## 3. 更新器

### 渠道与版本

- 仓库常量：`Gongkddz/pixma-lab`，不读写用户配置、不携带 token。
- `GET /repos/Gongkddz/pixma-lab/releases?per_page=30`；忽略 draft。
- SemVer 完整比较主/次/修与 prerelease 标识。当前版本是 prerelease（如
  `0.1.0-alpha.1`）时默认接受 prerelease；稳定版默认只看正式版。
- 从所有合格 Release 中按版本号取最高，而不是相信列表顺序。

### 资产约定

| 资产 | 用途 |
|---|---|
| `pixma-lab-windows-x64.zip` | 便携包，根目录含 `pixma-lab.exe` 及 README/LICENSE 等 |
| `SHA256SUMS.txt` | 标准 `sha256␠␠filename` 文本，必须包含 zip |

`update download` 只下载并校验；`update install` 校验后准备新 exe，并派生
一个 PowerShell 辅助脚本。辅助脚本等待当前进程退出，将旧 exe 移为
`pixma-lab.exe.bak`，把同目录预放的 `.new` 改名为 `pixma-lab.exe`，失败时尝试回滚。
因此自替换仅支持从可写的便携目录运行的冻结 exe；源码运行请用 `git pull`。

### 数据目录

优先级：`PIXMA_LAB_HOME` 环境变量 → Windows `%LOCALAPPDATA%\pixma-lab`
→ 其他系统 `$XDG_STATE_HOME/pixma-lab` 或 `~/.local/state/pixma-lab`。
只存下载缓存、日志和未来备份，不存凭据。

## 4. 未来服务层（设计约束，未实现）

- `transport`：字节收发 + 超时 + 设备身份绑定，无业务语义。
- `protocol`：命令成帧、校验/会话；每条命令附“证据等级”（手册/抓包/真机读回）。
- `operations`：读废墨、读 EEPROM、清洁等；写操作必须通过安全门。
- `safety`：机型白名单、干跑、完整备份、写入预算、写入前后读回、可恢复日志。
- 平台实现可先用 Windows `DeviceIoControl` 走 `usbprint.sys` vendor control；
  这只是待验证候选，不是承诺。若需要 libusb/WinUSB 驱动替换，必须单独评估风险，
  不默认要求用户改系统驱动。

## 5. 设计决定

- [ADR-0001：Python CLI、零运行时依赖与 PyInstaller](adr/0001-python-cli-and-packaging.md)
- [ADR-0002：GitHub Releases 单一更新渠道与延迟自替换](adr/0002-github-release-updater.md)
- [ADR-0003：证据优先的协议开发与写入安全门](adr/0003-evidence-gated-protocol.md)
