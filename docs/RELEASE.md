# Release & update runbook

> 目标：每次预览发布都从已推送的提交构建、校验、发布，并让旧预览版能通过程序内
> 更新渠道拿到新版本。最后更新：2026-12-26

## 版本号与位置

预览版示例：`0.1.0-alpha.2`，tag `v0.1.0-alpha.2`。

1. `src/pixma_lab/_version.py` → `__version__ = "0.1.0-alpha.2"`（展示形式）。
2. `pyproject.toml` → `version = "0.1.0a2"`（PEP 440 规范形式；测试校验两者等价）。
3. `CHANGELOG.md` → 新版本小节。
4. `docs/releases/v0.1.0-alpha.2.md` → Release Notes（工作流存在该文件时直接用作说明）。
5. README 状态与功能列表如实更新。

## 本地验证

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest
uv run python scripts/build_release.py
Get-FileHash .\release\pixma-lab-windows-x64.zip -Algorithm SHA256
Get-Content .\release\SHA256SUMS.txt
```

产物在 `release/`，被 git 忽略，只上传到 GitHub Releases。

## 发布（自动化）

将代码提交并推送到 `main`，然后在**该提交**上打 tag 并推送：

```powershell
git tag -a v0.1.0-alpha.2 -m "Pixma Lab v0.1.0-alpha.2 preview"
git push origin main
git push origin v0.1.0-alpha.2
```

`.github/workflows/release.yml` 会：

1. 在 Windows runner 安装依赖并运行 lint/test。
2. 运行 `scripts/build_release.py` 生成便携 zip 与 `SHA256SUMS.txt`。
3. 用 `gh release create` 创建 tag 对应 Release；含 `-alpha`/`-beta`/`-rc` 的 tag 标为 prerelease。

发布后核对：

```powershell
gh run list --workflow release.yml --limit 5
gh release view v0.1.0-alpha.2 --json tagName,isDraft,isPrerelease,assets,url
```

## 端到端自更新验收

1. 从上一预览版 Release 下载 `pixma-lab-windows-x64.zip`，解压到独立、可写的测试目录。
2. 运行 `.\pixma-lab.exe update check`，应显示新版本可用。
3. 运行 `.\pixma-lab.exe update install --yes`；等待辅助进程完成（程序会退出）。
4. 重新运行 `.\pixma-lab.exe version`，应显示新版本；同目录存在 `pixma-lab.exe.bak`。
5. 再次 `update check` 应为已是最新。记录实际输出和 SHA-256。

测试自替换时**只操作下载的 exe 副本**，不要覆盖仓库源码或 `.venv` 里的入口。

## 资产与安全约束

- 资产固定名：`pixma-lab-windows-x64.zip`、`SHA256SUMS.txt`。
- 校验文件覆盖 zip，不含自身；更新器强制校验，缺校验或失败均拒绝安装。
- 不在源码树提交 exe/zip；不使用 PAT；工作流使用自动 `GITHUB_TOKEN`（`contents: write`）。
- 发布 tag 必须指向 `main` 上已推送且通过 CI 的提交，不覆盖旧 tag/Release。
- 自更新只支持冻结 exe 位于用户可写目录；源码运行请 `git pull`。
