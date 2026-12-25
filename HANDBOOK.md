# PIXMA LAB HANDBOOK

**Canon MP280 / MP288 服务模式：已验证的工具书、实验方法与踩坑记录**

适用版本：`v0.1.0-alpha.10`（2026-12-26）｜协议基准：Service Tool v3400｜语言：中文

> 这不是 Canon 官方手册，也不是开发流水账。它是一份**给后来开发者、研究者和
> 新 agent 的工具书**：把已经确认的事实、仍然未知的部分、实验方法和走过的弯路放在
> 一起，让下一位接手者不用从零摸索。
>
> 安全提醒：`clear-counter` 只复位固件中的废墨估算计数，**不会清理或更换废墨垫**。
> 复位前请先做物理废墨处理（换垫、清洗或外接废墨瓶）。`P10` 是打印头电压异常
> （VH monitor error / B200），不是废墨满；废墨满通常对应 `P07` / `5B00`。

## 先看这里：证据等级

本文所有结论都带标签。**不要把 `[候选]` 当成 `[已验证]`。**

| 标签 | 含义 | 可用于公开文档？ |
|---|---|---|
| `[已验证]` | 真机往返 + 读回/对照通过（关键结论最好有多种证据） | 可以，作为已确认事实 |
| `[已捕获]` | 在真实工具/设备上看到过，但效果或持久化未完整验证 | 可以，标明范围 |
| `[候选]` | 来自反编译或 dry-run，尚未用真实写入证明 | 只能标明“假设/候选” |
| `[不支持]` | 真机操作得到明确拒绝（例如官方 Error 002） | 可以，注明机型/工具版本 |
| `[未知]` | 目前没有可靠证据 | 必须明确写出 |

证据优先级（从高到低）：

1. 真机重复读数 + 重启/断电后复测 + 官方工具对照；
2. 真机单次捕获到完整请求/响应；
3. 静态反编译 + 已有协议/公开 ground truth 交叉验证；
4. 公开博客、论坛、别人只发布的小发现（只作为线索）。

## 30 秒速览

- 目标机型：Canon PIXMA **MP280 / MP288 family**；普通模式 USB ID `04A9:1746`，
  维修模式 `04A9:12FE`（单一 usbprint 设备接口）。
- 主机访问路径：Windows `CreateFileW("\\\\?\\usb#vid_04a9&pid_12fe#...#{28d78fad-...}")`
  → `DeviceIoControl` → `usbprint.sys`，无需管理员。
- 关键 IOCTL：`0x22003c` = Vendor GET（3 字节请求头）；`0x220038` = Vendor SET
  （3 字节请求头 + payload）；`0x220034` = 标准 IEEE-1284 ID；`0x16000c` = 只读文本 ID。
- 会话：`SET 0x220038: 81 00 00 03` → `GET 0x22003c: 82 00 00` 得 **3 字节会话关键字**。
  关键字**每次会话变化**；经固定变换得到 32 位 seed。
- MP280 v3400 实际使用 **Type3**：`0x409ba0` 的 type 参数为 `3`，加密函数
  `0x40c280 → 0x40bef0`。Type2/functor2 是另一条分支，**不要把 Type2 的公式套到
  当前真机的结果上**。
- 已实现的只读命令：`pixma-lab eeprom-read [--json]` —— 握手、固定 selector
  `0x10 0000`、固定 query `0x15`、轮询 `GET 0x86`、解密 32 个 20B 块。
- 已实现的受控写入：`pixma-lab clear-counter` —— 默认只读 dry-run；
  `--apply` + 终端输入 `CLEAR`（或显式 `--yes`）→ 先自动保存 EEPROM JSON 备份 →
  只发送一次固定 `cmd 0x0D, payload 0000` → 写后读回。
- 正常机实测：D `53.1% → 0.0%`，DF `00000 → 01000`；断电重启回普通模式、
  复印一页正常，再进维修模式读回 D=`0.2%`（复印耗墨），复位持久化。
- 故障 P10：同样命令被官方工具报 `Error! (error code : 009)`，D 仍 `20.7%`，
  因为这台机还有 B200 故障；**error 009 不是命令失败，而是设备存在其它故障**。

## 一、项目坐标与文件地图

| 位置 | 作用 |
|---|---|
| [README.md](README.md) | 产品首页、下载、功能状态 |
| [HANDBOOK.md](HANDBOOK.md) | 本文件：工具书 + 实验手册 + 踩坑记录 |
| [docs/PROTOCOL.md](docs/PROTOCOL.md) | 协议证据账本（按实验追加） |
| [docs/VERIFICATION.md](docs/VERIFICATION.md) | 真正执行的验证、哈希、失败结果 |
| [docs/ROADMAP.md](docs/ROADMAP.md) | 阶段、门槛、下一步 |
| [docs/HARDWARE.md](docs/HARDWARE.md) | 测试机硬件事实 |
| [docs/research/v3400-static-analysis.md](docs/research/v3400-static-analysis.md) | v3400 逆向笔记（更细的偏移/函数） |
| [src/pixma_lab/mp280_protocol.py](src/pixma_lab/mp280_protocol.py) | 权威实现：seed、envelope、Type3、EEPROM 读取、受控清零 |
| [src/pixma_lab/windows_usbprint.py](src/pixma_lab/windows_usbprint.py) | SetupAPI 枚举、标准 1284、Vendor GET 0x8a |
| [src/pixma_lab/cli.py](src/pixma_lab/cli.py) | `devices/probe/eeprom-read/clear-counter/update/...` |
| [tests/test_mp280_protocol.py](tests/test_mp280_protocol.py) | 真实捕获向量、加密/envelope/解析测试 |
| `captures/private/`（gitignored） | 原始抓包、截图、私有 JSON（含真实序列号，绝不入库） |
| `state/`（gitignored） | 临时 Frida/官方工具运行目录、旧实验输出 |

公开仓库**不包含** Canon Service Tool 二进制、参考 GitHub 仓库副本或真实设备原始
私密抓包。文档只保留协议知识与脱敏结论。

## 二、硬件身份、维修模式与返回普通模式

### 2.1 USB 模式

- 普通模式 `04A9:1746`：通常出现 3 个 USB 节点（复合设备 / 接口 0 / 接口 1）。
- 维修模式 `04A9:12FE`：单一 usbprint 设备接口
  `\\?\usb#vid_04a9&pid_12fe#<instance>#{28d78fad-5a12-11d1-ae5b-0000f803a8c2}`。
- `devices` 只枚举 USB 信息；普通模式不要发送 vendor 命令。

### 2.2 进入维修模式（这台 MP288 实测可用）

公开常见步骤（不同来源有差异，以本机实测为准）：

1. 关机；
2. 按住 Stop/Reset；
3. 按电源键并保持，绿灯亮后松开 Stop/Reset；
4. 保持电源，再按 Stop/Reset **5 次**；
5. 松开两键；Windows 会重新枚举为 `04A9:12FE`。

进入维修模式本身不写 EEPROM。**退出：直接断电/关机再开机**（不要按维修组合键）；
应回到普通模式 `04A9:1746`，可正常打印/复印。

### 2.3 测试机经验

- **故障机 P10（B200）**：可以进维修模式、读取 EEPROM；但清零写会返回 error 009。
  不要把 B200 当废墨满，也不要把它的拒绝归因于命令或实现错误。
- **正常机**：清零后必须断电重启并确认回到 `04A9:1746`、能实际打印/复印；
  再用维修模式读回确认 D 持久化为接近 0。实际使用后 D 会继续上升，这是正常耗墨。

## 三、Windows USBPRINT 传输层 `[已验证]`

### 3.1 IOCTL

| IOCTL | 说明 | 输入 | 输出 |
|---|---|---|---|
| `0x220034` | 标准 IEEE-1284 设备 ID | 无 | 167B 含 `a7 a7` 前缀的 ASCII ID |
| `0x22003c` | Vendor GET | 3B：`[cmd, wValue-hi, wValue-lo]` | 取决于命令；可能 0/3/20/64B |
| `0x220038` | Vendor SET | 3B 头 + payload；如 `81 00 00 03`、`85 00 00`+20B | 无 |
| `0x16000c` | 只读文本读取 | 无输入 | 166B ASCII，同 1284 ID 但无 `a7a7` 前缀、含 `VER:1.050` 等 |

标准 1284 probe 只发送 `0x220034`；`vendor-read` 只发送固定 `GET 8a 00 00` 并打印
原始响应。注意：这些是**只读入口**；`clear-counter` 是唯一会发送写命令的命令。

### 3.2 返回值与缓冲

- `DeviceIoControl` 对失败的 GET（例如 0x8c）可能返回 Win32 error；空响应 `0x86` 是
  “目前没有可读块”，不是错误，需要稍后轮询。
- Frida 捕获显示官方工具会重复/紧轮询 0x86；轮询间隔约 10–30 ms 时通常可读到块。
- 诊断时不要只看 `DeviceIoControl` 返回布尔值；要看返回的字节数。

## 四、会话握手、关键字与 seed `[已验证]`

每次新的只读/写入会话：

1. `SET 0x220038: 81 00 00 03`；
2. `GET 0x22003c: 82 00 00` → 3 字节关键字 `kw[0..2]`（**每次会话变化**，例
   `87 9a 2a`、`4b c9 53`、`50 59 53` 都捕获过）；
3. 从 `0x40aaf0` 的变换得到 4 字节，按小端组成 seed：

```text
out[0] = kw[2] ^ 0x53
out[1] = kw[0] ^ 0x4d
out[2] = kw[1] ^ 0x49
out[3] = 0
seed   = LE32(out)
```

例：`87 9a 2a` → `79 ca d3 00` → `seed = 0x00d3ca79`；`4b c9 53` → `0x00800600`。
官方工具内部 `0x409ba0` 的 `a2` 参数与此 seed 完全一致；每次会话重新取关键字，
**不要复用旧 seed**。

## 五、Envelope（Type3）与命令帧

### 5.1 应用层 frame 形状

MVP 读/写验证过的 frame（`0x409ba0` 的 `arg3/arg4`）：

| 用途 | frame（字节） | 说明 |
|---|---|---|
| EEPROM selector | `00 04 01 10 00 00` | cmd=0x10，payload=0000（g959,g958） |
| EEPROM query | `00 02 01 15` | cmd=0x15，无 payload |
| Clear Ink Counter Main | `00 04 01 0d 00 00` | cmd=0x0D，payload=0000；仅此一条写入 |

一般形状：`[00, (payload 长度 + 2), 01, cmd, payload...]`。
**注意**：进入 `0x409ed0` 后 envelope 会把原 frame 的 byte1 覆盖为 `0x12`，
保留 byte0=0、byte2=1、byte3=cmd；因此设备实际收到的是 envelope，byte1 不是关键。

### 5.2 Envelope 构造（`0x409ed0`）

```text
env[0..3] = 00 12 01 <cmd>
env[4..19] = 16 个“随机”字节（官方使用 time-seeded MSVC rand）
```

然后按命令 block 修改：

| cmd | indexes（payload 散列到 env[4+idx]） | special offset | special value |
|---|---|---|---|
| `0x10` | `[9, 5]` | 1 | `0xDD` |
| `0x15` | 无 | 3 | `0x6D` |
| `0x0D` | `[3, 4]` | 5 | `0x01` |

payload 的字节 `frame[4+i]` 复制到 `env[4+indexes[i]]`（i 从 0 开始）。
官方工具的时间种子随机序列与 MSVC `rand()`/LCG 一致（`state=state*0x343fd+0x269ec3`，
写 `(state>>16)&0xff`）。验证中自研生成的同类 time-seeded 序列被打印机接受。

### 5.3 Type3 加密/解密 `[已验证]`

MP280 走 Type3：`0x408770(type=3) → 0x40c280 → 0x40bef0`。
0x40bef0 的三个表生成器：

- `0x40bac0` → `IDX3`（5 套 20B 置换，按 `seed % 5`）
- `0x40b820` → `CODES3`（7 套 20B 码表，按 `seed % 7`）
- `0x40be60` → `SHIFT3`（4 项，按 `seed % 3`）：
  - `seed % 3 == 0`：`[0, seed&1, 0, 0]`
  - `seed % 3 == 1`：`[seed&1, 1, seed%5, 0]`
  - `seed % 3 == 2`：`[seed&1, 0, 0, 2]`

对每个 20B 块（发送）：

```text
for i in 0..19:
    key = ((seed >> (SHIFT3[i & 3] & 31)) & 0xFF) ^ CODES3[seed % 7][i]
    out[IDX3[seed % 5][i]] = in[i] ^ key
```

解密是逆过程：`in[i] = out[IDX3[seed % 5][i]] ^ key`。

权威代码和表：`src/pixma_lab/mp280_protocol.py`；测试向量：`tests/test_mp280_protocol.py`。
真实捕获的两组向量（seed `0x00323f64`）：

```text
pt 0012011079ddd0acc00081349c0028bfb39eb74e
ct bfe2cbd6ec346768e433493ff2223c69e21315d9

pt 001201157951d06dc07e81349ccd28bfb39eb74e
ct bfe2cbd6ec346768e433373af2223c696ede1518
```

**Type2 / functor2 的前车之鉴**（只适合作为逆向参考，不用于 MP280）：

- `0x408770 → 0x40c220 → 0x40b4f0` 是 type2 分支；其 send 使用
  `0x40b0c0` 生成的逆表 S：`out[S[i]] = in[i] ^ codes[i] ^ shift[i&3]`。
  这等价于用原 R 表（`0x40b290`）做 `out[j] = in[R[j]] ^ codes[R[j]] ...` 的公开公式，
  不要误把逆表直接塞进 out[i] 公式。
- G6020 公开代码用 type3 的某些概念（envelope、固定随机种子等），但 MP280 的
  type3 加密函数与表和 G6020 不完全相同；必须以 `mp280_protocol.py` 为准。

## 六、EEPROM 只读流程 `[已验证]`

### 6.1 完整顺序（新会话）

1. `SET 81 00 00 03`；`GET 82 00 00` → seed（§4）。
2. 构造 selector `00 04 01 10 00 00` → envelope → Type3 → `SET 85 00 00 + 20B ct`。
3. 轮询 `GET 86 00 00` 直到 20B；Type3 解密得 selector ack；验证其 byte2=1、byte3=0x10。
4. 构造 query `00 02 01 15` → envelope → Type3 → `SET 85 00 00 + 20B ct`。
5. 继续轮询 `GET 0x86`，每次 20B；Type3 解密；收集数据块直到文本结束。
   真机正常/清零后均为 **32 个数据块**（首块 6B 头 + 31 块数据）。
6. 第一数据块明文前 6 字节 = `02 74 01 15 00 00`（byte1 可能随长度/路径变化；
   已知首块头含两个 NUL）；去掉头后拼接，按 `\n\r` 换行显示。
7. 实际测试中 **query 是 `0x15`，不是 0x26**。0x26 来自静态反编译的另一条路径，
   与 EEPROM Save 真机捕获不符。

### 6.2 结束标志与坑

合法 EEPROM 文本末尾是 `\n\r\n\r\n\r`（出现空行）。清零后的健康机会在尾部留下
非零残留字节，**没有 NUL 零填充**；因此产品 `assemble_eeprom_text` / read loop
接受 `\n\r\n\r\n\r` 或 NUL 两者先到者，并丢弃之后的内容。不要用“第二个块以后
任意 NUL 就停”：首块头本身包含 NUL。

### 6.3 产品 CLI

```powershell
.\pixma-lab.exe eeprom-read
.\pixma-lab.exe eeprom-read --json
```

`--json` 返回 `keyword_hex`、`seed`、`blocks_hex`、`eeprom_text` 与 `fields`。
其中 `serial` 是真实设备序列号——公开分享输出前请脱敏。

## 七、Clear Ink Counter Main 受控写入 `[已验证]`

### 7.1 协议

1. 新会话握手 → seed（§4）；
2. 发送 selector `0x10 0000` 并等待 20B ack（与读取相同）；
3. 构造 `Clear Ink Counter Main` envelope：`00 12 01 0d` + 16B 随机；block
   indexes `[3,4]`、special offset 5=`0x01`、payload `0000`（即 frame
   `00 04 01 0d 00 00`）；
4. Type3 加密后 `SET 85 00 00 + 20B ct`，**只发一次，绝不重试**；
5. 等 20B 响应并解密：结构 `00 12 01 0d <status> 00 ...`。
   - `status = 0x00`：健康机成功（返回后立即读回 D 归零）；
   - `status = 0x01`：P10（B200）故障机返回；官方 UI 同步显示
     `Error! (error code : 009)`，D 不变。
6. 写后必须用新的只读会话读回，并断电重启后再次只读确认持久化。

### 7.2 真机结果（不要忘记上下文）

| 机器 | 写前 D / DF | 写后立即 | 断电重启 + 实际使用后 |
|---|---|---|---|
| 健康正常机 | `53.1% / 00000` | `0.0% / 01000`（仅这两字段变化） | 普通模式 `1746`，复印一页正常；再进维修模式 `D=0.2% / DF=00499`，TPAGE/SC/LPT 正常递增 |
| P10（B200） | `20.7% / 00003` | 未变（官方 error 009；自研响应 status=1） | 未变 |

**结论**：`cmd 0x0D payload 0000` 在健康 MP280 上真实有效；D 的 0.2% 是主人
拷贝一页产生的正常耗墨，不是清零失败。P10 的失败不能当作协议失败，而是设备
还有其它故障（WIC 对 error 009 的公开解释；见文末链接）。

### 7.3 产品安全门槛（`pixma-lab clear-counter`）

- 白名单：必须读回 EEPROM 且 `model == "MP280"`；其它机型拒绝。
- 默认 dry-run：不加 `--apply` 只读、打印计划、自动保存备份，不发送写命令。
- 双层确认：`--apply` **加** 终端输入 `CLEAR`；自动化必须显式 `--yes --apply`。
  `--yes` 不带 `--apply` 直接 exit 2。
- 自动备份：写前完整 EEPROM JSON 存入 `%LOCALAPPDATA%\pixma-lab\backups\`
  （或 `PIXMA_LAB_HOME/backups/`），写后结果保存在同目录 `<backup>.result.json`。
- 一旦写入：单次固定命令、无重试、写后立即读回；状态不是 0 或 D 没下降则报告
  失败并不重试。
- 物理维护优先：复位只解除软件锁定，不代替清理/更换废墨垫或外接废墨瓶。
- 其它 EEPROM 写入、恢复/回滚写入仍未实现；当前备份只能作为证据/人工恢复资料。

```powershell
.\pixma-lab.exe clear-counter            # 默认干跑，只读 + 自动备份
.\pixma-lab.exe clear-counter --apply    # 写入前还要按提示输入 CLEAR
```

### 7.4 备份范围与恢复边界（非常重要）

**当前 `eeprom-read` / `clear-counter` 保存的备份是什么：**

- `eeprom-read --json` 保存 `blocks_hex`（32 个 20B 加密数据块）、解密后的
  `eeprom_text`（第一块去 6B 头后的 ASCII 报告，约 634 字节）与解析字段；
  `clear-counter` 在写前自动落盘同一份完整 JSON。
- 这是**官方 Service Tool 显示的 EEPROM Information 报告全量**，包含 D、DF、ER、
  PC、TPAGE、CH_*、IL、P_ON、ASF、EDGE、L、4x6+KG、INK_OFF、SC 等；**它不是经验证的
  原始 EEPROM/Flash 完整镜像，也不包含地址映射或未显示的内部字节。**
- 当前**没有通用恢复/写回全部备份的命令**。已验证 `clear-counter` 能把 Main 废墨
  D 设为 0；也验证了 `Ink Absorber Counter` 的十个百分点档位写入（见下）。

**已验证的目标值写（2026-12-26，真实写入 + 读回 + Clear 归零）：**

`cmd 0x0D` 的 payload 形如 `[00, B]`（Main absorber；`B` 为目标档位字节），
官方 `Ink Absorber Counter` 的 `Counter Value(%)` 选择会改变 `B`：

| payload（frame 的 data 两字节） | 写入后 D | 写入后 DF | 随后 Clear Main 后 |
|---|---:|---:|---|
| `00 00`（Clear Ink Counter Set） | 0.0% | 01000 | — |
| `00 01`（Counter Value 10%） | **10.0%** | 00009 | D=0.0%、DF=01000 |
| `00 02`（Counter Value 20%） | **20.0%** | 00004 | D=0.0%、DF=01000 |
| `00 05`（Counter Value 50%） | **50.0%** | 00001 | D=0.0%、DF=01000 |

四次真实写入响应 status=00；每次完整 EEPROM 文本 diff **只有 D 与 DF 两行**。
结论：`B ∈ 0..9` 对应 10 个百分点档位（`D = 10×B %`），所以官方界面/该命令
**无法写成精确的 0.1% 小数**（例如 0.2 或 53.1 不能通过此入口原样恢复）。
实验前健康机 D=0.2%，测试后按主人同意恢复为 **D=0.0%、DF=01000**；
这是本次测试的已知状态变化，不是原值的精确写回。
目前产品里只开放了已验证的 `clear-counter`（D→0）；目标值写仍只是在私有实验
脚本验证，尚未做成正式 CLI 写入功能。

**DF 的强模型（2026-12-26 新发现）：** 五个独立读数满足
`DF = floor(1000 / raw_tenths) - 1`（等价 `DF = floor(100 / D%) - 1`，D>0），
即 `D=0.2→499`、`10→9`、`20→4`、`50→1`；D=0.0 时显示 `1000` 特例。
因此 DF 不是随意位域，而是随 D 反比变化/可能由 D 派生的量；它是否参与门限、
`DF` 的物理含义及所有小数值尚未最终证明，门限/健康判断仍不得只依赖 DF。

**因此当前工作规则：**

1. 健康机上的实验优先**只读 + dry-run 拦截**；任何新的未知写入先不做。
2. 仅对已经证明能读回、且能回到安全状态的字段动真实写入：目前只验证过
   Clear Main D→0 与十个百分点档位 D 写入；其它寄存器/设置仍不要写。
3. D 档位写无法精确恢复 0.1% 小数；现在最后一次测试后 D=0.0%、DF=01000。
   后续再做 D 实验要以当前状态为基线并接受只能回到档位值或 0。

## 八、EEPROM 字段词典（当前理解程度）

完整文本示例（真实值已脱敏/省略序列号）：

```text
MP280     SN=<serial> CHN V1.050 ST=2019/03/22-14:53 LPT=2026/12/26-04:46
D=000.2
DF=00499
ER(ER0=1688 ER1=1000 ER2=5100 ER3=1000 ER4=5100
   ER5=1401 ER6=1300 ER7=5100 ER8=1688 ER9=1300)
PC(M=010 R=012 T=128 D=002 C=051 I=007)
TPAGE(TTL=06277 COPY=00266)
CH_NEW_BK=(STD=00000 MINI=00001)
CH_NEW_CL=(STD=00001 MINI=00001)
CH_BK=036
CH_CL=056
IL(BK=6 Y=6 M=6 C=6)
P_ON(S=00450)
A_REG=0
M_REG=0
IF(USB2=1)
ASF PAGE(All=06277 PP=04281 Photo1=01893 Photo2=00000 Photo3=00086
         Matto=00000 PC=00000 EV=00000)
EDGE=01470
L=00000
4x6+KG=00101
INK_OFF(BK=1 CL=1)
SC(TTL=00340 PC=00063 COPY=00277)
```

| 字段 | 已知/证据 | 状态与未知 |
|---|---|---|
| `model`, `SN`, `region`, `V`, `ST`, `LPT` | 机型、序列、地区、固件、服务日期、最近打印时间（重启+复印后时间更新） | `[已验证]` 名字和部分行为；`LPT` 含义据观察推测为最近打印/使用时间 |
| `D` | 废墨计数（UI 标“Counter Value(%)”）；清零前 53.1→0.0；实际复印后 0.2 | `[已验证]` 数值和清零效果；与物理垫饱和的非线性关系未知 |
| `DF` | 与 D 强反比：D0.0→1000、0.2→499、10→9、20→4、50→1，符合 `floor(100/D%)-1`（D>0）；清零后 01000、复印后 00499 | `[已验证关系/已捕获]` 由多次受控 D 写入+读回确认；是否严格由 D 派生、是否参与门限及物理含义仍未知，不能单凭 DF 判健康 |
| `ER(ER0..ER9)` | 10 个错误/维护记录样值；正常机/P10 不同 | `[已捕获]` 值格式与含义未知；部分看起来像事件码 |
| `PC(M,R,T,D,C,I)` | 清零点后一次复印：仅 `C` +1（050→051），M/R/T/D/I 不变 | `[已捕获-受控对照]` C 可能对应 color/copy 页计数；指标定义/单位未知 |
| `TPAGE(TTL,COPY)` | 清零点后一次复印：`TTL` 06276→06277、`COPY` 00265→00266，各 +1 | `[已验证方向]` 总页/复印页高度可信；是否每张+1（双面/多页）未系统验证 |
| `CH_NEW_BK/CL(STD,MINI)` | 清零重启后部分布尔/标志变化 | `[未知]` 位含义未知 |
| `CH_BK`, `CH_CL` | 现场数值 036/084 与 146/084 等；会随使用变化吗尚未系统验证 | `[未知]` |
| `IL(BK,Y,M,C)`, `INK_OFF(BK,CL)` | 墨量/墨尽相关字段候选 | `[未知]` 未做对照实验 |
| `P_ON(S)`, `A_REG`, `M_REG`, `IF(USB2)`, `EDGE`, `L`, `4x6+KG` | `P_ON(S)` 在清零+重启+复印后 00449→00450；`A_REG/M_REG` 常为0 | `P_ON` 可能与开机/电源循环计数有关`[已捕获]`；其余 `[未知]` |
| `ASF PAGE(...)` | 一次复印后 `All` 06276→06277、`PP` 04280→04281，其余 photo/matte 项不变 | `[已验证方向]` 进纸/纸类页计数候选；单位/各项定义未知 |
| `SC(TTL,PC,COPY)` | 一次复印后 `TTL` 00339→00340、`COPY` 00276→00277、`PC` 00063 不变 | `[已验证方向]` 扫描/复印计数候选；`PC` 具体含义未知 |

**一次复印的字段指纹（2026-12-26，健康机受控对照）：** 在清零、断电重启、实际
复印一页后，与清零前基线相比仅以下字段改变：`LPT` 更新为 `2026/12/26-04:46`，
`D 53.1→0.2`、`DF 00000→00499`（D/DF 由清零+恢复+复印共同决定），
`PC.C 050→051`，`TPAGE.TTL/COPY 06276/00265→06277/00266`，
`P_ON.S 00449→00450`，`ASF PAGE.All/PP 06276/04280→06277/04281`，
`SC.TTL/COPY 00339/00276→00340/00277`。`ER`、`CH_*`、`IL`、`EDGE`、`L`、
`4x6+KG`、`INK_OFF` 等全部未变。具体单位/是否严格一一对应尚未全证实，但可用于
识别“刚打印/复印过”的字段变化指纹。

**重要**：能解析字段 ≠ 理解位域。当前没有 EEPROM 原始地址到字段的映射，也没有
通用“写回备份”命令；不要把 `D=0` 解释为所有内部状态已恢复。

## 九、Service Tool v3400 功能矩阵（我们了解多少）

### Main 标签页

| 控件 | 状态 | 证据/说明 |
|---|---|---|
| Test Print / Nozzle Check / Integration / Cleaning / Deep Cleaning / Panel Check / Auto Cleaning | `[未知]` | 只见 UI；会打印/耗墨/未知写，未捕获协议 |
| EEPROM（Print 报告按钮） | `[已捕获-界面]` | 点击弹 Paper Source（RearTray/Cassette）；未打印；协议未知 |
| EEPROM Save | `[已验证]` | 读取完整 EEPROM 文本；对应 `eeprom-read` 的 32 块读流程；`Save As` 可导出 |
| Clear Ink Counter → Set（Absorber Main） | `[已验证]` | 健康机 `0x0D 0000` 成功；P10 error 009；产品 `clear-counter` |
| Clear Ink Counter → Set（Absorber Platen/其它） | `[不支持-已捕获]` | 在 MP280 上选 `Platen` 点 Set → 官方 `Error 002`，Frida 日志零 vendor SET/GET；工具本地能力表拒绝（推测其它非 Main 选项同样不支持，未逐个点） |
| Ink Absorber Counter → Set（Counter Value 0） | `[已捕获]` | P10 上同一会话发送同一 `0x0D 0000`；健康机未单独复测，可能只是同一清零入口 |
| Ink Absorber Counter → Set（Counter Value 10/20/50） | `[已验证]` | 健康机真实写入 `0x0D 0001/0002/0005` → D=10/20/50%、DF=09/04/01；均可用 Clear→D0/DF01000 归零 |
| Set Destination → Region Set | `[未知]` | 未点；可能是写入配置，高风险，不要盲目试 |

### Other 标签页（已列出控件，绝大多数未测）

- CD-R Correction（Print/Set, X/Y 值）
- LF/EJECT Correction（Print/Set, LF/EJECT Pattern）
- Auto LF/EJ (1)/(2)（Print/Scan/Blank Paper）
- Left Margin Correction（Print/Set）
- Operation：Set Time、PTT Parameter Mode In、**Ink Sensor**、**Head Temp Sensor**
- Wetting Liquid Counter、Panel Rank、Flatbed Scanner

明确结果：**Ink Sensor** 与 **Head Temp Sensor** 在 P10 上点击后都是
`Error! (error code : 002)`，且 Frida 日志显示**零个 vendor SET/握手帧**——这是
官方工具的本地机型能力拒绝，不是通信失败。MP280 可能不支持这两个功能
`[不支持]`。

补充结果：**Wetting Liquid Counter → Set（Counter Value 0）** 在健康 MP280 上
同样弹 `Error 002`，Frida 日志零 vendor SET/GET 帧 → 本地不支持
`[不支持-已捕获]`；Platen absorber 同样被本地拒绝（§9 Main）。

### Auto 标签页

表格列出：Test Print、EEPROM Print、Copy、ADF Copy、LAN、WLAN、Card Board、
PictBridge；底部 Start/Stop。尚未启动任何自动化任务，全部 `[未知]`。

### 错误码（官方 UI 文案 + 公开资料）

| Code | 观察/公开含义 |
|---|---|
| `002` | Ink Sensor/Head Temp Sensor 在 MP280 上得到该错误；公开资料称也可能表示工具/机型不支持该功能 |
| `005` | 公开资料：软件无法识别打印机（未进维修模式、线缆、主板等） |
| `006` | 公开资料：打印机未进入维修模式/连接不稳定 |
| `009` | 公共资料：打印机除废墨计数外还有其它故障；P10 的 B200 正符合。官方工具不会复位，D 不变 |

WIC 的 error code 解释是外部资料，不是 Canon 官方规范：
<https://www.wic.support/canon-service-tool-errors-during-waste-ink-counters-reset>。

## 十、可复用的实验方法：如何拿官方工具当“对照真值”

这一节是给下一位 agent/开发者的操作手册。**先读安全边界，再动手。**

### 10.1 原则

1. 如果能用已获主人授权的正常主机环境，优先用官方 Service Tool 做对照，
   不要为了“隔离”再绕进 qemu/Sandbox 自建环境（除非要运行完全未知二进制）。
   本项目的实际教训：Windows Sandbox、WSL+QEMU、HNS 排障花了很多时间，最后
   直接主机 + Frida 一次就拿到官方真实帧。不要重走这条路。
2. 第三方官方工具只放在 gitignored 的 `state/`、`captures/private/`；不提交二进制。
3. 静态导入检查/Defender 结果不是“绝无恶意”的数学证明；运行前确认授权和隔离
   目录，运行后保留日志。不要执行任何没被授权的未知二进制。
4. 做只读验证优先：`eeprom-read` → `probe`；任何写入只走 `clear-counter` 的
   已实现安全门槛，或先做 dry-run。

### 10.2 主机 Frida 捕获步骤（本项目已验证）

本地私有目录 `state/host-capture/`（gitignored）曾包含：

- `frida-inject.exe`（32 位，Frida 17.32.3；从 GitHub Releases 获取）
- `hook.js`（公开 G6000 项目的 DeviceIoControl 追踪 hook，Frida 17 可用）
- `all4-hook.js`（传输日志 + 内部 hook：`0x9ba0`、`0xc280`、`0x9ed0`、`0xbef0`）
- `dryrun-hook.js`（拦截写、只放行 seed 派生后命令为 `0x10`/`0x15` 的读帧）
- `ServiceTool.exe`、`st3400`（不入库的官方工具副本）

调用（路径有空格时必须**整体加引号**，`Start-Process -ArgumentList` 不自动保护空格）：

```powershell
$wd = (Resolve-Path "state/host-capture").Path
$arg = "-f `"$wd\ServiceTool.exe`" -s `"$wd\all4-hook.js`" -R v8"
Start-Process -FilePath "$wd\frida-inject.exe" -WorkingDirectory $wd `
  -ArgumentList $arg -RedirectStandardOutput "$wd\trace.log" `
  -RedirectStandardError "$wd\trace.err"
```

然后通过电脑控制工具（需主人允许）在官方窗口点需要的按钮；或用产品自己的只读
命令直接读取（推荐，不依赖 GUI）。

### 10.3 Frida 17 的坑

- `Module.getExportByName` 在这个 Frida 17 构建里不存在；用
  `Process.getModuleByName('kernel32.dll').findExportByName('DeviceIoControl')`，
  或 `Module.getGlobalExportByName(...)` 兼容 shim（见 `hook.js`）。
- 模块基址是 `0x400000`；hook 地址要用 **RVA**：`base.add(0x9ba0)`、
  `base.add(0xc280)`、`base.add(0xbef0)`……不要再加绝对地址 `0x40c280`
  （会变 `0x80c280` 导致 access violation）。
- stdout 被重定向时块缓冲：脚本只发少量 `send()` 可能看不到日志。启动时多发几行
  ready 或结束进程刷新；看到 HOOK_READY 才点按钮。
- 同一个目标进程不要再起第二个 `frida-inject -p`；会挂起/无输出。把需要的 hook
  写进同一份脚本，重启目标。
- 32 位 ServiceTool 用 x86 injector；Frida JS 的 `Interceptor.attach` 在
  `this.context.ecx/ebx` 可读 thiscall/fastcall 参数；`args[]` 只包含栈参数。
- 不同时 hook `DeviceIoControl` 和替换它容易乱；dry-run 用 `Interceptor.attach`
  在 onEnter 把栈上的 ioctl code 改成 0、onLeave 返回 1 假成功（`dryrun-hook.js`）。

### 10.4 官方写入按钮的 dry-run 方法

想捕获某个写入按钮的真实 frame 而不改设备：

1. 用 logging-only（`all4-hook`）先看清该按钮是否只读；如果会写，立即停止，
   换拦截 hook；
2. 在 `dryrun-hook.js` 的 `onEnter` 中解密 0x85 SET 的 20B 密文（需要从刚收到
   的 0x82 响应算 seed）；只 `allow` 握手和 cmd `0x10`/`0x15` 的读帧；
3. 其它 `0x220038` 改写为无效 ioctl，`onLeave` 假成功；工具可能因此卡在轮询，
   收集完日志后结束进程即可；
4. 用 `mp280_protocol.decrypt3` 把捕获的密文解回 envelope，再用 block 表还原
   payload。不要根据读不到的设备响应推断“写成功”。

### 10.5 新增一个功能的标准流程

1. **建卡**：在 `docs/PROTOCOL.md`/本手册功能矩阵登记按钮、风险、假设；
2. **只读捕获**：官方工具 logging-only 或直接调用只读协议；收集完整
   request/response 与前后 EEPROM；
3. **解密对照**：用捕获的 `0x82` keyword 计算 seed → `decrypt3` → block 表 /
   envelope 还原；对照静态反编译常量；
4. **实现纯函数 + 真实向量测试**；先只读路径进产品；
5. **写功能**：先 dry-run/拦截验证 intended frame；再实现白名单、显式确认、自动
   备份、单次无重试、写后读回、断电重启持久化；
6. **证据**：把原始 JSON/哈希存私有；在 VERIFICATION/PROTOCOL 记录正负结果；
7. **发布**：bump 版本、CHANGELOG/README/SECURITY/ROADMAP，打 tag 等 Release；
8. **失败也要保留**：error 009/002 是宝贵确定性，不删日志，不改写成“成功”。

### 10.6 本项目的坑与弯路（踩坑清单）

1. **把 MP280 当 Type2**：静态函数里有两个分支（2/3），一开始只猜 type2；
   真机抓包后 `0x409ba0 a5=3` 才确认 Type3。不要用错误分支的 formula 做新候选。
2. **0x82 关键字不是固定值**：我们曾用旧会话的 token 反复构造候选，全部失败；
   每次新会话都要握手取新 keyword/seed。
3. **Type3 ≠ functor2**：`0x40b4f0` 是 type2 send；MP280 的 type3 是 `0x40bef0`。
4. **G6020 固定 LCG seed 不适用**：MP280 envelope 的 16B 随机来自运行时
   MSVC rand/time；但打印机接受任一格式正确随机序列，不必强求匹配旧 seed。
5. **query 0x15，不是 0x26**：EEPROM Save 捕获明确使用 `00020115`；0x26 是
   另一条静态路径，别混用。
6. **逆表 + 错误 out 方向**：对 type2 逆向时曾误把 `0x40b0c0` 逆表直接放进
   out[i] 公式；正确关系见 §5.3 警告。
7. **首个数据块含两个 NUL**：`02 74 01 15 00 00` 的头不能用“含 NUL 就结束”判断。
8. **清零后尾部无 NUL**：健康机复位后 32 块之后可能跟非零残留；必须用
   `\n\r\n\r\n\r` 结束标志并丢弃后续。
9. **P10 error 009 ≠ 协议错**：P10 B200 时官方/自研同帧被拒绝，D 不变；官方
   error 002（Ink Sensor/Head Temp Sensor）是本地能力拒绝且没有 vendor 帧。
10. **不要在 P10 上把反复写当调试**：一次写入后没变化先看 response status
    （0 vs 1）与官方 UI；必要时对照官方工具，而不是重发。
11. **VM 支线**：Windows Sandbox 在 Win11 预览构建上 vGPU/HNS 反复失败，
    WSL 内 QEMU 无 /dev/kvm；清理后已注销 UbuntuBase、删 C:\pixma_vm_share、
    恢复 .wslconfig。后续不要因“安全”自动绕进这条高成本支线。
12. **路径带空格**：`Start-Process -ArgumentList` 不自动给带空格路径加引号，
    曾出现 exit64 / “Unable to spawn executable ... access denied”；路径整体用
    双引号包在参数字符串里。
13. **不要把真实序列号、原始 PSE、私有抓包提交到 GitHub**；公开测试只使用
    合成文本/脱敏向量。

## 十一、仍未解决/下一步实验

优先级从高到低（详细路线见 `docs/ROADMAP.md`）：

1. **全功能矩阵落地**：为 Main/Other/Auto 每个控件记录风险、实际命令码、payload、
   响应、前置条件、效果、可回滚性；
2. **EEPROM 字段字典**：系统做对照实验（不同 D、分量、清零前后、重启、复印/
   打印）解析 D/DF/ER/PC/TPAGE/CH_*/ASF/SC 等；目前只有 D 的语义较确定；
3. **响应状态码/错误码**：特别是 0x0D response status、设备错误 vs 工具本地错误；
4. **备份恢复/回滚**：保存了 EEPROM JSON，但还没有写回恢复命令；需要先证实
   哪些字段可写、地址/校验/风险；
5. **More read-only diagnostics**：只读会话/传感器数据；许多 Other 按钮被机型
   拒绝，需区分“软件功能不支持”与“需要真机写入”；
6. **现代化 UI**：协议/字段字典稳定后，在现有 CL + 模块上做本地 Web/桌面界面，
   保留安全分层（只读/维护/危险区）。

## 十二、快速命令与复现

```powershell
# 开发
uv sync --extra dev
uv run ruff check .
uv run pytest

# 真机只读
uv run pixma-lab devices --json
uv run pixma-lab probe --json
uv run pixma-lab eeprom-read --json

# 写入预览（不发送写命令）
uv run pixma-lab clear-counter --json

# 写入（需终端输入 CLEAR；--yes 用于自动化，必须和 --apply 同用）
uv run pixma-lab clear-counter --apply
```

发布：`v0.1.0-alpha.9`；更新检查硬编码指向
<https://github.com/Gongkddz/pixma-lab> 的 GitHub Releases。
发布验收记录见 `docs/VERIFICATION.md`。

## 十三、参考与来源

- 本项目 [docs/PROTOCOL.md](docs/PROTOCOL.md)、
  [docs/VERIFICATION.md](docs/VERIFICATION.md)、
  [docs/research/v3400-static-analysis.md](docs/research/v3400-static-analysis.md)
- 公开 G6000/G6020 研究（仅作为方法论/对照，具体 MP280 以本项目真机实测为准）：
  - <https://github.com/Jesssullivan/canon-megatank-reset>
  - <https://github.com/Frelsi778877/canon-g6000-win>
- Service Tool 错误码解释（外部资料）：
  <https://www.wic.support/canon-service-tool-errors-during-waste-ink-counters-reset>

## 十四、给下一位 agent 的 2 分钟接手清单

1. 先读本文件 §0–§9，再读 `docs/PROTOCOL.md` 最新段与 `docs/VERIFICATION.md`
   最新段；不要直接运行写入。
2. 确认连接的设备：`devices --json`。维修模式应是 `04A9:12FE`；正常模式 `1746`。
3. 只读基线：`eeprom-read --json`（记录 D、DF、序列号仅私存）；空手绝不先点写。
4. 需要探索新按钮：先 §10 的方法，用 logging-only（只读）或拦截 dry-run；
   保存日志到 `state/` / `captures/private/`，**不入库二进制/真实私密数据**。
5. 任何写操作：先检查 `AGENTS.md`/`SECURITY.md`，更新备份、单次预算、确认、
   写后读回；P10 上 error 009 已知，不要再盲写。
6. 更新 `docs/PROTOCOL.md`、`docs/VERIFICATION.md`、`docs/ROADMAP.md`、
   `CHANGELOG.md`，必要时 bump 版本和 tag；本地与 GitHub 同步。
7. 测试机用完后：正常机断电重启一次回 `04A9:1746` 普通模式；不要让它留在维修模式。

---

*这份手册记录的是截至 `v0.1.0-alpha.9` 的证据。请在每次新发现、失败或新写入
验证后更新它：把事实写准确，把未知保留下来，把踩过的坑写给下一位。*
