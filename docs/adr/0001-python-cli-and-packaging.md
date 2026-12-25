# ADR-0001：Python CLI、零运行时依赖与 PyInstaller

- 日期：2026-12-26
- 状态：Accepted

## 背景

需要快速迭代 USB 抓包分析、协议建模和真机试验，同时让 Windows 用户无需装
Python 就能运行预览版。已有开源先例分别使用 Python/pyusb（G 系列 Linux 项目）
和 C#（G6000 Windows 移植）。

## 决定

1. 语言用 Python 3.11+，首个形态为命令行程序。
2. 当前发布版本运行时零第三方依赖，只用标准库；未来 USB 依赖以可选 extra 引入，
   不让基础更新器/设备枚举被驱动库绑死。
3. Windows 便携包使用 PyInstaller `--onefile --console`。
4. 模块边界按 `devices / updater / cli` 拆分；协议层后续单独加入。

## 备选与不选理由

- **直接复用 C# G6000 工具**：协议是 G 家族，不能用于 MP288；只能作为参考。
- **现在就做 GUI**：真机能力未验证，UI 会掩盖证据不足；先 CLI + JSON，后续加 GUI。
- **Rust/Go 重写**：团队熟悉度与快速试验效率不如 Python，目前瓶颈在协议不在运行速度。

## 后果

- 单文件 exe 首次启动稍慢、体积约十几 MB；可接受。
- PyInstaller 需按 Python 版本持续验证；CI 在 Windows 上构建与真机验收。
- 后续若 pyusb/libusb 必须成为核心依赖，应记录独立 ADR，不静默加入。
