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

**结果：通过。** 使用从 GitHub Release 手动下载、校验并解压的 `alpha.3` exe
（不是源码或本地构建）。

1. GitHub Release `v0.1.0-alpha.3` 资产 zip 的 SHA-256：
   `138d48de2271ab471eedf708527576c133055da2d884fd5d1faf9b39f44ab611`，与 Release
   `SHA256SUMS.txt` 一致；解压 exe 的实际 SHA-256：
   `ef5afb6ecbdcca7204bcf00068ff1440fa6f235c2e8f1c9e2f2cbb7c3a635fd4`。
2. 运行旧 exe：

   ```text
   > .\pixma-lab.exe update install --yes
   已下载、校验并准备更新到 0.1.0-alpha.4。
   本程序退出后，辅助进程会等待并替换 exe；成功后重新运行 pixma-lab version 验证。
   install_exit=0
   updated_after_seconds=2
   ```

   （上例省略了两行完整本机路径；实际输出包含备份路径与日志路径。）
3. 更新后文件与日志：

   ```text
   pixma-lab.exe      7894b90dca3433c3ed350565adf49029ff8a6f2c886cf2981812add5eee96fde
   pixma-lab.exe.bak  ef5afb6ecbdcca7204bcf00068ff1440fa6f235c2e8f1c9e2f2cbb7c3a635fd4
   ```

   `pixma-lab.exe version --json` 报告 `0.1.0-alpha.4`；安装日志：

   ```text
   helper started for pid 23396
   updated to 0.1.0-alpha.4
   ```

4. 从 GitHub 单独下载 `v0.1.0-alpha.4` 的 zip：资产 SHA-256
   `71711c614d040d37fe82ad9cb4755a744eb14cd6132a4c73fba14e9782d1ad9b`，与
   `SHA256SUMS.txt` 一致；其中 exe 的 SHA-256 正是
   `7894b90d…6fde`，与更新后的 exe 逐字节一致；`.bak` 的 SHA-256 正是原 alpha.3 exe。
5. 更新后再次 `update check --json`：`current=0.1.0-alpha.4`、
   `latest=0.1.0-alpha.4`、`has_update=false`。

> 观察：`alpha.4` 刚发布后第一次 `update check` 时，GitHub API 短暂仍返回
> `alpha.3`；片刻后 `update install` 正常发现并安装了 `alpha.4`。这是 GitHub
> Release 的传播延迟，不是客户端错误；遇到刚发布的版本请稍等再查。

## alpha.4 → alpha.5：第二次真实自更新 + watch 冒烟

**结果：通过。** `alpha.5` 新增只读 `watch`；同时验证修复后的自更新器能继续跨版本工作。

- 本地：Ruff 通过，41 项 pytest 通过；构建后的 exe 自检 `version` 为 `0.1.0-alpha.5`。
  普通模式只读 `watch --polls 1 --json` 快照包含 3 个节点（复合父节点 + MI00 + MI01）。
- Release 工作流 51820027935 成功；资产 `v0.1.0-alpha.5` 的 zip SHA-256：
  `0e89473416f4bf0d69ec21810054cb53cd6a461c1d68c3dc677268ff1a68d918`（与 `SHA256SUMS.txt` 一致）；
  包内 exe SHA-256：`1a7397c6f0c14ac7ab42886dc234c8ed8a366b73a91cdda333a4fb6421c90587`。
- 从上一轮真实更新后的 `alpha.4` exe 运行 `update check --json`：识别到 `alpha.5`
  （`has_update=true`）。运行 `update install --yes`：约 2 秒后 `version --json` 报告
  `0.1.0-alpha.5`。日志记录 `helper started for pid 30912`、`updated to 0.1.0-alpha.5`。
- 哈希核对：
  - 更新后 `pixma-lab.exe` = `1a7397c6…0587`，与 GitHub `alpha.5` 包内 exe 逐字节一致；
  - `pixma-lab.exe.bak` = `7894b90d…6fde`，即原 `alpha.4` exe；
  - 二次 `update check --json`：`current=latest=0.1.0-alpha.5`、`has_update=false`。
- 更新后的 exe 运行 `watch --polls 1 --interval 0 --json` 成功输出普通模式快照。

## alpha.5 → alpha.6 + UNIT-B 维修模式只读首测

**结果：通过。** 本次同时完成发布链验收与第一项真机维修模式只读通信。

- 本地 Ruff 与 48 项 pytest 通过；实机 `probe` 在维修模式 `04A9:12FE` 上发送标准
  `IOCTL_USBPRINT_GET_1284_ID`，返回 167 字节（`a7 a7` 前缀 + ASCII 字段）；
  原始 JSON 证据哈希 `42501a4900ded036ee2df4be420cb3e7f2e4ee5cd51a3baa1ee1b661e0415281`。
- 维修模式重枚举：用户按 5 次 Stop/Reset 组合键后，`watch` 记录 `01:17:16` 普通模式
  3 节点移除、`01:18:05` 单一 `12FE` 加入；Windows 接入提示音；电源灯亮、警告灯间歇闪 4 下。
- Release 工作流 51822136754 成功；`v0.1.0-alpha.6` 资产 zip SHA-256：
  `a061f87f6f3aeb6e5034197e0f962dfbca3e2f632b8ce286a66f9105ad02c1b4`（与校验和一致），
  包内 exe SHA-256：`48ace9f7578c9b87bf7d3c6bb46c650c689b269ac72b344b742c67437be2f3fd`。
- 用上一轮更新后的 `alpha.5` exe 从 GitHub 自更新到 `alpha.6`：约 2 秒完成；更新后
  exe 哈希与官方包一致；`.bak` 哈希为原 `alpha.5`（`1a7397c6…0587`）；日志记录
  `helper started for pid 27412`、`updated to 0.1.0-alpha.6`；二次检查 `has_update=false`。
- 更新后的 `alpha.6` exe 对仍在维修模式的 UNIT-B 成功执行 `probe`，返回同一 1284 标识。

当前最新可用预览：`v0.1.0-alpha.6`。截至 alpha.6 的验收时尚未发送 vendor 命令；其后
仅做了下面的 GET-only 研究实验。**尚未读取 EEPROM，未发送 vendor SET 或任何写入。**

## 2026-12-26：首次受控 Vendor GET 只读实验（UNIT-B，维修模式）

- 证据依据：对隔离 Service Tool v3400 的静态逆向显示 Vendor GET 使用
  `IOCTL_USBPRINT_VENDOR_GET_COMMAND`（`0x22003c`）、3 字节头 `[cmd, wValue hi, wValue lo]`；
  `0x8a` 方法只发 GET，不带任何 SET。
- 在 UNIT-B（`04A9:12FE`，维修模式）上手工发送且**只发送** `GET 0x8a` 头 `8a 00 00`，
  请求 256 字节缓冲区：
  - 第 1 次：`ok=true`，`returned=20`，响应 `e790a7848ba005c17e2d4f56fcf49cd4b357b4e9`；
  - 第 2 次：同响应；第 3 次：同响应。每次重新打开设备，间隔约 0.4s。
  - 首条原始证据（gitignored）：`captures/private/experiments/vendor_get_8a_20261226T022257.json`，
    SHA-256 `b4fc473bb8fa143db66807b0c8757c09f0a37ab4df0a979f65469527ff697a33`。
- 同一时段的其它 GET-only 探测（均无 SET payload）：
  - `GET 0x86`：`ok=true`，`returned=0`；
  - `GET 0x82`：`ok=false`，Win32 error 31；
  - `GET 0x8c`：`ok=false`，Win32 error 31。
- 实验后 `devices --json` 仍显示 `04A9:12FE service`；未读 EEPROM、未清零、未写入。
  20 字节响应的语义尚未确认（可能是设备标识/校验值），不能当作废墨计数。

### 后续：Service Tool 握手实验（02:33:45）

- 依据静态逆向 `0x408a60` 的通信初始化顺序：`0x81` 写 1 字节参数（高层传入 3），
  然后重复 `0x82` GET 最多 64 字节。
- 在 P10 UNIT-B 上仅发一次 `SET 0x81`，请求 `81 00 00 03`（IOCTL `0x220038`）：
  `ok=true`；随后同一句柄 `GET 0x82` 请求 `82 00 00`：`ok=true`，返回 **3 字节**
  `33 8e f7`。这是通信模式初始化，不是 EEPROM/计数器写入。
- 原始证据（gitignored）：`captures/private/experiments/vendor_handshake_81_82_20261226T023345.json`，
  SHA-256 `fad05cdadaadc0e0725fe8cfc4dedc966c12eee2111b26cb7f81115610338f16`。
- 按工具自身 `0x40aaf0` 的 `"MIS"` XOR 规则，`33 8e f7` 解成字节 `a4 7e c7`（补零为
  32 位 `0x00c77ea4`）；后续高层代码会把它作为会话参数填入 6 字节/4 字节控制块。
- 实验后设备仍 `04A9:12FE service`，`GET 0x8a` 仍返回同一 20 字节；之后停止，未发
  0x85/0x86 等其他 SET，未读 EEPROM、未清零。

### 握手模式保持与后续 GET-only 探测（02:35:56）

- 重新打开设备后**不发送 SET**直接 `GET 0x82`：仍成功返回同一 `33 8e f7`，说明通信模式
  在维修模式会话内保持，不需要每次重新发送 0x81。
- 同一会话随后仅发 GET：`0x86` 成功但 0 字节；`0x8c` 失败 Win32 error 31；
  `0x8a` 仍返回原来的 20 字节。没有新的可读业务数据。
- 原始证据：`captures/private/experiments/vendor_handshake_followups_20261226T023556.json`，
  SHA-256 `e6bad47733e4be7f0cfc4e00ba4cfa986b85cacfc1c785bd943060a94deec7ab`。
- 实验后设备仍 `04A9:12FE service`；未发 0x85、未发其它 SET、未读 EEPROM/未写入。

### 首次加密 Vendor SET 0x85 候选实验（02:44:41、02:45:05）

- 先验证离线编码器：按公开 G6020 的 Ground Truth 表/密钥跑同一 functor2+functor3 实现，
  产出 `850000dbbb006759a1b01f842fd583044a3ac351d2b1ef`，与公开捕获逐字节一致。
- 用 MP280 自己的表、绑定关键字（seed `0x00c77ea4`）和 function-block 生成：
  - selector `10` payload `0000` → `8500003cc0fdc3a5db0ef5c809a5bc09c923b9cdccc146`
  - selector `10` payload `077c` → `8500003cc0fdc3a5dc0ef5c809d9bc09c923b9cdccc146`
  - query `26` → `8500003cc0cbc3a5f60ef5c80930bc09c923b9cdccc182`
- 在 P10 上两组实验各发一次 selector + query（SET 0x85，Internet IOCTL `0x220038`），
  `DeviceIoControl` 均返回成功；随后 GET `0x86`（三/二十次轮询）始终返回 0 字节。
  这可能是 0x26 本来无回复、selector 参数/上下文不符或绑定密钥仍未对齐，未作定论。
- 原始 JSON（gitignored）：
  - `vendor_85_selector10_query26_20261226T024441.json`，SHA-256
    `2d61fc730821d20e07d85e7bdffd28cf2a83121eb248a829a68baee42e520af0`；
  - `vendor_85_selector10_077c_query26_20261226T024505.json`，SHA-256
    `206e8befe56796543cc7fe267a07e321208c7561977aa2fdfa55a5f0d8afd4d7`。
- 实验后设备仍 `04A9:12FE service`，GET 0x8a 仍返回原 20 字节；没有执行 EEPROM 读值、
  计数器清零或已知配置写入操作。
- 追加公开同族实现对照：C# `canon-g6000-win` 的读取路径用 `query 0x15` 后经 `0x86`
  返回 20B 加密 ASCII。按 MP280 type3 候选在 P10 上试发 selector 077c + query 15：
  SET 均成功，`GET 0x86` 40 次轮询均为 0 字节。原始 JSON
  `vendor_85_query15_20261226T025152.json`，SHA-256
  `0b1bf53be9923ba9d1b3836842a64fbd5bbcf625ccd940e2157f56be1d63943e`；
  实验后设备仍 `04A9:12FE service`、GET 0x8a 仍返回原 20 字节。说明 query 0x15 在
  MP280 的 type3 假设下未生效，下一步应转查 EncDBMdl 返回的 method=2 路径。
- 尝试 type2 假设：将 selector `00 04 01 10 07 7c + 14×00` 与 query
  `00 02 01 15 + 16×00` 两个 20B 块直接做 functor2 send（seed `0x00c77ea4`），
  得到 payload `aac4fdcaa5dbe0c4c8a8a5dd8aa6ecaf53c188e7` 与
  `aac4f8caa5dbe7c4c8a8a5dd8aa6eca953c1889b`；在 P10 上 SET 均成功，GET 0x86
  40 次仍全空。原始 JSON `vendor_85_type2_selector_query15_20261226T025505.json`，
  SHA-256 `be0f9ebddd6ea45296d7228c8f06b4e9507e937fd5976b4704df4c1496873218`。
  设备仍 `04A9:12FE service`，无 EEPROM 读写或清零。type2 的具体 20B 明文构造仍不对。
- 进一步核对 0x409ba0：缓冲清零后确实由 `0x431fc0`（memcpy）写入 frame、其余保持 0；
  type2 不经过 0x409ed0 改写。send 的 S 逆表 + `out[S[i]]=in[i]^...` 等价于原 R 表
  send 公式，所以零填充 type2 的公式本身无误（先前逆表 out[i] 变体为错误尝试）。
- type3 改用时间播种 MSVC rand 生成动态 envelope 再加密 selector077c+query15，SET 成功
  但 GET 0x86 50 次均为 0；原始 JSON `vendor_85_type3_dynseed_…025842.json`，SHA-256
  `e2f380420218f0f9e28f78e7b18397dd6de76eedbc659c98346351884a90c1fd`。
  设备仍 `04A9:12FE service`；未读 EEPROM、未清零、未执行已知写入。

### 只读 IOCTL 0x16000c 文本读取（03:02:01）

- 发送 `DeviceIoControl(0x16000c)`、无输入缓冲，输出缓冲 1024 字节；P10 返回成功，
  收到 **166 字节 ASCII**。内容与标准 1284 标识相同但没有 `a7a7` 前缀，例如：
  `MFG:Canon;CMD:...;MDL:Device;...;VER:1.050;STA:10;...;PSE:<redacted>;`.
- 这说明 `0x408900` / `0x408ff0` 走的只读文本 Ioctl 路径在 P10 上可用，也给
  `0x408ff0` 的版本字段解析提供了真实输入。原始 JSON（含唯一码 PSE，gitignored）：
  `captures/private/experiments/ioctl_16000c_read_20261226T030201.json`，SHA-256
  `2be26db63bd2ccaaee126428233b94f0dfa255850d72965346883d91f2299c53`。
- 实验后设备仍 `04A9:12FE service`；未发 SET、未读 EEPROM、未写入。

### 补齐真实 v3400 帧：type2 selector0000 + query26（03:04:10）

- 使用 MP280 的 type2 直接 functor2 send（R 表 send）、零填充 app frame：
  selector `00 04 01 10 00 00 + 14×00` → payload `aac4fdcaa5dbe7c4c8a8a5dd8aa6ecaf53c1889b`；
  query `00 02 01 26 + 16×00` → payload `aac4cbcaa5dbe7c4c8a8a5dd8aa6eca953c1889b`。
  这是 v3400 高层实际构造的 selector/query 帧（而不是 G6020 的 0x15）。
- P10 上两个 SET 成功，GET 0x86 轮询 60 次全为 0。原始 JSON
  `vendor_85_type2_query26_20261226T030410.json`，SHA-256
  `bcca9f2fd9e6b85fe377d39c8472e4c1bfb7f974273c656c3313fc758781a68a`。
- 实验后设备仍 `04A9:12FE service`；未读 EEPROM、未清零、未确认写入。

## alpha.7：只读 `vendor-read`（GET 0x8a）发布与自更新验收

- 新增 `vendor-read`：固定只发送 `IOCTL 0x22003c` + 3 字节头 `8a 00 00`，不暴露任意命令参数，
  不含 SET/写路径；在 P10 UNIT-B 上以源码运行实测返回同一 20 字节 payload。
- 本地 Ruff、pytest 48 项全过；`version --json` = `0.1.0-alpha.7`。
- Release 工作流 `51829393272` 成功；`v0.1.0-alpha.7` 资产 zip 大小 9,393,116 字节，
  SHA-256 `eb5be7a06172a7a82753a30a3012cc5b1c36b0a0270b63b204dd70bc20d83a35`。
- 用下载的官方 `alpha.6` exe 执行 `update install --yes`：退出后约 7 秒重新查询已是
  `0.1.0-alpha.7`；新 exe SHA-256 `ab1cf38694fc190f42cd61daa96273b09f78a15f140160bb514365970f2f99db`，
  与官方 alpha.7 zip 内 exe 一致；`.bak` SHA-256
  `48ace9f7578c9b87bf7d3c6bb46c650c689b269ac72b344b742c67437be2f3fd`（原 alpha.6）。
- 辅助日志：`helper started for pid 7588`、`updated to 0.1.0-alpha.7`；二次
  `update check --json` 显示 `has_update=false`。更新后的 exe 在 P10 上执行
  `vendor-read --json` 成功，返回同一 20 字节。

### 发布 / 工作流记录

| Tag | Release workflow | 结果 |
|---|---|---|
| `v0.1.0-alpha.1` | 51816630065 | 成功（发布后下载重试缺失被发现） |
| `v0.1.0-alpha.2` | 51817545577 | 成功（自替换脚本参数缺陷被发现） |
| `v0.1.0-alpha.3` | 51818155365 | 成功（修复辅助脚本，发布 alpha.4 后验收） |
| `v0.1.0-alpha.4` | 51818359190 | 成功（完成 alpha.3 → alpha.4 真机自更新验收） |
| `v0.1.0-alpha.5` | 51820027935 | 成功（新增只读 watch；完成 alpha.4 → alpha.5 自更新验收） |
| `v0.1.0-alpha.6` | 51822136754 | 成功（新增 probe；完成 alpha.5 → alpha.6 自更新与真机维修模式只读验收） |
| `v0.1.0-alpha.7` | 51829393272 | 成功（新增只读 vendor-read；完成 alpha.6 → alpha.7 自更新与真机 GET 0x8a 验收） |

alpha.1 / alpha.2 作为早期预览保留在 Releases 历史中，但请勿用于自更新；
请使用 alpha.3 或更新版本（当前为 alpha.7）。

## 未验证 / 明确不做

- 已让 UNIT-B（P10）进入维修模式并完成标准 IEEE-1284 只读请求；未读取 EEPROM；
  已发送受控 Vendor GET-only 0x8a（另一次 0x86 返回空、0x82/0x8c 返回错误）；未发送
  任何 vendor SET 或写入命令；未执行清零、清洁等会改变状态的操作。
- 未在 Linux 实机上验证 sysfs 枚举（仅有单元测试与 Ubuntu CI 的基础检查）。
- 未实现废墨清零、喷头清洁、EEPROM 备份等后续功能。

## 2026-12-26 — 官方 EEPROM 读取与自研只读协议真机验收（alpha.8）

### 官方工具对照（Windows 主机，Frida 追踪）

- Owner 明确授权后，在主机隔离工作目录 `state/host-capture/` 运行第三方
  Service Tool v3400，并用 Frida 记录 `DeviceIoControl` 以及内部
  `0x409ba0 / 0x409ed0 / 0x40c280 / 0x40bef0` 调用。网络已由静态导入检查确认无
  WinINet/WinHTTP/WS2 导入；所有捕获文件保存在 gitignored 的私有目录。
- 点击 `EEPROM Save`（Operation 组）只读取；`EEPROM` 按钮是打印报告（出现
  Paper Source 后已 Cancel），未执行打印。官方 `EEPROM Information` 窗口显示：
  `MP280 SN=<serial redacted> CHN V1.050 ST=2016/08/26-19:00 LPT=2024/06/19-01:29`，
  `D=020.7`，`DF=00003`，`ER0..ER9`，`PC`，`TPAGE`，`CH_BK=146`，
  `CH_CL=084`，`IL`，`P_ON`，`IF(USB2=1)`，`ASF PAGE`，`EDGE`，`L`，`4x6+KG`，
  `INK_OFF`，`SC`。完整文本/截图/JSONL 在
  `captures/private/experiments/official_eeprom_information_20261226.{txt,png}` 与
  `official_eeprom_trace_with_internal_20261226.jsonl`（SHA-256
  `4c1e4359…5d43`；内部 hook 与明文 envelope 记录）。
- 从原始工具调用证实：`0x82` 响应是每次会话变化的 3 字节（例 `87 9a 2a` →
  seed `0x00d3ca79`；`4b c9 53` → seed `0x00800600`）；`0x409ba0` 的 `a5=3`
  即 Type3；`0x40bef0` 输出与自研 `encrypt3` 逐字节一致。

### 自研只读读取（不经官方工具）

- `python -m pixma_lab eeprom-read --json` 于 04:22 左右在 P10 上返回 `ok=true`、
  `block_count=32`、seed `0x004799f1`；解出与官方窗口一致的完整 EEPROM 文本。
  字段解析：`model=MP280`, `serial=<redacted>`, `region=CHN`, `firmware=1.050`,
  `D_percent=20.7`, `DF=00003`, `CH_BK=146`, `CH_CL=084`, `EDGE=01706`,
  `L=00000`, `4x6+KG=01275`, `PC=M=011 R=007 T=188 D=024 C=145 I=062`,
  `TPAGE=TTL=24687 COPY=03657`, `SC=TTL=04430 PC=01141 COPY=03289`。
  原始 JSON（含真实序列号，gitignored）：`state/product_eeprom_read_20261226.json`，
  SHA-256 `b4650e54…42e0`。
- 已做后的设备状态：`04A9:12FE service`（仅只读请求；未清零、未写 EEPROM）。
- 验证过程还发现并修复了一个产品 bug：首块 6B 头含两个 NUL，终止条件必须从第 2 块
  才检查 NUL；修复后 32 块完整。Ruff 通过、pytest 60 项通过。

### alpha.8 Release 资产与打包 exe 验收

- GitHub Actions `Release v0.1.0-alpha.8` 成功（run `51843053578`，preview，
  `isPrerelease=true`）：<https://github.com/Gongkddz/pixma-lab/releases/tag/v0.1.0-alpha.8>。
- 下载 `pixma-lab-windows-x64.zip` 核对 SHA-256
  `ca1fa829fb60d14c5a052efce8cf2435417d746e4d919fddd645bfdacba3e0d8`，与
  `SHA256SUMS.txt` 和 GitHub asset digest 一致。解包后 exe SHA-256
  `853ea2de…a87a6`；`pixma-lab.exe version --json` 报 `0.1.0-alpha.8`、`frozen=true`。
- **打包后的 alpha.8 exe** 对 P10 运行 `eeprom-read --json` 成功：32 块、
  `D_percent=20.7`、`firmware=1.050`、`ok=true`。`update check --json` 报
  `latest=0.1.0-alpha.8`, `has_update=false`, release URL 指向本仓库。
- 本次未做 alpha.7→alpha.8 的自动替换实测（此前 alpha.6→alpha.7 已验证过自更新路径）；
  当前源码树与 GitHub main 同步。

## 2026-12-26 — Clear Ink Counter Set 受保护 dry-run（未写入）

- 在主机 Service Tool v3400 上加载 `dryrun-hook.js`：Frida 拦截
  `kernel32!DeviceIoControl`；仅放行握手 `81 000003`，以及解密 envelope 后命令为
  selector `0x10` / query `0x15` 的只读 `0x85` 帧；**其它任何 `0x220038` 都被改写成
  无效 IOCTL 且伪造成功返回**，不经过真实打印机驱动。
- 点击主界面 **Clear Ink Counter → Set（automationId 1015）** 后抓到的真实逻辑：
  1. SET `81 000003`（放行）；
  2. SET `85 0000` + Type3(selector `0x10 0000`)（放行，工具收到真实 ack）；
  3. SET `85 0000` + `625de84a737e5b27327a095a35a4f36a7fc58d08` → 解密 envelope
     `0012010d e624ea00000159726d19f0c75bc8b546`，**cmd 0x0D**，被拦截。
  工具随后轮询 GET86（未收到真实写后响应），砖头终止了该进程。
- cmd 0x0D block：indexes `[3,4]`，special offset 5 = `0x01`，还原 payload `0000`。
  用自研 `encrypt3(env, 0xde9324)` 复现同一密文，逐字节相同。
- 之后自研 `pixma-lab eeprom-read --json` 重读 P10：仍 `D_percent=20.7`、
  `DF=00003`、32 块；确认 dry-run 没有改动打印机。dry-run 原始日志（gitignored）：
  `captures/private/experiments/official_clear_counter_dryrun_20261226.jsonl`，
  SHA-256 `57a1aab3…f976a`；重读 JSON `state/after-dryrun-read.json`。
- **尚未执行 Clear 写命令**；这只是候选写帧证据，不是验证成功的写入。

## 2026-12-26 — Clear Ink Counter 真实尝试：error 009，D 未改变

- 写前备份：`state/before-clear-20261226.json`（D=20.7、DF=00003；私有副本
  `captures/private/experiments/before-clear-20261226.json`，SHA-256
  `8064f000…a8d2`）。
- 按主人“P10 是测试机、按钮都可以按”的授权，先由自研脚本发送**一次**官方同款
  `cmd 0x0D payload 0000`（selector 后）：
  - 写帧密文 `6dd8d6fd239851978326c03a5ccf4b84a163e561` 成功发出并收到 20B 响应；
  - 但写后立刻 `eeprom-read`：D 仍 20.7、DF 仍 00003，字段无差异（`state/after-clear-20261226.json`）。
- 随后用**只记录不拦截**的官方 Service Tool v3400 再点：
  1. `Clear Ink Counter → Set (1015)`：官方发送 `0x0D 0000`，随后弹窗
     **`Error! (error code : 009)`**；
  2. 关闭错误后点 `Ink Absorber Counter → Set (1032)`（Counter Value 0）：官方同样发送
     `0x0D 0000`，再次 `Error! (error code : 009)`。
  官网解释 error 009 = 打印机除废墨计数外还有其它故障（如打印头/墨盒）；P10 的
  B200/P10 正符合，因此工具不能执行复位。
- 最终 `after-official-clear` 只读：D 仍 20.7、DF 仍 00003；三次写尝试都未生效。
  官方日志（gitignored）`captures/private/experiments/official_clear_attempt_log_20261226.jsonl`，
  SHA-256 `7bb18ce8…145d7`。日志还显示第二次 Set 使用新会话 seed `0xde8424`，同样发出
  `0x0D 0000`。**未在正常机/健康机上验证清零成功；不将本功能加入可发布版本。**

## 2026-12-26 — 健康正常机：首次受控清零成功并重启读回

- 主人接入其正常使用的 MP280（后文称 UNIT-A；为避免不必要标识，序列号只见于私有
  gitignored JSON），并进入维修模式。写前只读基线（私有副本
  `captures/private/experiments/normal-before-clear-20261226.json`，SHA-256
  `896cf767…26d9`）：`D=53.1`、`DF=00000`，完整 32 块 EEPROM 备份已保存。
- 自研单次写入 Clear Ink Counter Main（`cmd 0x0D payload 0000`，profile 生成自官方
  捕获；无重试），解密响应状态字节 `00`（P10 故障机同命令为 `01`）。
  原始 JSON `state/clear_write_20261226T044524.json`，SHA-256 `e257df2d…1f7d`。
- 写后立即自研只读：**D `53.1` → `0.0`，DF `00000` → `01000`**；全文本 diff 只有
  这两行变化（`state/normal-after-clear-20261226.json`，SHA-256 `9b40707a…c034`）。
- 主人**断电重启**后用复印功能实际复印一页，打印机正常；USB 从维修模式 `04A9:12FE`
  回到普通模式 `04A9:1746`（`state/normal-after-powercycle.json`，SHA-256
  `5d045518…43e3`）。主人再次进入维修模式，自研只读确认持久化：`D=000.2`，
  `DF=00499`，`LPT=2026/12/26-04:46`，`TPAGE`/`SC`/`PC` 随这次复印正常递增；
  序列号/型号/固件/静态信息未变（`state/normal-after-reboot-read-20261226.json`，
  SHA-256 `1ff3ab34…e695`）。**D 从 0.2 重新累积是实际使用耗墨，复位未反弹。**
- 该轮读回还暴露并修复产品问题：清零后 EEPROM 尾部不再 NUL 填充，`eeprom-read`
  改为接受 `\n\r\n\r\n\r` 文本结束标记；修复后读过并解析 D=0.2（本次 62 tests 通过）。
- **结论：一次可读回的成功写入已证实；仅复位软件计数，不代替物理废墨垫维护。
  当前写后重启读回证据来自主人正常机，P10 因 B200/error 009 仍未验证成功写入。**

### alpha.9 Release 资产与打包 exe 验收

- GitHub Actions `Release v0.1.0-alpha.9` 成功（run `51846745142`，preview，
  `isPrerelease=true`）：<https://github.com/Gongkddz/pixma-lab/releases/tag/v0.1.0-alpha.9>。
- `pixma-lab-windows-x64.zip` SHA-256
  `dbf043cb425088ad5ea5e869748180c271475c4d91b54d8854844614b6fb9154`，
  与 `SHA256SUMS.txt`/asset digest 一致；解包 exe SHA-256
  `c36c9ad645b65ce12a1f95d2dd30679c336ea3757696b75b6471fe6561ed2433`。
- 打包 exe `version --json` = `0.1.0-alpha.9`；在正常机上以**默认干跑**运行
  `clear-counter --json` 成功：`dry_run=true`、`written=false`、`D_percent_before=0.2`；
  `update check --json` 报 `latest=0.1.0-alpha.9`、`has_update=false`。未对正常机再次写入。

## 2026-12-26 — Ink Absorber Counter 50% dry-run（零写入）：payload 发现

- 健康正常机写前只读基线已另存 `captures/private/experiments/healthy-baseline-before-deep-tests-20261226.json`
  （SHA-256 `f571e22e…5594`）：D=0.2、DF=00499。
- 官方 Service Tool v3400 在受保护过滤 dry-run hook 下运行（只放行握手与解密后
  cmd=0x10/0x15；其余 SET 改无效 ioctl）。在 Main 的 `Ink Absorber Counter` 组将
  `Counter Value(%)` 选为 `50` 并点 Set（automationId 1032）：
  - 工具发送握手 `81 000003` + selector `0x10` 读帧（均放行，收到真实 ack）；
  - 尝试发出被拦截的 `SET 85 0000 + ct`：解密 envelope
    `0012010d07ae9600050196d684608a802ea04afb`，**cmd `0x0D`，payload `00 05`**
    （对比 Clear Main 的 payload `00 00`）；seed=`0xa81c91`，日志原始文件
    `captures/private/experiments/official_ink_absorber_value50_dryrun_20261226.jsonl`，
    SHA-256 `db9faa53…fc8d`。
  - 写帧被拦截，工具后续空轮询；结束后自研只读确认 **D 仍 0.2、DF 仍 00499**，
    `state/after-inkval-dryrun.json`。**未真实写入。**
- 结论：官方第二个 Set 组使用同一 cmd `0x0D`，通过 payload 字节改变目标值；
  `50 → 00 05` 的换算/是否支持小数目标值/其它副作用尚未验证，不能把当前备份当作
  任意寄存器的可恢复备份。恢复范围与安全规则已写入 HANDBOOK §7.4。

## 2026-12-26 — Ink Absorber Counter 档位真实写入验证与归零

- 健康机当前基线：D=0.2、DF=00499（`state/before-set50-r40.json`）。
- 自研单次写入 `cmd 0x0D payload 00 05`（等价官方 Counter Value=50）：
  响应解密 `0012010d0000…` status=00；立即只读 **D=50.0、DF=00001**，完整文本 diff
  仅 D/DF 两行（`state/after-set50-r40.json`，SHA-256 `b0fb1386…75c6`）。
- 随后 `clear-counter --apply --yes` 发送 Clear Main，D 50.0→0.0、DF 00001→01000，
  status=00，`state/after-set50-clear-read.json`（SHA-256 `9db3c540…e619`）。
- 再测 `cmd 0x0D payload 00 01`（Counter Value=10）：响应 status=00；立即只读
  **D=10.0、DF=00009**，完整文本 diff 仅 D/DF 两行（`state/after-set10.json`，
  SHA-256 `76d96c98…5df3`）。再次 Clear 后 **D=0.0、DF=01000**，
  `state/after-set10-clear.json`（SHA-256 `1409e4a5…f006`）。
- 结论：payload 第二字节 `B=0..9` 对应 10 个百分点档位（`D=10×B%`）；原来 0.2% 的
  小数精度无法用该入口/官方 UI 写回。已按主人同意将 D 恢复为 0.0、DF=01000 并记录。
  这是 D/DF 字段的已验证实验，不是全量寄存器恢复；其它字段仍未写。

### D=20% 追加验证与 DF 关系（2026-12-26）

- 发送 `cmd 0x0D payload 00 02`（Counter Value 20）→ status=00；立即只读：
  **D=20.0%、DF=00004**；随后 Clear Main 恢复 **D=0.0%、DF=01000**
  （`state/after-set20.json` / `state/after-set20-clear.json`）。
- 现五个样本：D0.0→DF01000；0.2→00499；10.0→00009；20.0→00004；50.0→00001。
  对 D>0 全部满足 `DF = floor(1000 / raw_tenths) - 1 = floor(100 / D%) - 1`。
  DF 很可能是随 D 反比变化的量/由 D 派生，而非独立位域；物理含义和是否参与门限待证。
  总览见 HANDBOOK §7.4/§8。

## 2026-12-26 — 一次复印的 EEPROM 字段指纹（离线 diff）

对照 `normal-before-clear-20261226.json`（清零前）与 `normal-after-reboot-read-20261226.json`
（清零+断电重启+实际复印一页后），全文本 diff（除 D/DF 外）确认：
- `LPT` 更新为 `2026/12/26-04:46`（最后一页时间候选）；
- `PC.C` 050→051（同 PC 其它分量不变）；
- `TPAGE.TTL/COPY` 06276/00265→06277/00266；
- `P_ON.S` 00449→00450；
- `ASF PAGE.All/PP` 06276/04280→06277/04281（Photo/Matte/PC/EV 不变）；
- `SC.TTL/COPY` 00339/00276→00340/00277（SC.PC 不变）；
- ER/CH_*/IL/EDGE/L/4x6+KG/INK_OFF 等未变。
这为这些字段的含义提供了对照方向；精确单位（是否每张+1、是否含双面等）尚未全部证明。
已更新 HANDBOOK §8 字段词典。

## 2026-12-26 — Clear Ink Counter Absorber=Platen dry-run：官方本地 Error 002

- 健康机 D=0.0、DF=01000；官方 Service Tool v3400 在过滤 dry-run hook 下运行
  （放行握手/只读，所有非读 SET 拦截）。选择 Main 的 `Clear Ink Counter →
  Absorber = Platen` 后点击 Set（automationId 1015）：工具直接弹
  `Error! (error code : 002)`；Frida 日志只有 192 行 HOOK_READY，**零个 vendor
  SET/GET 帧**，说明是本地机型能力表拒绝（不是写被拦截）。
- 关闭后自研只读确认 D 仍 0.0、DF 仍 01000
  （`state/after-platen-error002.json`）；日志（gitignored）
  `captures/private/experiments/official_platen_clear_error002_20261226.jsonl`。
- 结论：MP280/v3400 的 Clear Ink Counter 只确认支持 Absorber=Main；Platen 在本地被
  拒绝。其它 Absorber 选项未逐个点击，不能声称全部逐一验证。

## 2026-12-26 — Wetting Liquid Counter dry-run：官方本地 Error 002

- 健康机基线 D=0.0、DF=01000。过滤 dry-run 官方工具在 Other 页
  `Wetting Liquid Counter → Set（Counter Value 0，automationId 1035）` → 弹
  `Error! (error code : 002)`；Frida 日志仍只有 HOOK_READY（192 行），零个 vendor
  SET/GET 帧（本地能力表拒绝）。
- 关闭工具后自研只读：D=0.0、DF=01000 未变（`state/after-wetting-error002.json`）；
  gitignored 日志 `captures/private/experiments/official_wetting_liquid_error002_20261226.jsonl`。
- 结论：Wetting Liquid Counter 对 MP280/v3400 不支持；无需/不应尝试写入。

## 2026-12-26 — alpha.10 扩展 EEPROM 字段发布验收

- GitHub Actions `Release v0.1.0-alpha.10` 成功（run `51853689593`，preview）：
  <https://github.com/Gongkddz/pixma-lab/releases/tag/v0.1.0-alpha.10>。
- 资产 `pixma-lab-windows-x64.zip` SHA-256
  `da20cc7cf3f947e7c7e9c162e26d32a72e0ff2116af2f1d1a72ec02f38564463`
  与 `SHA256SUMS.txt`/asset digest 一致；包内 exe SHA-256
  `aee3638a09ec22f9f16775dd42d30ac8b5b56eea05d3eb006a56260f8450cd99`。
- 打包 exe `version --json` = `0.1.0-alpha.10`；健康机维修模式只读运行
  `eeprom-read --json` 成功，解析 **48 个字段**（ER0..9、CH_NEW_*、IL_*、P_ON、ASF_*、
  INK_OFF_* 等），D=0.0、DF=01000。本轮没有新的写入（仅只读验证）。
