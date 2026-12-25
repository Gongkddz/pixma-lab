# Contributing to Pixma Lab

感谢你愿意一起把打印机的维修权拿回自己手里。这个项目欢迎硬件实测、协议分析、
安全审查、文档与界面改进，但**不接受未经证据支撑的写入命令**。

## 开发环境

需要 Python 3.11+ 与 [uv](https://docs.astral.sh/uv/)。本项目运行时不依赖第三方包。

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest
uv run pixma-lab doctor
```

## 提交前自检

- 新行为有测试；不依赖真实打印机或 GitHub 网络的单元测试必须默认可跑。
- 涉及写操作的 PR 必须附：机型/固件、进入维修模式方法、抓包或寄存器对照证据、
  EEPROM 备份方法、写后读回结果、失败回滚策略。
- 不提交原始 Canon 二进制、泄露的 Service Tool、破解程序、未脱敏日志或密钥。
- 提交信息建议使用 Conventional Commits 语义；一次提交只做一件事。

## 硬件测试伦理

只操作你拥有或获授权维修的设备；先处理物理废墨，再谈软件复位。报告测试结果时请
去掉序列号等隐私信息。感谢每一个真机数据点！
