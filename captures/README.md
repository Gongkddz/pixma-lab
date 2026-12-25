# Capture index

原始抓包与未脱敏数据放在 `captures/private/`，该目录被 `.gitignore` 排除。
公开仓库只登记脱敏摘要、证据等级、哈希与结论，不提交原始 USB 抓包。

| ID | 日期 | 机器 | 动作 | 模式/VID:PID | 结果 | 原始文件 SHA-256 | 存放 |
|---|---|---|---|---|---|---|---|
| 2026-12-26-01 | 2026-12-26 01:18 | UNIT-B（P10） | 标准只读 `IOCTL_USBPRINT_GET_1284_ID` | 维修模式 `04A9:12FE` | 167 字节；前缀 `a7a7`；字段摘要见 `docs/HARDWARE.md`（PSE 脱敏） | `42501a4900ded036ee2df4be420cb3e7f2e4ee5cd51a3baa1ee1b661e0415281`（JSON 证据） | 本地 `captures/private/20261226-mp288-service-probe.json`，不入库 |

抓包前先读 `docs/PROTOCOL.md` 的只读计划与写入放行清单。任何写入尝试必须另有
专门的实验记录，不能把抓包和写入混在一起。
