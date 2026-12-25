# Security & hardware safety

## Reporting a vulnerability

请通过 GitHub Security Advisories 私下报告安全问题，不要公开贴出可利用细节或
个人打印机标识。维护者会在确认后协调披露。

## Hardware safety model

- **受控写入仅限 `clear-counter`。** 默认是只读 dry-run；必须显式 `--apply` 并在终端输入
  `CLEAR`（或 `--yes` 用于自动化），才会发送一条固定的 Clear Ink Counter（Main）命令；
  写入前自动保存 EEPROM 备份，单次写入、不重试、写后读回。`eeprom-read`/`devices`/
  `update` 等其它命令仍只读；`update` 只从本仓库 GitHub Releases 下载并校验预览包。
- 后续写入功能必须遵守 `AGENTS.md` 的“安全不变量”：机型白名单、只读证据、
  EEPROM 备份、单次写入预算、重启读回。
- 复位废墨计数器并不清空废墨垫。若海绵已饱和，继续打印可能导致漏墨并腐蚀电路。
  请先更换/清理废墨垫或接外置废墨瓶。
- **MP288 `P10` 不是废墨错误。** 它对应 VH monitor error / B200（打印头电压异常），
  不要用计数器复位来处理；`P07` 才对应废墨满。
- 更新包的完整性依赖 GitHub Releases 与 `SHA256SUMS.txt`。下载后程序会校验
  SHA-256；如校验失败会拒绝安装。只从本仓库 Releases 获取预览程序。
