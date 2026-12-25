# Service Tool v3400 static analysis (quarantined)

> 研究记录，**未执行、未向打印机发送任何新命令**。第三方工具只保存在被 git 忽略的
> `captures/private/third-party/` 中，不提交源码树、不分发。日期：2026-12-26。

## 获取与隔离

- 线索：easyfixs 博客的 “Download Canon Service Tool v.3400” 页面 → Google Drive 文件。
- 外层 RAR SHA-256：`1239dcd703328ccb734fec7f3a5109a9e306851e56f292200023ed10573aa46f`
  （含 `Password.jpg` 与内层加密 RAR；外层可用官方 7-Zip 列出）。
- 内层 exe（`Service tool v3400.exe`，444,416 字节）SHA-256：
  `ddbf23a7e87ed1041d316353ebc8738877b0e9fd5ce40ec3f7c942be0b9d94c4`。
- 同包 `st3400`（11,462,201 字节）不是代码：它是 24605×24363 RGB PNG 背景图，
  SHA-256 `847070fa816e791e8d3d687b59408ae2f250458ddc207116204f2fdfdbf9c8d0`，无附加数据。
- 包内 `Password.jpg` 宣称工具可能被杀毒软件报为恶意，并建议关闭杀毒/断网运行。
  **未照做，也不在本机执行**。只使用静态工具（pefile、capstone、radare2 + r2ghidra）。

## PE 静态画像

- 32 位 MSVC（linker 9.0），约 2012 年时间戳；无数字签名、无 overlay、无高熵加壳区段。
- 导入：`SETUPAPI`（设备接口枚举）、`KERNEL32`（`CreateFileA`, `DeviceIoControl`,
  `ReadFile/WriteFile`, `GlobalAlloc`, 事件/overlap）、`WINSPOOL`、`ADVAPI32`，
  以及 MFC/GDI/OLE 控件。没有 Winsock/WinINet 导入。
- UTF-16 界面字符串确认功能：EEPROM Information、Test Print、Nozzle Check、Auto/Deep
  Cleaning、EEPROM Save、Clear Ink Counter、Ink Absorber Counter、Wetting Liquid Counter、
  CD-R/LF-EJECT/Left Margin Correction、Panel Check 等，对应本项目手册功能地图。
- RTTI 类名：`EncComm`、`EncCommModeInPTT`、`EncCommService`、`EncDBCmd`、`EncDBFnc`、
  `EncDBMdl`、`CSecurityToolApp/Dlg`。说明业务层不是裸发命令，而是经过会话/加密封装。

## 底层 transport（已从机器码还原的轮廓）

`EncComm` 设备连接类真实 vtable 为 `0x44d6d8`（实例池由构造 `0x40d520` 等管理）。
公开方法是加锁包装器：Open `0x40f1e0`、Close `0x40f210`、Read `0x40f240`、Write
`0x40f280`、Ioctl `0x40f2c0`、Vendor `0x40f300`，分别分派到实际函数
`0x40f350`/`0x40ef70`/`0x40efe0`/`0x40f0e0`/`0x40ced0`/`0x40cfe0`。

- Open：`CreateFileA` 打开设备路径（来自 SetupAPI 枚举）并创建 4 个事件；异步读写用
  OVERLAPPED + `WaitForSingleObject` + `GetOverlappedResult`。
- Ioctl：`DeviceIoControl` code `0x16000c`（异步读类请求）。
- **Vendor transact（`0x40cfe0`）**：请求头为 3 字节：
  `[cmd, high(wValue), low(wValue)]`；写请求在头后附 payload。
  - 读方向用 `IOCTL_USBPRINT_VENDOR_GET_COMMAND = 0x22003c`，仅有 3 字节头；
  - 写方向用 `IOCTL_USBPRINT_VENDOR_SET_COMMAND = 0x220038`，头后接明文 payload；
  - `0x40c450` 是业务层门面，`0x40c330(index, cmd, wValue, is_get, buf, len, &ret, timeout)`。
- **已看到的 cmd 值**（语义未全部还原，**不要直接发送**）：
  - `0x81`：SET 1 字节，随后重复 GET `0x82` 最多 64 字节（Open 后的握手/探测，重试 2 次）；
  - `0x8a`：GET 64 字节；
  - `0x8b`：SET 20 字节；`0x8c`：GET 20 字节（成对请求/应答，业务命令常见）；
  - `0x85`/`0x86`：GET 20 字节；另有 `0x8a` 等。均由业务方法通过 `0x40c330` 调用。
- 观察到的数据混淆：`0x40aaf0` 把 3 字节输入与 `4d 49 53`（"MIS"）逐字节 XOR 后写到输出。
  这说明部分响应/握手是轻量混淆；其他层是否另有加密尚待恢复。

## 业务层与命令数据库（下一步）

- `EncCommService` 全局对象由访问器 `0x409860` 返回；`EncCommModeInPTT` 由 `0x409280`。
  vtable `0x44d244` 有额外方法：`0x409ba0`、`0x409d50`、`0x40a260`、`0x409ed0`、
  `0x409b30`、`0x40a000`、`0x40a150` 等；含 `0x8b/0x8c` 加密封装的方法 `0x4093b0` 在
  `EncCommModeInPTT`（vtable `0x44d1f4`）中。
- 校正后的 `EncCommService` 方法映射（vptr `0x44d244` 起）：`+0x1c` 0x4086f0、
  `+0x20` 0x4088e0、`+0x24` 0x408c90、`+0x28` 0x408900、`+0x2c` 0x408ff0、
  `+0x30` 0x408f20（GET 0x8a）、`+0x34` 0x408a30、`+0x38` 0x408a60（0x81/0x82）、
  `+0x3c` 0x409ba0（0x85/0x86 写20读20）、`+0x40` 0x409d50（异步变体）、
  `+0x44` 0x40a260、`+0x48` 0x409ed0、`+0x4c` 0x409b30、`+0x50` 0x40a000、
  `+0x54` 0x40a150、`+0x58..0x60` 0x409b70/0x409b80/0x409b90。
- `EncDBCmd`（vtable `0x44d59c`）是 16 字节记录的查表器：记录键为命令/功能 ID，含若干
  字节/字字段与指针；`EncDBFnc` 与 `EncDBMdl` 分别管理功能/型号记录。数据来源与解密
  尚未定位（构造函数只接收外部指针+数量）。
- 需要继续：反编译 `EncCommService` 的功能方法（`0x409ba0` 等）与 UI 调用链
  （`0x402050`、`0x402710`、`0x407000` 等），找出 EEPROM Save/Ink Absorber Counter
  对应的功能 ID 及 20 字节封包；同时恢复会话密钥/校验。

### 数据库表已定位（但语义未解码）

静态构造器在 `0x449610`/`0x449640`/`0x4495d0` 附近初始化三个全局对象：

| 对象 | 数据地址 | 数量 | 记录长度 | 已知结构 |
|---|---|---:|---:|---|
| `EncDBCmd @0x462ab8` | `0x45caf8` | 43 | 16 | ID (u32)、附加字节指针、若干字节、u16；方法 `0x40a400(3)` 返回该表 |
| `EncDBFnc @0x462ac4` | `0x45cda8` | 33 | 8 | 两个 u32（如 1→0x10、5→0x03…） |
| `EncDBMdl @0x462ad8` | `0x45fbe8` | 49 | 20 | 名称指针、两 u32 标志、能力表指针、0 |

- `EncDBMdl` 中 **MP280 series 出现两次**（记录索引 11、12；标志 `0x10300000/0x19901040`
  与 `0x20302000/0x99902040`），二者都指向同一能力表 `0x45db10`。iP2700 系列用另一张
  表 `0x45da88`。
- `0x45db10` 起的 dword 序列含 `0x14,0x13,5,0x15,0xc,4,0xd,9…` 等编号及指向
  `0x45f220+` 的参数/默认值结构指针；这些编号很可能是功能/配置项，但尚未与
  EEPROM Save、Clear Ink Counter 等名字对应。`EncDBCmd/Fnc` 也可能是加密封装参数表而非
  直接协议命令表，不能先下结论。
- 下一步：把这些表与 UI 命令/按钮处理函数和 `EncCommService` 发送包装（0x409ba0 等）
  交叉引用，确认功能 ID → 20 字节封包的构造与加密，再决定是否可安全发送只读命令。

## 2026-12-26 真机只读 GET 验证（E1，不属于静态逆向）

在 UNIT-B（`04A9:12FE`，维修模式）上仅发送 `IOCTL 0x22003c` + 3 字节头 `8a 00 00`：
三次均 `ok=true`、返回恰好 20 字节，响应三次一致：
`e790a7848ba005c17e2d4f56fcf49cd4b357b4e9`。同批 GET-only 探测：`0x86` 成功但 0 字节；
`0x82`/`0x8c` 返回 Win32 error 31。无任何 SET payload；详见 `docs/VERIFICATION.md` 与
`captures/private/experiments/`。响应含义尚未确认。

随后按静态代码 `0x408a60` 的顺序在 UNIT-B 仅发一次通信初始化 SET 0x81（4 字节
`81 00 00 03`）后 GET 0x82（`82 00 00`）：前者成功，后者成功返回 3 字节 `338ef7`。
实验 JSON SHA-256 `fad05cda…8f16`；设备仍为 `04A9:12FE service`，GET 0x8a 仍返回
原 20 字节。未继续发 0x85/0x86 等其他 SET，未写 EEPROM。

排除检验：该 20 字节不等于标准 1284 标识的 SHA-1（ASCII 为 `5744b91f…`，UTF-16LE 为
`fc58d5c6…`），因此不是“标准 1284 ID 的简单哈希”；更可能是设备固件/校验字段。

### 0x40b6a0 的自定义变换结构

- `0x40b290` 按一个类型值（0–4）把 20 字节初始化为五套不同的置换表；
- `0x40ae00` 按另一个类型值（0–6）把 20 字节初始化为七套不同的常量/代换表；
- `0x40b460` 与其配合使用这些查表数据。`0x40b6a0` 是带 PLU/置换查表的自定义
  20 字节分组变换，**不是可直接用 hashlib 替代的标准 SHA**；完整逆变换仍需继续。

### 核心方法补充（r2ghidra）

- `0x4086f0(self, functionId, flag)` 从 `EncDBFnc`（全局对象 `0x462ac4`，访问器
  `0x40a670`）查/设置功能范围：比较当前函数索引与表内上下界，不在范围返回状态 7。
  高层 `0x402710` 先调用它，再进入后续会话。
- `0x408850(self, ptr20)` 把 20 字节块拆存到对象：偏移 `+0x14..+0x17` 为 4 个模式/类型字节，
  `+0x18..+0x27` 为 16 字节字段。`0x408890` 请求校验时要求响应的字节 2、3 等于对象
  `+0x16/+0x17`，并转交 vtable+0x14 的算法检查。**推断：这 16 字节是会话密钥/认证块**，
  4 字节为会话标识/模式；尚待算法实现证实。
- `0x408770` / `0x4087e0` 按首字节 1/2/3 分派到 `0x40ab20`/`0x40ac90`（类型1）、
  `0x40c220`/`0x40c240`（类型2）、`0x40c280`/`0x40c2a0`（类型3）共六套算法例程，
  说明存在可切换的加密/校验算法组。
- `0x408900(self, outByte)` 通过 Ioctl 门面 `0x40c300` 读取最多 1024 字节（超时 1000ms）
  再交 `0x408650` 解析，路径为 `IOCTL` 代码 `0x16000c` 系列，不像商品数据写入；
  但语义未确认，也未发送。
- `0x408c90` 会通过 `EncDBMdl`（`0x40a730`）查询型号相关值；高层 `0x402050` 之后发送的
  6 字节 `{00,04,01,10,g959,g958}` 与 4 字节 `{00,02,01,26}` 是状态/模式设置类控制块，
  不是已确认的 EEPROM 读取命令。

### 算法例程与 challenge 生成（继续）

- 类型 1 的两支 `0x40ab20` / `0x40ac90` 已完整还原：对 20 字节做固定位置重排，
  每个输出字节 = 输入字节 XOR 4 字节密钥循环字节 XOR 固定 ASCII 常量。密钥参数为 0
  时取 `0x20071024`，为 -1 时取 `0x24100720`。它是可逆的轻量混淆，不是强加密。
- 类型 2 的转发例程调用 `0x40b4f0` / `0x40b6a0`；类型 3 调用 `0x40bef0` / `0x40c0a0`。
  其中 `0x40b6a0` 是 20 字节的多轮混合（含动态移位/查表/异或），明显比类型 1 复杂；
  其精确数学形式尚未还原。
- `0x409ed0` 生成/更新 20 字节会话块：写入 `byte0=0`、`byte1=0x12`、使用运行时 PRNG
  生成 16 字节随机字段，再按 `EncDBCmd` 记录（`0x40a400` 依第三字节/类型获取）改写字段。
  说明它不是固定口令，而是随运行生成 challenge/会话描述。
- `0x8a` GET 的 64 字节响应在 `0x408f20` 中还会交给 `0x40b6a0` 折叠为 20 字节并转
  `0x401840` 处理。按项目安全红线，未确认语义的 GET 同样不向真机发送。

### MP280 能力表的候选分组

`0x45db10..0x45dca0` 共 100 个 dword。从偏移 0 起按 12 字节（3 dword）试分组，可读成：

```text
[0,0,0], [1,0x45f220,1], [0x14,0x45f308,1], [0x13,0x45f3f0,1], [5,0,0],
[3,0x45f4d8,1], [0x15,0,0], [0xc,0,0], [4,0x45f5c0,1],
[0xd,0x45f6b0,2], [9,0x45f9a0,2], [2,0,0], [0x17,0,0], [0x14,0,0], ...
```

其后约从索引 42 起又出现另一组类似记录（含 0x45f228/0x45f310/0x45f3f8 等指针与
`18/1d/1e/1c/1f/1b/20` 等编号）。它看起来像两组“编号 + 参数/默认值指针 + 标志”的
功能记录，但仅是结构假设；尚未与界面按钮或 `EncDBFnc` 的功能表对上号。

## 当时限制（早期静态快照；后续真机闭环见 HANDBOOK）

- 本文件前半部分写于真机验证前；当时仅发送标准只读 `IOCTL_USBPRINT_GET_1284_ID`。
- 2026-12-26 后续进展：主人授权主机运行官方工具并使用 Frida 对照后，已确认
  MP280 为 Type3、seed 由 0x82 keyword 变换、`0x40bef0` 自研实现通过向量验证，
  且正常机 Clear Main 真机成功/重启读回。最新状态以 [HANDBOOK.md](../../HANDBOOK.md)
  与 [VERIFICATION.md](../VERIFICATION.md) 为准；本节保留为静态分析原始记录。
- 不可仅把第三方 exe 的静态反编译/执行结果当事实；真机结论仍走机型白名单、写前备份、
  单次写入、读回与重启证据流程。

## 公开先例：MegaTank/G6020 同族协议（2026-12-26 检索）

- 作者 Jess Sullivan 的逆向记录：
  - <https://www.transscendsurvival.org/blog/clearing-canon-5b00-lock-native-key-free-megatank-reset>
  - <https://github.com/Jesssullivan/canon-megatank-reset/blob/main/docs/research/canon-service-mode-field-guide.md>
  - 代码仓库 <https://github.com/Jesssullivan/canon-megatank-reset>（zlib License；仅作私有参考研究，不把其数据/代码直接当本项目自有实现）。
- 该 G6020 记录确认同族骨架：`0x81` 明文会话初始化 → `0x82` 设备关键字 → `0x85` 的
  `85 00 00 || 20B 密文` → `0x86` 通常为空（不能以空回复判失败）；`0x8c` 随会话变化。
- 其公开资料指出 functor2 使用 5 组 20B index 置换、7 组 20B code 数组、3 组 shift 程序；
  这正是本项目从 MP280 v3400 反汇编得到的 `0x40b290`（5 套20B置换）、`0x40ae00`
  （7 套20B常量数组）、`0x40b460`（4字节shift表）。`0x40b6a0` 的循环形态与 functor2
  的 recv 方向一致；`0x40b4f0` 很可能是 send 方向。
- **关键差异：公开 G6020 表与 MP280 的实际表不同。** 本项目已从 MP280 二进制独立抽取
  5 套 index、7 套 code；离线用 `0x40b6a0` 形态与绑定关键字 `a4 7e c7 00` 解
  P10 的 0x8a 20B 响应，未得到可读文本/小计数，说明 0x8a 不走该读编码或其内容不透明。
- **安全红线：** G6020 资料中的 reset operands（如 `10 07 7c`、`0d 00 00` 等）只适用于
  其验证机型，绝不能照搬到 MP288/MP280。MP280 的功能命令、envelope function-block、
  seed/绑钥细节仍需从 v3400 自身恢复。

### EncDBCmd = functor3 function-block 表（已确认结构）

`EncDBCmd` 的 43 条 16 字节记录不是普通命令表，而是 functor3 的 **function-block**：
每条记录按 `id`（= app_frame[3] 命令 code）查表，字段为：

- `rec+4`：u32 指针，指向 `index_count` 个“载荷散列偏移字节”数组；
- `rec+8`：`index_count`；
- `rec+9`：`special` 写入偏移（相对 envelope 的 +4 之后）；
- `rec+10`：`special` 写入值；
- 其余字节暂未用（可能为其他 envelope 参数/校验）。

静态核对的两个关键块与公开 G6020 表的形状一致：

| code | MP280 index_count | index 字节（ptr） | special |
|---|---:|---|---|
| `0x10` | 2 | `09 05` | offset `01` := `0xDD` |
| `0x26` | 0 | — | offset `01` := `0x19` |

高层 `0x402050` 发出的两个 app frame 正对应它们：
`00 04 01 10 g959 g958`（6B selector，code 0x10；G6020 用 payload `07 7c`）和
`00 02 01 26`（4B query，code 0x26）。这强烈说明 0x402050 是“selector → query”的
状态刷新流程，但 `g959/g958` 当前值/语义未确认，仍不向真机发送 0x85。
下一步：按公开先例的 functor2 send 方向实现编码器，用我们自己的 index/code/shift 表
和绑定关键字验证；再确认 0x402050 的默认参数后才能构造第一条 0x85。

### 离线 functor3 编码器（未发送）

- 公开 G6020 的 Ground Truth 表明 `0x40aaf0` 输出的 3 字节需反序：P10 的
  `GET 0x82` 响应 `33 8e f7` 对应真实绑定关键字 **`00 c7 7e a4`**（seed `0x00c77ea4`），
  而不是此前写的 `a4 7e c7 00`。
- 私有离线脚本 `captures/private/third-party/analysis/mp280_cipher_probe.py` 已按
  functor2 send 方向实现 index/code/shift transform、function-block envelope
  （`00 12 01 code + LCG16`；special 覆盖；indexes 散列；未确认参数暂用 LCG 默认）。
- 生成的候选（20 字节 payload + 3 字节 wire 头，尚未发真机）：
  - `0x26` query frame：payload `3cc0cbc3a5f60ef5c80930bc09c923b9cdccc182`；
  - `0x10` selector（payload 占位 `07 7c`）：payload
    `3cc0fdc3a5dc0ef5c809d9bc09c923b9cdccc146`。
- send→recv 往返自检通过。但 G6020 的 `10 07 7c` operand 不能直接证明 MP288 的
  `g959/g958` 默认值；`0x26` 是否必须紧跟 selector、以及 0x26 的语义尚未确认。
  编写该段时尚未发送 0x85；后续的真机试验见下段。

后续：该 functor2/functor3 实现已用 G6020 公开 Ground Truth 向量逐字节验证一致。
在 P10 上试发两组 0x85（selector 10 payload 0000/077c + query 26），DeviceIoControl
均成功，但 GET 0x86 始终为空；设备仍稳定返回 GET 0x82 的 `338ef7` 和 GET 0x8a 的
20 字节。0x86 空回复可能意味着 0x26 本身不回复、selector 参数不符或绑定 seed 未对齐，
因此尚未取得任何业务数据，也未进行 EEPROM/计数器写操作。

### MP280 envelope PRNG 与 G6020 的差异（可能导致 0x85 未生效）

- MP280 v3400 二进制中**不存在** G6020 的固定 LCG 种子常量 `0x12345678`；
- `0x409ed0` 的随机 16 字节调用链：
  - `0x431ed3` → `KERNEL32!GetSystemTimeAsFileTime`；
  - `0x43261b` → 设置 MSVC CRT 的 `rand` 种子；
  - `0x43262d` → `s = s*0x343fd + 0x269ec3; return (s>>16)&0x7fff`（MSVC rand）。
- 即 MP280 的 envelope 16 字节是**运行时动态种子**生成的合法 MSVC LCG 序列；上一组
  真机候选借用了 G6020 固定种子产生的 16 字节，可能因此未被 MP280 固件接受。
  下一步应在离线脚本中模拟该运行时种子路径（至少生成合法 MSVC `rand` 序列）再试。

### 加密类型不是常量 3，而是 0x408c90 的运行时输出

- 回看 `0x402050` 开头：它先调用 EncCommService vtable+0x24（`0x408c90`），把返回值写进
  局部 `[esp+0xc]`；这个字节随后作为 `0x409ba0` 的 `param6`，又被 `0x408770` 当作
  加密类型分派到 1/2/3 型。
- 因此“MP280 走 G6020 的 type3/functor3”只是假设，并不是已证实事实；若 `0x408c90`
  返回 1 或 2，之前按 type3 生成的 0x85 候选会被设备拒绝。
- 需要继续还原 `0x408c90 → EncDBMdl` 对 MP280 的记录/输出；`0x408c90` 会调用
  `0x408f20`（GET 0x8a）与 `0x408ff0`，再通过 EncDBMdl 的访问方法取模型相关字节。

### 第二公开实现确认 0x86 可返回数据；MP280 很可能是 type2

- 第二个公开项目 `Frelsi778877/canon-g6000-win`（C#）的 read 路径：
  `0x81→0x82` 后发 selector `85 00 00 || enc(85 00 00 10 07 7C)`，再发 query
  `85 00 00 || enc(85 00 00 15)`，随后 `GET 0x86` 返回 20 字节加密块，解码为 ASCII。
  即 `0x86` 并非总是空；正确 query 应有数据。
- 砖头按 MP280 表/type3 生成了 query 0x15 的候选
  `8500003cc0f8c3a5f60ef5c8c530bc09c923b9cdccc1a4`，在 P10 上与 selector 077c 一起发送：
  两个 SET 均 USB 成功，但 `GET 0x86` 40 次轮询仍 0 字节。原始 JSON SHA-256
  `0b1bf53b…3943e`。这进一步说明 MP280 的加密类型或 seed 不是目前 type3 假设。
- `EncDBMdl::0x40a7b0(modelString, rangeValue)` 的返回码有两条：若 `rangeValue` 落在匹配
  型号记录的**第一区间**返回 **2**；否则检查第二区间/到最后返回 **3**。这很像
  加密 method/type 选择；MP280 很可能是 **2**，而 G6020 是 3。下一步应转向
  type2 的 `0x40b4f0/0x40b6a0` 直接变换，结合 v3400 的 `0x409ed0` 确认 20B 明文构造。
- 后续真机试验：按 type2 直接 functor2 send，用零填充 app frame（selector `10 077c`、
  query `15`）生成候选；SET 成功但 0x86 仍全空。说明“type2 + 零填充 20B 明文”的
  具体构造不对；type2 的 20B 输入必须继续从 0x409ba0 的缓冲初始化还原，不能继续猜。

### 缓冲/置换方向进一步核对（仍为负结果）

- `0x409ba0` 汇编确认：20B 缓冲先用 5 个 dword 清零，再经 `0x431fc0(buffer, frame, len)`
  普通 memcpy 写入 frame；随后 `0x409ed0(type, buffer)`。当 type!=3 时 0x409ed0 不做
  EncDBMdl 改写，所以 type2 明文正是“frame + 零填充 20B”。
- `0x40b4f0` 的 send 使用 `0x40b0c0` 生成的 index 表 S（它是 `0x40b290` 各置换 R 的逆），
  循环是 `out[S[i]]=in[i] ^ codes[i] ^ (seed>>shift[i&3])`（**codes/shift 用循环下标 i，
  不是 S[i]**）。令 j=S[i]，等价于公开代码用原 R 表做 `out[j]=in[R[j]] ^ codes[R[j]]...`。
  **因此此前用 R 表做 send=True 的公式是正确的，不能把逆表直接套进 send=True 的 out[i]
  写法**；后一尝试为反向错误，已排除。
- type2 的 20B 零填充明文（R 表 send）和逆表变体在 P10 上都只得到 0x86 空；
  type3 用时间播种 MSVC rand 动态 envelope 的变体也为空（JSON SHA-256 `e2f38042…c1fd`）。
  目前能排除：固定/动态 envelope 随机源、index 表方向、单纯零填充 type2。
  未排除：实际 method 是 2/3 哪个、query/app frame 选择、seed 或会话前置是否还有步骤。

### method 判定：0x40a7b0 是 16 位版本范围比较

`0x40a7b0` 汇编用 `cmp word [record+4], bp`、`word [record+6]`、`[record+8]`、`[record+0xa]`
将 16 位版本参数与两段范围比较。按 MP280 型号记录字段拆成 u16 后：

- 记录 1（flags `0x10300000 / 0x19901040`）：范围 `0x0000–0x1030` → **返回 2**；
  范围 `0x1040–0x1990` → **返回 3**。
- 记录 2（`0x20302000 / 0x99902040`）：范围 `0x2000–0x2030` → 2；
  `0x2040–0x9990` → 3。

所以 type 不是固定 2 或 3，而取决于设备返回的版本参数如何编码。1284 标识写着 `VER:1.050`：
若解析为十进制 1050（`0x041A`）→ 落在第一段 → **type2**；若按十六进制 0x1050 解释 →
落在第二段 → **type3**。下一步查 `0x408c90`/`0x408ff0` 从 VER 串到 16 位参数的换算。

实测：P10 上只读 `DeviceIoControl(0x16000c)` 返回 166 字节 ASCII，内容含
`VER:1.050`（同 1284 ID，无 `a7a7` 前缀）。`0x408ff0` 会调用 `0x408620` 做 5 字节子串、
再按 `'.'`（0x2e）切分并以 `strtol(..., base=16)` 转成写入的 u16；但这些辅助函数
具体截取哪一段仍需对照实际字符串确认。目前 **VER -> 16位 method 参数**尚未完成。

补充真机负结果：type2 零填充真实 v3400 帧（selector 0000、query 26）也 SET 成功但
GET 0x86 60 次为空（JSON SHA-256 `bcca9f2f…a68a`）。可见即使补上真实 query 26，
当前 type2/type3 加密或绑定仍未成立；不能继续靠猜。下一步需精确确认 method 的 16 位
版本参数，或取得一次真正成功的工具发送帧作为对照。

## 最终闭环（2026-12-26，alpha.8）

- 真实官方工具捕获证明 MP280 走 **type3**（`0x409ba0 a5=3`），不是 type2。
  seed 由 `0x408a60/0x40aaf0` 从 0x82 3 字节 keyword 变换得到，并在 `0x409ba0 a2` 验证。
- type3 加密 = `0x40c280 → 0x40bef0`，不是 functor2 `0x40b4f0`。`0x40bef0` 用
  `0x40bac0/0x40b820/0x40be60` 三张表，算法与 `mp280_protocol.py` 一致，
  两组官方明密文逐字节匹配。
- `0x409ed0` 生成 envelope：`00 12 01 cmd` + 16B MSVC rand（时间种子）；0x10 的
  特殊字节 0xDD、indexes [9,5]，0x15 的特殊字节 0x6D。真机读取使用 selector
  `000401100000` 后 query `00020115`，再 GET 0x86 收 32 个 20B 块。
- 官方 EEPROM Information 与自研 `eeprom-read` 读数一致：`D=020.7`，`DF=00003`，
  `MP280 V1.050`；至此只读 EEPROM 链路闭环。写入/清零仍未实现。

## Clear Ink Counter 候选（2026-12-26 dry-run）

- 在 `DeviceIoControl` 拦截保护下点击 Clear Ink Counter Set，捕获工具意图：
  handshake → selector 0x10 → **cmd 0x0D**（envelope 解密），其余一律拦截。
- cmd 0x0D block：indexes [3,4]，special offset 5=0x01，payload 0000；受拦截密文可由
  `encrypt3` 精确重放。写后 GET0x86 响应内容与真实生效尚未验证；P10 dry-run 后
  D 仍 20.7。该帧仅为候选，不可直接发布为清零功能。

## 真机 0x0D 结果（2026-12-26）

官方与自研均尝试 `0x0D 0000`；官方 UI 返回 `Error! (error code : 009)`，自研收到响应但
D 未变。error 009 = 打印机存在其它故障；P10 的 B200 导致复位被拒。0x0D 语义和成功
写后效果仍未验证，不能发布为清零功能。

## 0x0D 在正常机的最终验证（2026-12-26）

健康正常机写前 D=53.1/DF=00000 → 单次 0x0D 写后 D=0.0/DF=01000（仅两字段变化）；
断电重启回普通模式正常复印一页，再进维修模式读到 D=0.2/DF=00499（复位持久化，增量来自
复印）。P10 同帧返回 status 01/官方 error 009，属于 B200 等其它故障拦截。
