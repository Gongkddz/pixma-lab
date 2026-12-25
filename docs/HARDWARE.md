# Hardware ledger

> 只记录维修需要的脱敏技术信息；序列号、Mac 地址等不登记。
> 最后更新：2026-12-26

## 设备台账

| 编号 | 用户描述 | 当前连接 | 已知故障/模式 | 允许的试验 |
|---|---|---|---|---|
| UNIT-A | 正常工作机 | 待确认哪台在线 | 可正常打印 | 只读基线、只读抓包；写入需另行显式同意 |
| UNIT-B | P10 故障机 | 待连接 | `P10`：VH monitor error / B200，打印头电压异常 | 先做故障分流与只读通信探测；经确认后才做风险性写入 |

> 说明：2026-12-26 在测试主机上只读枚举到 **一台** Canon MP280 series，
> 普通模式 `VID_04A9 PID_1746`，Windows 打印机队列名 `Canon MP280 series Printer`，
> 端口 `USB005`。目前无法仅凭系统设备名判断它是 UNIT-A 还是 UNIT-B。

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

### 当前只读监视

`pixma-lab watch --interval 0.5 --jsonl state/service-mode-20261226.jsonl` 已运行，
初始快照仅普通模式节点；截至本次记录没有新增/移除事件。等待用户确认 UNIT-A/B 并按键。

## MP288 错误码分流（来自维修手册）

| 现象 | 含义 | 是否正确清零对象 |
|---|---|---|
| 面板 `E08`、电脑 `1700/1701` | 废墨吸收垫将满预警，可按 Stop/Reset 临时退出继续打印 | 应安排物理维护并复位 |
| 面板 `P07`、电脑 `5B00/5B01` | 废墨吸收垫已满，打印停止 | 是废墨计数器复位对象，但仍须处理废墨垫 |
| 面板 `P10`、电脑可能 `B200` | VH monitor error，打印头电压异常 | **不是**；查墨盒/打印头接触与电子故障，可能涉及打印头或逻辑板 |
| 面板 `P09` | EEPROM 读写异常 | 不是普通满计数；禁止盲目写入 |

参考：MP280/MP287/MP288、MP495/MP497/MP498 Service Reference Manual，
公开镜像 <https://manuals.plus/m/8b5d32d8278237abd7d95e8caf6fd8b3e7aaa66dd9bf97d9afc54081fae675c0>。

## 维修模式（公开资料，待本机确认）

MP288 常见进入方式：关机 → 按住 Stop/Reset → 按电源键并保持 → 绿灯亮后松开
Stop/Reset → 保持电源再按 Stop/Reset 5 次 → 松开两键。进入后可能重新枚举 USB。
不同来源有 2/5/6 次的差异；以本机实测和维修手册为准。**进入维修模式本身不写
EEPROM，但会改变打印机状态并可能影响打印队列。**

已知注意：

- 维修模式菜单的 `EEPROM initialization` 会重置配置，**禁止当作清零按钮**。
- 可通过维修模式菜单打印 EEPROM information，用于修前/修后对照。
- 某些老款 Pixma（如 MP140–MP970）可纯按键复位废墨计数器，但该清单不含
  MP280/MP287/MP288；MP288 手册写的是通过 Service Tool 设置。

### Service Mode 功能地图（来自维修手册，E0；本机未执行）

手册 2-1 节列出 Service Tool/Service Mode 可做的功能，说明官方工具远不止清零。
以下是**功能面与安全分类**，不代表每项都走同一条 USB 命令或已在本项目验证：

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
