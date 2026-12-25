# Protocol evidence ledger

> 事实与猜测分开写。只有这里标为“已确认”的才允许进入已验证功能。
> 最后更新：2026-12-26

## 证据等级

- **E0 公开资料**：手册或他人公开结果，尚未在本项目机器复现。
- **ER 静态逆向**：对已知可用工具做离线 PE/反汇编得到的证据；未执行工具、未验证到设备。
- **E1 本机只读观察**：枚举/描述符/面板信息，不修改状态。
- **E2 本机抓包**：有原始文件与 SHA-256 的记录。
- **E3 真机读写验证**：重启后可重复读回，且有备份/回滚。

## 当前状态

> **阅读提示（2026-12-26 更新）**：下表是早期只读/静态阶段的**历史快照**，其中一些
> “未知 / 未取得 / 未验证”已被后续实验解决（Type3 加密、EEPROM 读取、D 值、健康机
> Clear Main、重启读回均已验证）。请以本文件后面的
> “已验证：MP280 v3400 Type3 只读 EEPROM 会话”“已验证：Clear Ink Counter Main”
> 以及 [HANDBOOK.md](../HANDBOOK.md) §6–§9 为当前事实；表格仅用于回看证据演进。

| 项目 | 状态 | 等级 | 备注 |
|---|---|---|---|
| MP288 普通模式 PID | 已见 `04A9:1746`（MP280 series） | E1 | Windows USB 枚举，接口 MI_00/MI_01 |
| 普通模式接口/驱动 | 复合设备 REV_0005；MI00 `ff/00/ff` → usbscan；MI01 `07/01/02` → usbprint | E1 | PnP 只读；历史 Unknown 节点不计入 |
| 维修模式 PID / 接口 | **`04A9:12FE`**；单一 printer-class 接口 `07/01/02` | E1 | UNIT-B P10 实测；友好名 `Canon Device`，REV_0005 |
| 维修模式端点 | 未单独枚举 | — | 需后续描述符/USBPcap 观察；不能从 G 系列照搬 |
| 维修工具进入的按键序列 | 5 次 Stop/Reset 成功 | E1 | 01:17:16 移除 1746 三节点 → 01:18:05 出现 12FE；UNIT-A 待复现 |
| 维修模式驱动/访问 | 绑定 `usbprint.sys`；无需管理员可打开设备接口 | E1 | `CreateFile` + DeviceIoControl 只读成功 |
| 标准 IEEE-1284 标识 | 167 字节响应，2 字节前缀 `a7a7` + ASCII；MFG Canon / MDL Device / DES Canon Device / VER 1.050 / STA 10 / HRI CHN / PDR 7 | E1 | `IOCTL_USBPRINT_GET_1284_ID (0x220034)` 标准只读；证据 SHA-256 `42501a49…5281` |
| Vendor GET `0x8a 00 00` | 3 次一致返回 20 字节且 `ok=true`；`0x8a` 为只读方向 | E1 | IOCTL `0x22003c`，输入仅 3 字节头、无 SET；响应 `e790a7848ba005c17e2d4f56fcf49cd4b357b4e9`；私有原始 JSON SHA-256 `b4fc473b…7a33`；尚未知响应含义 |
| Vendor GET 其他命令 | `0x82/0x8c` 返回 Win32 31，`0x86` 成功但 0 字节 | E1 | 同 IOCTL、仅 GET 头 `cmd 00 00`；未试任何 SET；私有 JSON 在 `captures/private/experiments/` |
| Vendor 握手 `SET 0x81` → `GET 0x82` | 工具静态调用的顺序在 P10 上成功：SET `81 00 00 03` ok；随后 GET `82 00 00` 返回 3 字节 `338ef7` | E1 | 仅这一次通信模式 SET（payload 03，非 EEPROM/计数器写入）；私有 JSON SHA-256 `fad05cda…8f16`；`0x8a` 仍返回原 20 字节；之后未继续发 SET |
| 握手模式保持 | 重新打开设备、不再发 SET，GET `82 00 00` 仍返回同一 `338ef7` | E1 | 说明握手状态在维修模式会话内保持；后续 GET-only `0x86` 空、`0x8c` error31、`0x8a` 仍为原 20 字节；JSON SHA-256 `e6bad477…e7ab` |
| 加密 0x85 候选实验 | 两版 selector（`10` payload `0000` / `077c`）+ `0x26` query 的 SET 均 USB 层成功；GET `0x86` 持续空 | E1 | functor2/3 编码器已用公开 G6020 GT 逐字节验证；但 P10 无业务回复，绑定 seed/selector 语义/0x26 是否回复仍未确认；未做 EEPROM 读写；JSON SHA-256 `2d61fc73…0af0`、`206e8befe…d4d7` |
| 只读文本 Ioctl `0x16000c` | 成功返回 166 字节 ASCII，内容为无前缀的设备标识（含 `VER:1.050`） | E1 | 无输入缓冲、只读；私有 JSON SHA-256 `2be26db6…9c53`；说明 `0x408900/0x408ff0` 的文本路径可用；未发 SET |
| 业务加密层 | 已识别 `EncCommService` / `EncCommModeInPTT` / `EncDB*` | ER | 尚未还原完整命令映射；已发过通信模式 SET 0x81 及两组 0x85 加密候选（均无业务回复），未做 EEPROM/计数器写入 |
| EEPROM information 打印 | 手册有，但需 Service Tool；非面板菜单直接按键 | E0 | 未执行；D 值仍未取得 |
| Service Mode 功能集合 | 打印/EEPROM 保存/深度清洁/计数器清除/面板检查/校正/高风险初始化等 | E0 | 见 `HARDWARE.md` 功能地图；具体命令与可用性未验证 |
| 废墨 D 值/PS 值位置与编码 | 未知 | — | G 系列协议求解方法可借鉴，寄存器地址不可照搬 |
| 废墨复位命令/提交语义 | 未知 | — | 未尝试，未实现 |
| 额外服务命令 | 未探测 | — | 路线图 M4，先只读 |

## M1 问题核对

1. 当前在线的是 UNIT-A 还是 UNIT-B？→ **UNIT-B（P10）**，用户确认。
2. 按 MP288 按键序列后 LED/USB 如何？→ 5 次序列成功；Windows 接入提示音；电源灯亮，
   警告灯间歇闪 4 下；USB 从 `1746` 三节点重枚举为单一 `12FE`（时间线见上）。
3. 维修模式下绑定什么驱动？→ `usbprint.sys`，单一 `07/01/02` 接口，无需管理员可打开。
4. 不按工具按钮能否打印 EEPROM？→ 手册要求连接电脑上的 Service Tool；没有证据表明
   MP288 能用面板按键选 EEPROM 打印；不盲试。D 值仍未取得。
5. UNIT-B 在 P10 下能否进维修模式？→ **能**（USB 已证实），尽管警告灯仍间歇闪 4 下。
   尚未确认 P10 故障是否影响后续 Service Tool 功能。

## 抓包计划（M2 前）

1. 给测试机贴标签，记录当前故障；准备可回滚的测试环境（建议 Linux usbmon 或隔离 Windows VM）。
2. 正常模式先留一份空载枚举记录。
3. 运行 `pixma-lab watch --jsonl captures/private/...jsonl` 后按维修模式组合键；先记录
   USB 节点新增/移除、时间戳与当前 `devices --json`，只进行“枚举 + 描述符读取 +
   EEPROM 信息打印”，留原始抓包与哈希。
4. 取得一份已知可用工具对 MP288 的只读交互作为对照；没有对照前不猜测写入。
5. 每次抓包在 `captures/INDEX.md` 登记：日期、机器、动作、结果、原始文件 SHA-256、存放位置。

## 写入放行清单

- [ ] 目标机型与维修模式 PID 已确认，非目标拒绝逻辑有测试。
- [ ] 至少三次可重复的修前读取，且与机身打印值一致。
- [ ] 已取得完整 EEPROM 或等价配置备份，做过恢复演练。
- [ ] 已知修后计数器应为何值、如何提交（即刻/按下电源键/重启）、如何读回。
- [ ] 测试机物理废墨已处理。
- [ ] 实现 dry-run、确认、单次写入预算、写入日志、失败回滚并在测试机通过。

## 原始数据规则

- 原始抓包放 `captures/private/`（不入库）。公开仓库只放脱敏摘录、哈希与结论。
- 抓包可能含设备序列号；公开前需要遮蔽并说明处理方式。

## 已确认：MP280 v3400 Type3 只读 EEPROM 会话（alpha.8）

证据级别 **E1 + 官方工具对照**（P10，04A9:12FE）。

1. `SET 0x220038: 81 00 00 03`；`GET 0x22003c: 82 00 00` 返回 3 字节会话
   keyword。seed = `LE32([kw[2]^0x53, kw[0]^0x4d, kw[1]^0x49, 0])`（例
   `87 9a 2a` → `0x00d3ca79`；`4b c9 53` → `0x00800600`；每次会话变化）。
2. Type3 加解密（`0x408770` → `0x40c280` → `0x40bef0`）：对 20B 数据块
   `out[IDX3[seed%5][i]] = in[i] ^ CODES3[seed%7][i] ^ low8(seed >> SHIFT3[i&3])`；
   IDX3/CODES3/SHIFT3 生成见 `src/pixma_lab/mp280_protocol.py`。两组真实明密文
   向量已逐字节验证。
3. envelope：`00 12 01 <cmd>` + 16B MSVC 时间种子随机字节；按命令块写入特殊字节与
   payload 散列（0x10: special offset1=0xDD, indexes [9,5]；0x15: offset3=0x6D）。
4. 只读流程：SET `85 0000 + encrypt3(envelope(00 04 01 10 00 00))` →
   GET 0x86 轮询直到 20B selector ack → SET
   `85 0000 + encrypt3(envelope(00 02 01 15))` → 轮询 GET 0x86 得 32×20B 数据块
   → `decrypt3` → 首块去 6B 头、拼接、取 NUL 前 ASCII 文本。文本行分隔为 `\n\r`。
5. 真机读数（P10）：`D=020.7`、`DF=00003`、`MP280 V1.050` 等；官方工具与自研
   `eeprom-read` 结果一致。**没有实现清零/写入**；`0x85` 在本项目只由固定只读
   selector/query 构造函数生成，CLI 不接受任意命令。

## 候选写帧（仅 dry-run 捕获，尚未真机写入）

证据级别：**E0 候选 / 拦截日志 E1 仅说明工具意图，不证明写入效果**。

- Clear Ink Counter（Main）流程中，官方工具在 selector `0x10 0000` 的 ack 后直接构造
  enveloped **cmd `0x0D`**：`0012010d` + 16B 随机，block layout
  `indexes=[3,4]`、special offset 5 = `0x01`，payload `0000`。候选原始 frame 推断为
  `00 04 01 0d 00 00`；由于 0x409ed0 会覆盖 byte1，实际影响 envelope 的是 cmd 与
  payload。
- 受保护 dry-run 中被拦截的密文（seed `0xde9324`）：
  `625de84a737e5b27327a095a35a4f36a7fc58d08`，自研 `encrypt3` 可逐字节复现。
- **尚未对打印机发送该 cm d**；`eeprom-read` 后仍 `D=020.7`。在主人明确确认、完成
  物理废墨处理与可恢复备份前，不实现/不发布此写入，也不把该候选当作清零成功。

### 写帧真机试验结果（2026-12-26）：error 009，未生效

- `0x0D 0000` 已由自研脚本发过一次、并由官方 Service Tool v3400 的
  Clear Ink Counter→Set 与 Ink Absorber Counter→Set 各发一次；官方两次均弹
  `Error! (error code : 009)`，三次试验后 P10 的 `D=020.7`/`DF=00003` 均不变。
- 公开解释：error 009 表示打印机还有其它故障（P10 机的 B200 打印头电压故障满足），
  工具无法复位废墨计数器。因此 **0x0D 真机成功效果未验证**；保留为 probe 候选，
  不发布为清零功能。需要健康机或先解决硬件故障后再做单次写入 + 重启读回验证。

## 已验证：Clear Ink Counter Main（健康机写入成功）

- 固定写入：`0x81 000003` 握手 → `0x82` 取 seed → selector `0x10 0000` 及 ack →
  SET `85 0000 + encrypt3(envelope(00 04 01 0d 00 00))`（单次）。
- 响应解密后 status 字节 0x04：正常机成功为 `00`（响应 env `0012010d0000…`），
  P10 B200 故障机为 `01` 且官方 `Error! (error code : 009)`。
- 真机成功证据（UNIT-A 正常机）：写前 D=53.1/DF=00000 → 写后 D=0.0/DF=01000
  （只此两字段变化）；断电重启后 USB 回普通模式 1746；主人复印一页后重新进维修模式
  读到 D=0.2/DF=00499，计数正常递增且复位持久化。
- 产品实现 `clear-counter`：白名单（EEPROM model=MP280）、默认 dry-run、`--apply` +
  终端输入 CLEAR 或显式 `--yes`、自动 EEPROM 备份、单次写入无重试、写后读回并记录结果。
  其它写入/配置命令仍未实现。

## 候选（仅 dry-run）：Ink Absorber Counter 的目标值写

- 真实 dry-run 捕获：Main `Ink Absorber Counter` 选 Counter Value=50 → Set 发送
  `cmd 0x0D`、payload `00 05`（envelope `0012010d07ae9600050196d684608a802ea04afb`，
  seed `0xa81c91`）；Clear Main 为 `cmd 0x0D` payload `00 00`。说明 cmd 0x0D 的
  payload 可编码目标档位/值；但 `50→05` 的确切换算、边界（0..90 档每10？）、是否可
  写小数、是否影响 DF 或其它内部位均未验证，**未真实发送**（写帧被拦截，D 保持0.2）。
- 当前 `eeprom-read`/`clear-counter` 备份是 EEPROM Information **报告**的全量（32×20B
  密文块 + 约634B文本），不是原始全量寄存器/Flash镜像；尚无通用恢复写入。
  在精确恢复方法确认前，健康机只做只读/dry-run，未知字段不写。详见 HANDBOOK §7.4。

### 已验证：cmd 0x0D 目标档位写（Ink Absorber Counter）与 D 恢复边界

真实健康机往返（2026-12-26）：payload `00 01` → D=10.0、DF=00009；payload `00 05`
→ D=50.0、DF=00001；两者响应 status=00，全文 diff 仅 D/DF；Clear Main payload
`00 00` → D=0.0、DF=01000。`B=0..9` 对应 10 个百分点档位；0.1% 小数的原 D（如
0.2/53.1）不能通过此入口精确还原。`cmd 0x0D` payload 首字节对 Main 是 0；其它
absorber 值/第一字节语义尚未验证。产品只开放 Clear Main；Target 写入仍属私有实验。

### DF 关系更新（2026-12-26）

新增 `cmd 0x0D payload 00 02` → D=20.0 / DF=00004（status00），结合 D=0.2→499、
10→9、50→1、0.0→1000，得到强模型：D>0 时 `DF = floor(100 / D%) - 1`。
这是多次受控 D 写入/清零读回得到的语义关系，不是静态猜测；DF 的物理含义与门限
作用仍未证明，不能单独用作健康判据。

### 字段语义：一次复印的增量指纹（2026-12-26）

清零前 vs 清零+断电重启+复印一页后：`TPAGE.TTL/COPY`、`SC.TTL/COPY`、
`ASF.All/PP` 各 +1；`PC.C` +1；`P_ON.S` +1；`LPT` 更新为复印时间；ER/CH_*/IL 等
不变。方向性证据（不一定每张都+1，需更多页验证）。详见 HANDBOOK §8。

### Clear Ink Counter Absorber=Platen（dry-run，本地拒绝）

选 Platen 点 Clear Set → 官方 `Error 002`，日志无 vendor SET/GET；MP280 v3400
本地能力表只接受 Main，未发送任何帧。此项不是协议失败，不实现/不写入 Platen。

### Wetting Liquid Counter（dry-run，本地拒绝）

Other 页 Wetting Liquid Counter → Set（Counter Value 0）在健康 MP280 上弹
`Error 002`，日志无 vendor SET/GET；本地能力表拒绝，不实现该字段写入。
