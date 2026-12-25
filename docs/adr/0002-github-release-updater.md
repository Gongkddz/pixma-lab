# ADR-0002：GitHub Releases 单一更新渠道与延迟自替换

- 日期：2026-12-26
- 状态：Accepted

## 背景

用户要求预览程序内置检查更新与下载更新能力，并指向自己的 GitHub 仓库；
本地与云端双备份。Windows 上运行中的 exe 会被锁定，不能直接覆盖自身。

## 决定

- 固定仓库 `Gongkddz/pixma-lab`，通过公开 GitHub API 查询 Releases；无 token、无自建服务端。
- 资产名固定为 `pixma-lab-windows-x64.zip`，配 `SHA256SUMS.txt`；必须校验哈希才可安装。
- `update check`、`update download`、`update install` 分层；默认预览版接受 prerelease。
- 自替换用 PowerShell 辅助脚本等待旧 PID 退出，再同目录换名并保留 `.bak`。
- 只支持从可写目录运行的冻结 exe；源码模式明确拒绝自动替换。

## 后果

- 不需要 PAT，受 GitHub 匿名 API 限流约束；失败时给出明确提示。
- 首次联网只用于更新检查/下载，`devices`、`doctor` 离线可用。
- 便携包不能放在 `Program Files` 等只读目录使用自更新（会明确报错）。
- 安装后需重新启动程序；这是为了不在 CLI 退出后擅自弹出新进程。
- 通过 GitHub Actions tag 工作流构建发布，避免手工拼包漂移。
