# Hardware ledger

> 只记录维修需要的脱敏技术信息；序列号、Mac 地址等不登记。
> 最后更新：2026-12-26

## 设备台账

| 编号 | 用户描述 | 当前连接 | 已知故障/模式 | 允许的试验 |
|---|---|---|---|---|
| UNIT-A | 正常健康机 | 由主人按测试需要接入（普通 `1746` / 维修 `12FE`） | 可正常打印/复印；已授权做受控清零验证，测试后须保持可用 | 只读基线、已完成的受控清零验证；每次用后断电重启回普通模式 |
| UNIT-B | P10 故障机 | 由主人按测试需要接入（维修 `12FE`） | `P10`：VH monitor error / B200，打印头电压异常；USB 可进维修模式 | 已授权测试；Clear 被官方 error 009 拒绝，不要重复盲写 |

> 说明：2026-12-26 首次只读枚举到 **一台** Canon MP280 series，普通模式
> `VID_04A9 PID_1746`。用户随后确认并操作的是 UNIT-B（P10 故障机）；保持 USB 连接的
> 情况下按维修模式组合键，该设备重枚举为 `04A9:12FE`。**两台机器在维修模式下都枚举为
> 04A9:12FE**，接入了哪台必须先用只读 `eeprom-read`/询问主人确认，不能凭 PID 猜。

### 普通模式只读枚举基线（2026-12-26，E1）

- USB 复合设备：`bcdDevice/REV_0005`，BusReportedDeviceDesc 为 `MP280 series`；
  驱动 `usbccgp`，位于根集线器 Port 2；子接口父设备同一复合设备。
- 接口 MI00：设备类 `ff/00/ff`（厂商自定义），绑定 `usbscan.sys`，驱动版本
  `17.0.4.28`；设备描述 `Canon MP280 ser`。
- 接口 MI01：设备类 `07/01/02`（printer class），绑定 `usbprint.sys`，驱动版本
  `10.0.26100.9818`；描述 `USB 打印支持` / 友好名 `Canon MP280 series`。
- PnP 中还能看到一组状态为 `Unknown` 的历史设备记录（来自之前的连接），
  **不是当前在线设备**；`pixma-lab devices` 只枚举 present 节点，当前为 3 个节点。
- 以上为 Windows 设备属性/SetupAPI 只读结果；不含序列号。

### 首次维修模式重枚举（2026-12-26，E1）

`pixma-lab watch --interval 0.5 --jsonl state/service-mode-20261226.jsonl` 实时记录：

- `01:17:16.864`：普通模式 `04A9:1746` 复合父节点、MI00、MI01 共 3 个节点全部移除；
- `01:18:05.618`：新增单一节点 **`04A9:12FE`**，友好名 `Canon Device`。

用户报告：按砖头给的 5 次 Stop/Reset 组合键后，Windows 响了一声设备接入提示音；
电源灯保持亮，警告灯会间歇闪 4 下后停歇。USB 重枚举是进入维修模式的确定性证据。

### 维修模式只读基线（UNIT-B P10，2026-12-26，E1）

- USB：`VID_04A9 PID_12FE REV_0005`，BusReportedDeviceDesc `Device`，友好名 `Canon Device`，
  位于根集线器 Port 2；PnP Class `USB`，绑定 `usbprint.sys`（驱动 10.0.26100.9818），
  接口类 `07/01/02`（printer class），单一接口。无独立 MI 编号。
- 设备接口路径（Instance 已脱敏）：`\\?\usb#vid_04a9&pid_12fe#<instance-redacted>#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}`；
  系统同时生成 `USBPRINT\CANONDEVICE\...USB002` 通用打印机设备；`WIN32_Printer` 队列尚未自动绑定。
- 无需管理员权限即可用 `CreateFile` + `DeviceIoControl` 打开该接口。
- **标准只读请求成功：** `IOCTL_USBPRINT_GET_1284_ID`（0x220034）返回 167 字节：
  2 字节前缀 `a7 a7` + ASCII IEEE-1284 标识：

  ```text
  MFG:Canon;CMD:BJL,BJRaster3,BSCCe,IVEC,IVECPLI;SOJ:TXT01;MDL:Device;CLS:PRINTER;DES:Canon Device;VER:1.050;STA:10;FSI:00;HRI:CHN;MSI:DAT,E1,HASF;PDR:7;PSE:<redacted>;
  ```

  字段含义未逐一证实，勿仅凭 `VER:1.050` 推断固件版本。`PSE` 值可能是设备唯一码，公开记录中省略。
- 证据：`captures/private/20261226-mp288-service-probe.json`（不入库），
  SHA-256 `42501a4900ded036ee2df4be420cb3e7f2e4ee5cd51a3baa1ee1b661e0415281`。
  复现命令（必须在维修模式）：`pixma-lab probe --json`。
- 注意：`12FE` 与开源 G 系列指南的维修模式 PID 相同，但端口/会话/加密仍以 MP288 实测为准。
  本次早期基线只发送了标准只读 1284 请求；随后已验证 vendor GET/Type3 读取与受控
  Clear Main，详见 [HANDBOOK.md](../HANDBOOK.md) 与 [VERIFICATION.md](VERIFICATION.md)。

### UNIT-A 正常机清零验证（2026-12-26，E1）

- 正常机（维修模式）写前只读基线：`D=53.1%`、`DF=00000`、32 块 EEPROM。
- 自研单次固定 `cmd 0x0D, payload 0000` 写入后解密响应状态字节 `00`；立即只读：
  **`D=0.0%`、`DF=01000`**，完整文本 diff 只有这两行变化。
- 主人断电重启后 USB 回普通模式 `04A9:1746`，使用复印功能实际复印一页成功；
  再进维修模式只读：`D=0.2%`、`DF=00499`、`LPT=2026/12/26-04:46`，`TPAGE/SC/PC`
  随复印正常递增，复位持久化。
- 正常机序列号与原始 JSON 只保存在 gitignored 私有证据；公开 HARDWARE 不登记。
- 后续 `cmd 0x0D` 十个百分点档位验证（payload `00 05`→D 50.0、`00 01`→D 10.0，
  均再用 Clear 归零）后，健康机当前最后读回状态为 **D=0.0%、DF=01000**；
  原 0.2% 的小数精度无法用该入口精确恢复，详见 HANDBOOK §7.4 / VERIFICATION。

## MP288 错误码分流（来自维修手册）

| 现象 | 含义 | 是否正确清零对象 |
|---|---|---|
| 面板 `E08`、电脑 `1700/1701` | 废墨吸收垫将满预警，可按 Stop/Reset 临时退出继续打印 | 应安排物理维护并复位 |
| 面板 `P07`、电脑 `5B00/5B01` | 废墨吸收垫已满，打印停止 | 是废墨计数器复位对象，但仍须处理废墨垫 |
| 面板 `P10`、电脑可能 `B200` | VH monitor error，打印头电压异常 | **不是**；查墨盒/打印头接触与电子故障，可能涉及打印头或逻辑板 |
| 面板 `P09` | EEPROM 读写异常 | 不是普通满计数；禁止盲目写入 |

参考：MP280/MP287/MP288、MP495/MP497/MP498 Service Reference Manual，
公开镜像 <https://manuals.plus/m/8b5d32d8278237abd7d95e8caf6fd8b3e7aaa66dd9bf97d9afc54081fae675c0>。

## 维修模式（已本机实测）

MP288 常见进入方式：关机 → 按住 Stop/Reset → 按电源键并保持 → 绿灯亮后松开
Stop/Reset → 保持电源再按 Stop/Reset 5 次 → 松开两键。进入后可能重新枚举 USB。
不同来源有 2/5/6 次的差异；以本机实测和维修手册为准。**进入维修模式本身不写
EEPROM，但会改变打印机状态并可能影响打印队列。**

已知注意：

- 维修模式菜单的 `EEPROM initialization` 会重置配置，**禁止当作清零按钮**。
- 可通过维修模式菜单打印 EEPROM information，用于修前/修后对照。
- 某些老款 Pixma（如 MP140–MP970）可纯按键复位废墨计数器，但该清单不含
  MP280/MP287/MP288；MP288 手册写的是通过 Service Tool 设置。

### Service Mode 功能地图（手册原始 E0 + 2026-12-26 真机进展）

手册 2-1 节列出 Service Tool/Service Mode 可做的功能，说明官方工具远不止清零。
以下是**功能面与安全分类**，不代表每项都走同一条 USB 命令或已在本项目验证：

手册的“Service mode operation procedures”写明使用连接电脑上的 Service Tool；
MP288 不是老款 Pixma 那种通过面板按键次数选 EEPROM 打印的机型。不要盲按。

> 更新：早期这张表只是手册分类。现在 EEPROM Save（只读）已在正常机与 P10 上验证；
> Clear Ink Counter Main 已在健康正常机验证成功、P10 因 B200 返回 error 009；
> Ink Sensor / Head Temp Sensor 在 P10 上为 error 002 且无 vendor 帧。其余功能仍未验证。
> 最新证据/状态请以 [HANDBOOK.md](../HANDBOOK.md) §9 功能矩阵为准。

| 类别 | 手册列出的功能 | 本项目策略 |
|---|---|---|
| 打印/诊断（优先只读） | Test Print、EEPROM Print、Nozzle Check、Integration Print、Auto Cleaning、CD-R/LF-EJECT/Left Margin 校正图打印 | M1/M4 先做打印与读取；不写配置 |
| 保存 | Save EEPROM information to the computer | 若可通过已证实的只读通道实现，优先做成备份；这是工具功能，不等同于面板按键 |
| 清洁 | Deep Cleaning（喷头深度清洁） | 需要消耗墨水/改变喷头状态，只在有明确用户确认与证据后提供 |
| 计数器清除 | Clear Main Ink Absorber Counter、Clear Platen Ink Absorber Counter | M3 核心；仅在备份/白名单/物理废墨处理后受控执行 |
| 操作（高风险） | EEPROM Initialization、Panel Check、Machine Serial Number Clearing、Set Destination | Panel Check 只读自检可评估；其余会改身份/配置，**默认不实现、不试验** |
| 校正 | CD-R Correction、LF/EJECT Correction、Auto LF/EJ Correction、Left Margin Correction | 需专用校准页/流程；先记录证据，证据不足不做 |
| 计数设置 | Ink Absorber Counter（Main 等）、Wetting Liquid Counter；Flatbed Scanner adjustment | Ink Counter 为 M3 复位对象；其余未证实不做 |

> 参考：同一维修手册 Service Mode 小节；实际界面/功能可见性以 MP288 对应版本为准。
> 不要因为手册列了某项就把它做成按钮——尤其是 EEPROM Initialization、清序列号、
> Set Destination 等高风险操作。

## P10 故障机初步诊断（无侵入优先）

1. 确认是真 `P10` 而非误读 `P07`；记录面板闪烁次数、电脑支持代码。
2. 断电后检查墨盒是否装到位、触点是否氧化/沾墨；仅用干燥无绒布清洁，不用水冲电子触点。
3. 交叉测试已知良好的墨盒/打印头（只在断电、按规范操作；MP288 喷头是否一体依版本）。
4. 若换已知良好墨盒后仍 P10，按手册方向怀疑打印头或逻辑板；不要用清零软件反复写入。
5. 在 P10 未解决前，将其视为“硬件故障机”，适合做输入/输出受限的通信探测，但不能
   以“恢复打印”为成功标准。
