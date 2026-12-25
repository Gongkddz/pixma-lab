# Roadmap

> 状态：`[x]` 已完成并验证，`[~]` 进行中，`[ ]` 未开始，`[!]` 被外部条件阻塞。
> 最后更新：2026-12-26

## 北极星

做一套**公开、可审计、可复现**的 MP288 维修工具：不只是把 `P07` 清零，而是
读懂它与电脑之间的服务通信，把能安全开放的能力都开放出来，并把不能安全做的
事明确说“不”。

## 当前事实

- 用户有两台 Canon PIXMA MP288：一台可正常打印，一台报 `P10`。
- `P10 = VH monitor error / B200`（打印头电压异常），不是废墨计数器满；废墨满为 `P07`。
- 本机只读枚举到一台佳能 MP280 系列，普通模式 `VID_04A9 PID_1746`。
- **尚未让任何打印机进入维修模式，亦未发送任何写入。**

## M0 — 可托付的工程地基（v0.1.0-alpha.1）

- [x] 独立 Git 仓库、MIT 许可证、首标签回退锚点。
- [x] README、治理、路线图、架构、硬件台账、协议账本、发布手册。
- [x] 零运行时依赖的 Python 3.11+ CLI 与单元测试。
- [x] 只读 Canon USB 设备枚举（Windows SetupAPI / Linux sysfs）。
- [x] 指向本仓库 GitHub Releases 的检查、校验下载与延迟自替换。
- [x] CI、tag 驱动的 Windows 预览构建与 prerelease 流程。

## M1 — 只读摸清维修模式

- [x] 只读监视工具 `pixma-lab watch --jsonl` 已实现并验证本机普通模式快照。
- [x] 在 `watch` 运行期间由用户按键，采集第一次维修模式重枚举窗口：`1746` 三节点 → 单一 `12FE`。
- [x] 记录两台机器身份：UNIT-B（P10）与 UNIT-A（正常机）均已确认并完成维修模式实测；
  两台机在维修模式同为 `12FE`，用私有 `eeprom-read` 区分，不公开序列号。
- [x] 在 UNIT-B 上执行维修模式按键序列，记录 LED、Windows 接入音与 USB 重枚举结果。
- [~] 记录维修模式身份：PID `12FE`、单一 `07/01/02` 接口、绑定 `usbprint.sys`、无需管理员打开；
  端点未单独枚举。
- [x] 记录 P10 测试机能否进维修模式：能（警告灯仍间歇闪 4 下），未写数据。
- [x] 取得 EEPROM information：官方 Service Tool v3400 的 `EEPROM Save` 与自研
  `pixma-lab eeprom-read` 均在 P10 读出 `MP280 V1.050 / D=020.7 / DF=00003`。
- [x] 形成第一份证据索引：`captures/README.md` 登记 IEEE-1284 只读证据（原始文件本地私有）。
- [~] UNIT-A 正常机已复现维修模式枚举、只读 `eeprom-read` 与受控清零读回；
  标准只读 `probe` 1284 请求尚未在 UNIT-A 单独记录。

**退出条件：** 能靠只读枚举与照片/日志可靠判断“现在处于维修模式”，且知道两台
机器各自至少一项只读输出。

## M2 — 建立本机服务通信与只读命令

- [x] 隔离获取并静态分析 Service Tool v3400（未入库）：已定位 vendor 传输帧头、
  成对 `0x8b/0x8c` 业务通道与 `EncComm*` 加密层。
- [x] 首次受控 Vendor GET-only 真机实验：`GET 0x8a 00 00` 三次稳定返回 20 字节
  `e790a7848ba005c17e2d4f56fcf49cd4b357b4e9`；`0x82/0x8c` 报错、`0x86` 空响应。
  仍未识别响应语义，未发 SET/未读 EEPROM。
- [x] 在 Windows 主机隔离目录运行官方工具并用 Frida 抓取 API I/O 与内部钩子
  （主人明确授权后，2026-12-26；原始证据保存在 gitignored 私有目录）。
- [x] 解析请求成帧、校验/加密与设备响应：确认 MP280 为 Type3（`0x40bef0`），
  已解密 32 个 EEPROM 块并与官方窗口对照。
- [x] 实现 Windows 原生服务通道：`mp280_protocol.py` + `eeprom-read`（只读）真机成功。
- [x] `pixma-lab probe`：识别维修模式并发送标准 IEEE-1284 只读标识；UNIT-B 实测成功。
- [x] 只读 EEPROM 已由 `pixma-lab eeprom-read` 提供（P10 与 UNIT-A 正常机均成功；
  UNIT-A 清零后的尾部无 NUL 边界也已修复）；尚未做 `status` 聚合命令。

**退出条件：** 至少两种只读值能在两台机器上重复且与官方/已知正确读数一致。

## M3 — 第一个受控写入：废墨计数复位

- [~] 正常机可正常使用（主人已用复印验证）；物理废墨垫检查/更换仍需在清零前提醒，
  软件复位不代替维护。
- [~] 每次清零前自动保存完整 EEPROM JSON 备份；配置恢复写入尚未实现/验证。
- [~] dry-run 发现 `Ink Absorber Counter` 的 Counter Value=50 会以 `cmd 0x0D
  payload 00 05` 发送（Clear 为 `00 00`），提示目标值写入可能可恢复 D；但换算、
  小数精度与副作用未验证，当前备份是 EEPROM Information 报告全量而非原始寄存器镜像。
- [x] 实现白名单（EEPROM model=MP280）+ 默认 dry-run + `--apply` 与 CLEAR/`--yes`
  双层确认 + 写前备份 + 单次写入预算 + 写后读回。
- [x] 健康正常机单次写入成功：D 53.1→0.0、DF 00000→01000；断电重启回普通模式 1746
  并正常复印一页，再进维修模式读回 D=0.2/DF=00499（复位持久化，增量来自复印）。
- [~] P10 同命令被官方 error 009 拦截（B200 其它故障），D 不变；失败模式已记录，
  真正的 EEPROM 恢复/回滚尚未实现。

**退出条件：** 一次可回滚的成功写入 + 证据链；不把“计数器归零”宣传成物理修复。

## M4 — 探索更多服务功能

按优先级评估，每项先只读后写入，并独立记入协议账本：

- [~] 型号/地区/固件/序列/服务/打印时间与 EEPROM 整表已读；打印页数/错误历史的
  字段含义仅部分掌握（见 HANDBOOK §8 字段词典）。
- [ ] 打印/诊断：Test Print、EEPROM Print、Nozzle Check、Integration Print、Auto Cleaning、CD-R/LF-Eject/Left Margin 图。
- [x] 保存：Save EEPROM information to computer 已由 `eeprom-read --json` 与
  `clear-counter` 自动备份实现（只读/备份）；**恢复写入尚未实现**。
- [ ] 喷头清洁：Deep Cleaning（消耗墨水；明确确认后）。
- [ ] 面板自检（Panel Check）与扫描相关只读参数。
- [ ] 校正：CD-R、LF/EJECT、Auto LF/EJ、Left Margin（仅在证据与安全流程充分时）。
- [ ] 明确排除默认实现：EEPROM Initialization、Machine Serial Number Clearing、Set Destination 等高危操作。
- [ ] 固件识别与兼容矩阵（不做未验证的固件刷新）。

## M5 — 面向普通用户的完整应用

- [ ] 更友好的 Windows 图形界面 / 双语 CLI 输出。
- [ ] 更新渠道：自动检查、显式确认、蓝绿式可回滚安装体验。
- [ ] 清晰报告“能修什么、不能修什么”，包括 P10/P07 分流诊断。
- [ ] 发布指南、硬件兼容列表、演示截图、社区测试案例。

## 不做什么

- 不伪造“已验证”的功能；未通前不发布写入按钮。
- 不分发佳能专有固件、Service Tool 或破解二进制。
- 不把清零当成废墨垫维护的替代品；不鼓励无人值守地连续清零。

- [x] 已真实验证 `cmd 0x0D` 目标档位写：payload 00 01→D=10.0/DF00009，
  00 05→D=50.0/DF00001（status00，仅 D/DF 变化）；每次尾部用 Clear 归零到
  D=0.0/DF=01000。0.1% 小数值不能通过此十个百分点入口精确恢复；其它 absorber/
  字段仍只读或 dry-run。
