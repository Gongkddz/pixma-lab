# Prior art and sources

> 调研日期：2026-12-26。以下为公开资料摘要，不替代真机证据。

## 官方维修资料

- **MP280/MP287/MP288、MP495/MP497/MP498 Service Reference Manual**（公开镜像）：
  - `E08` + `1700/1701`：ink absorber almost full 预警；按 Stop/Reset 可退出并继续。
  - `P07` + `5B00/5B01`：ink absorber full；更换吸收垫并复位计数器。
  - `P10` + `B200`：VH monitor error / print head voltage abnormal；不是废墨满。
  - `P09`：EEPROM error。
  - Service Tool 有 **Ink Absorber Counter** 区，可选 Main 与百分比值（10% 档）。
  - 镜像：<https://manuals.plus/m/8b5d32d8278237abd7d95e8caf6fd8b3e7aaa66dd9bf97d9afc54081fae675c0>
- Canon Service Tool / Adjustment Program 是授权维修体系软件，不面向消费者公开发布，
  闭源；公开下载站多为泄露/重打包或第三方工具。
- Canon 社区关于 5B00 的说明：吸收垫满需维修处理，清零不等于物理清理。
  <https://community.usa.canon.com/t5/Desktop-Inkjet-Printers/CANON-P200-PIXMA-ERROR-5B00-AND-INK-ABSORBER-PROBLEM-HOW-TO-FIX/td-p/143419>

## 开源实现

### Jesssullivan/canon-megatank-reset

- <https://github.com/Jesssullivan/canon-megatank-reset>
- 代码 zlib；文档/论文 CC-BY-4.0。硬件验证 **G6020**，不是 MP288。
- 内容：Linux + pyusb，USB `usbprint` vendor control 传输、会话握手、写入加密、
  抓包/reverse engineering 指南、dry-run、EEPROM dump、写入预算、锁文件。
- 关键结论（仅对 G6020）：普通模式 `04A9:1865`，维修模式 `04A9:12fe`；
  传输为 `0x41/0xC1` vendor control；G 系列写入需要按会话 keyword 的加密。
- 对本项目的价值：方法论、安全模型、工程结构。**不得假设 MP288 的 PID、命令、
  寄存器或加密与之相同。**

### Frelsi778877/canon-g6000-win

- <https://github.com/Frelsi778877/canon-g6000-win>
- C# / Windows 移植；目标 G6000 系列（G6020/G6040/G6050）；README 标 zlib。
- G6040 读取已验证；写入在其 README 中仍是实验性。进一步验证了“直接调用 usbprint
  vendor IOCTL”的 Windows 实现路径可行，但仅限 G 系列。

### 相邻项目（不是同一个功能）

- `ngxson/canon-mg2550s-eeprom`：拆机用 ESP32 直接读写 I2C EEPROM（24C08），
  是硬件路线，不是服务模式 USB 工具；仓库无明确许可证，仅作研究参考。
- `wangyu-/canon_mc-g02_resetter`：Arduino 复位维护墨仓芯片，MIT；与 MP288
  主板的废墨计数器不是同一目标。

## 其他资料

- 旧款 Pixma 纯按键清零清单：easyFIXS 根据服务手册整理的机型列表（MP140…MP970 等），
  不含 MP280/MP287/MP288；不要套用。
  <https://easyfixs.blogspot.com/2020/06/reset-canon-printers-manually.html>
- WICReset：第三方商业复位工具，按打印机/密钥收费；不是 Canon 官方也不是开源。

## 结论

截至调研时未发现公开、源码可用、已验证 MP288 的开源实现。可行的路线是从
MP288 真机只读证据开始，借鉴 G 系列的方法而不照搬其协议；以独立实现发布，
保留所有上游署名与许可证。
