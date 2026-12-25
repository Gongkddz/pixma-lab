# Verification log

> 只记录实际执行过的验证与真实失败，不把计划写成结果。最后更新：2026-12-26

## 环境

- 主机：Windows 11 x64，项目 `.venv` 使用 CPython 3.12.14（由 uv 管理）
- 仓库：<https://github.com/Gongkddz/pixma-lab>
- 已连接硬件（只读）：Canon MP280 series，普通模式 `04A9:1746`，MI_00/MI_01
- 更新源：公开 GitHub Releases（无 token）

## 本地质量门

| 检查 | 结果 |
|---|---|
| Ruff | 通过 |
| pytest | 38 passed（alpha.3 前运行；后续数量以 CI 为准） |
| 打包 exe `version --json` | 通过 |
| 真机只读 `devices` | 通过：3 个节点（复合父节点 + MI00 + MI01），未向打印机发命令 |

## alpha.1：发布、资产与下载

- 运行 `Release` 工作流 51816630065：成功（Windows runner，构建、哈希验证、发布）。
- Release `v0.1.0-alpha.1`：公开 prerelease；资产 `pixma-lab-windows-x64.zip`（9,273,870 字节）、
  `SHA256SUMS.txt`。
- 从 GitHub 下载 zip，实际 SHA-256：
  `cd86f5a574cb0fc0c972ace4676bed81e252fdb938e13d0c70d29f04d054cafb`，
  与 Release 的 `SHA256SUMS.txt` 一致。
- 解压后 `pixma-lab.exe version` 输出 `0.1.0-alpha.1`；`update check --json` 正确
  指向本仓库并返回 `has_update=false`。
- **失败**：alpha.1 的 `update download` 访问 GitHub 时遇到
  `SSL: UNEXPECTED_EOF_WHILE_READING`，退出码 1。`curl --retry` 下载同一资产成功，
  说明是瞬时传输问题；alpha.1 缺少重试。修复进入 alpha.2。

## alpha.2：下载重试与第一次自更新尝试

- 源码阶段新增重试后，`update download --json` 对真实 Release 成功：
  SHA-256 与 Release 一致，`checksum_verified=true`。
- 新增传输 EOF、响应体截断、重试耗尽三类测试；本地 38 项测试通过。
- 运行 `Release` 工作流 51817545577：成功（Actions v7，无 Node 20 告警）。
- 从 alpha.1 下载的 exe 运行 `update check --json`：识别到 `0.1.0-alpha.2`
  （`has_update=true`）。
- 运行 `pixma-lab.exe update install --yes`：命令输出下载、校验并准备更新，退出码 0。
- **失败**：等待后重新 `version` 仍为 `0.1.0-alpha.1`；目录留下 `pixma-lab.exe.new`，
  没有 `.bak`。安装日志：

  ```text
  helper started for pid
  ERROR: 无法将参数绑定到参数“Id”，因为该参数是空值。
  ```

  根因：`updater._write_update_helper` 生成的脚本使用了 `$OldPid` 却没有声明
  `param([int]$OldPid)`。由于脚本由正在运行的旧 exe 生成，alpha.1/2 都不能靠自身
  更新到修复版，需要手动下载 alpha.3+。

## alpha.3：辅助脚本修复的本地验证

- 生成脚本开头加入 `param([int]$OldPid)`；单元测试断言脚本头及换入步骤。
- 用真实 Windows PowerShell 对哑文件执行生成的脚本（旧 PID 不存在，立即进入换入）：
  - 退出码 0；
  - `pixma-lab.exe` 内容由 `old-exe` 变为 `new-exe`；
  - `pixma-lab.exe.bak` 保留 `old-exe`；
  - 日志记录 `helper started for pid 999999` 与 `updated to test-version`。

## alpha.3 → alpha.4：真实 GitHub 自更新验收

待本版发布后填写；计划使用从 GitHub 下载的真实 `alpha.3` exe，更新到
`alpha.4`，并核对版本、`.bak`、日志与第二次检查结果。

## 未验证 / 明确不做

- 未让任何打印机进入维修模式；未读取 EEPROM；未发送任何打印机写入命令。
- 未在 Linux 实机上验证 sysfs 枚举（仅有单元测试与 Ubuntu CI 的基础检查）。
- 未实现废墨清零、喷头清洁、EEPROM 备份等后续功能。
