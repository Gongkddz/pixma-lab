"""GitHub Releases update checker, verified downloader and delayed Windows self-replacer."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from functools import total_ordering
from pathlib import Path
from typing import Any

from ._version import __version__
from .paths import app_data_dir, is_frozen

DEFAULT_REPO = "Gongkddz/pixma-lab"
WINDOWS_ASSET = "pixma-lab-windows-x64.zip"
CHECKSUM_ASSET = "SHA256SUMS.txt"
_CHECKSUM_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class UpdateError(RuntimeError):
    """A user-facing update failure."""


@total_ordering
@dataclass(frozen=True, eq=False)
class SemVer:
    """Semantic-version precedence, including prerelease identifiers."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...] = ()
    build: str | None = None

    @classmethod
    def parse(cls, text: str) -> SemVer:
        raw = str(text).strip().lstrip("vV")
        if not raw:
            raise ValueError("empty version")
        plus = raw.find("+")
        build: str | None = None
        if plus >= 0:
            build = raw[plus + 1 :]
            raw = raw[:plus]
        core, sep, pre = raw.partition("-")
        parts = core.split(".")
        if len(parts) not in (2, 3) or any(not p.isdigit() for p in parts):
            raise ValueError(f"invalid semantic version: {text!r}")
        numbers = [int(p) for p in parts]
        if len(numbers) == 2:
            numbers.append(0)
        identifiers: list[int | str] = []
        if sep:
            if not pre:
                raise ValueError(f"empty prerelease: {text!r}")
            for token in pre.split("."):
                if not token or not re.fullmatch(r"[0-9A-Za-z-]+", token):
                    raise ValueError(f"invalid prerelease: {text!r}")
                if token.isdigit():
                    if len(token) > 1 and token.startswith("0"):
                        raise ValueError(f"leading zero in prerelease: {text!r}")
                    identifiers.append(int(token))
                else:
                    identifiers.append(token)
        return cls(numbers[0], numbers[1], numbers[2], tuple(identifiers), build)

    @property
    def is_prerelease(self) -> bool:
        return bool(self.prerelease)

    def _compare(self, other: SemVer) -> int:
        core_self = (self.major, self.minor, self.patch)
        core_other = (other.major, other.minor, other.patch)
        if core_self != core_other:
            return -1 if core_self < core_other else 1
        if not self.prerelease and not other.prerelease:
            return 0
        if not self.prerelease:
            return 1
        if not other.prerelease:
            return -1
        for left, right in zip(self.prerelease, other.prerelease, strict=False):
            if left == right:
                continue
            if isinstance(left, int) and isinstance(right, int):
                return -1 if left < right else 1
            if isinstance(left, int):
                return -1
            if isinstance(right, int):
                return 1
            return -1 if left < right else 1
        if len(self.prerelease) == len(other.prerelease):
            return 0
        return -1 if len(self.prerelease) < len(other.prerelease) else 1

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) == 0

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare(other) < 0

    def __hash__(self) -> int:
        return hash((self.major, self.minor, self.patch, self.prerelease))

    def __str__(self) -> str:
        text = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            text += "-" + ".".join(str(item) for item in self.prerelease)
        if self.build:
            text += "+" + self.build
        return text


@dataclass(frozen=True)
class Asset:
    name: str
    size: int
    download_url: str


@dataclass(frozen=True)
class Release:
    tag: str
    version: SemVer
    name: str
    html_url: str
    published_at: str
    prerelease: bool
    draft: bool
    body: str
    assets: tuple[Asset, ...]

    def asset(self, name: str) -> Asset | None:
        return next((asset for asset in self.assets if asset.name == name), None)


@dataclass(frozen=True)
class UpdateInfo:
    current: str
    latest: str | None
    has_update: bool
    channel: str
    repo: str
    tag: str | None = None
    release_name: str | None = None
    release_url: str | None = None
    published_at: str | None = None
    notes: str = ""
    assets: tuple[Asset, ...] = ()
    checked_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "current": self.current,
            "latest": self.latest,
            "has_update": self.has_update,
            "channel": self.channel,
            "repo": self.repo,
            "tag": self.tag,
            "release_name": self.release_name,
            "release_url": self.release_url,
            "published_at": self.published_at,
            "checked_at": self.checked_at,
            "notes": self.notes,
            "assets": [
                {"name": a.name, "size": a.size, "download_url": a.download_url} for a in self.assets
            ],
        }


@dataclass(frozen=True)
class DownloadResult:
    version: str
    tag: str
    asset_name: str
    path: Path
    sha256: str
    size: int
    release_url: str
    checksum_asset: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "tag": self.tag,
            "asset_name": self.asset_name,
            "path": str(self.path),
            "sha256": self.sha256,
            "size": self.size,
            "release_url": self.release_url,
            "checksum_verified": True,
            "checksum_asset": self.checksum_asset,
        }


@dataclass(frozen=True)
class InstallPlan:
    version: str
    target: Path
    backup: Path
    staged_new: Path
    helper_script: Path
    log_file: Path
    helper_pid: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "target": str(self.target),
            "backup": str(self.backup),
            "staged_new": str(self.staged_new),
            "helper_script": str(self.helper_script),
            "log_file": str(self.log_file),
            "helper_pid": self.helper_pid,
            "note": "helper waits for this process to exit, then swaps the executable",
        }


def parse_release(payload: dict[str, Any]) -> Release:
    tag = str(payload.get("tag_name") or "").strip()
    version = SemVer.parse(tag)
    assets: list[Asset] = []
    for raw in payload.get("assets") or []:
        name = str(raw.get("name") or "")
        url = str(raw.get("browser_download_url") or "")
        if not name or not url:
            continue
        assets.append(Asset(name=name, size=int(raw.get("size") or 0), download_url=url))
    return Release(
        tag=tag,
        version=version,
        name=str(payload.get("name") or tag),
        html_url=str(payload.get("html_url") or ""),
        published_at=str(payload.get("published_at") or payload.get("created_at") or ""),
        prerelease=bool(payload.get("prerelease")),
        draft=bool(payload.get("draft")),
        body=str(payload.get("body") or ""),
        assets=tuple(assets),
    )


def select_release(
    releases: list[Release], current: str, allow_prerelease: bool | None = None
) -> Release | None:
    current_semver = SemVer.parse(current)
    accept_prerelease = current_semver.is_prerelease if allow_prerelease is None else allow_prerelease
    eligible = [
        release
        for release in releases
        if not release.draft and (accept_prerelease or not release.prerelease)
    ]
    return max(eligible, key=lambda release: release.version) if eligible else None


def _request_json(url: str, timeout: int = 20) -> Any:
    attempts = 4
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"PixmaLab-Updater/{__version__}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise UpdateError("GitHub 仓库或 Release 不存在（404）。") from exc
            if exc.code in (403, 429):
                raise UpdateError(
                    "GitHub API 限流或拒绝访问。请稍后再试，或前往 Releases 页面手动下载。"
                ) from exc
            if not 500 <= exc.code < 600:
                raise UpdateError(f"GitHub API 请求失败（HTTP {exc.code}）。") from exc
            last_error = exc
        except Exception as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(min(2**attempt, 8))
    raise UpdateError(f"无法连接 GitHub（已重试 {attempts} 次）：{last_error}") from last_error


def fetch_releases(repo: str = DEFAULT_REPO, timeout: int = 20) -> list[Release]:
    url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
    payload = _request_json(url, timeout=timeout)
    if not isinstance(payload, list):
        raise UpdateError("GitHub API 返回了意外的 Release 数据。")
    releases: list[Release] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            releases.append(parse_release(item))
        except ValueError:
            continue
    return releases


def check_for_update(
    current: str = __version__,
    repo: str = DEFAULT_REPO,
    allow_prerelease: bool | None = None,
    timeout: int = 20,
) -> UpdateInfo:
    current_semver = SemVer.parse(current)
    accept_prerelease = current_semver.is_prerelease if allow_prerelease is None else allow_prerelease
    channel = "preview" if accept_prerelease else "stable"
    releases = fetch_releases(repo=repo, timeout=timeout)
    latest = select_release(releases, current=current, allow_prerelease=allow_prerelease)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    if latest is None:
        return UpdateInfo(
            current=current,
            latest=None,
            has_update=False,
            channel=channel,
            repo=repo,
            checked_at=now,
        )
    return UpdateInfo(
        current=current,
        latest=str(latest.version),
        has_update=latest.version > current_semver,
        channel=channel,
        repo=repo,
        tag=latest.tag,
        release_name=latest.name,
        release_url=latest.html_url,
        published_at=latest.published_at,
        notes=latest.body,
        assets=latest.assets,
        checked_at=now,
    )


def _download_file(
    url: str,
    target: Path,
    *,
    timeout: int = 60,
    progress: Callable[[int, int], None] | None = None,
    headers: dict[str, str] | None = None,
) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    attempts = 5
    last_error: Exception | None = None
    for attempt in range(attempts):
        request_headers = {
            "User-Agent": f"PixmaLab-Updater/{__version__}",
            "Accept": "application/octet-stream",
        }
        if headers:
            request_headers.update(headers)
        digest = hashlib.sha256()
        received = 0
        try:
            request = urllib.request.Request(url, headers=request_headers)
            with urllib.request.urlopen(request, timeout=timeout) as response, partial.open("wb") as handle:
                total = int(response.headers.get("Content-Length") or 0)
                while True:
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    if progress:
                        progress(received, total)
                if total and received != total:
                    raise OSError(f"下载不完整：收到 {received} 字节，预期 {total} 字节")
            partial.replace(target)
            return digest.hexdigest()
        except Exception as exc:
            partial.unlink(missing_ok=True)
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(min(2**attempt, 8))
    raise UpdateError(f"下载失败（已重试 {attempts} 次）：{last_error}") from last_error


def _download_text(url: str, timeout: int = 20, max_bytes: int = 128 * 1024) -> str:
    attempts = 4
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"PixmaLab-Updater/{__version__}",
                "Accept": "application/octet-stream",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise UpdateError("校验文件异常地大，已拒绝。")
            return raw.decode("utf-8-sig", errors="replace")
        except urllib.error.HTTPError as exc:
            if not 500 <= exc.code < 600:
                raise UpdateError(f"下载校验文件失败（HTTP {exc.code}）。") from exc
            last_error = exc
        except UpdateError:
            raise
        except Exception as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(min(2**attempt, 8))
    raise UpdateError(f"下载校验文件失败（已重试 {attempts} 次）：{last_error}") from last_error


def parse_checksums(text: str, filename: str) -> str | None:
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts
        name = name.strip().lstrip("*")
        if name == filename and _CHECKSUM_RE.fullmatch(digest):
            return digest.lower()
    return None


def get_checksum(release: Release, filename: str) -> str:
    sums_asset = release.asset(CHECKSUM_ASSET)
    if sums_asset is None:
        raise UpdateError("Release 缺少 SHA256SUMS.txt，已拒绝更新。")
    text = _download_text(sums_asset.download_url)
    digest = parse_checksums(text, filename)
    if digest is None:
        raise UpdateError(f"SHA256SUMS.txt 中找不到 {filename} 的有效哈希，已拒绝更新。")
    return digest


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(256 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_release_archive(path: Path, filename: str) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile as exc:
        raise UpdateError("下载的更新包不是有效 zip，已拒绝安装。") from exc
    if filename not in names:
        raise UpdateError(f"更新包中缺少 {filename}，已拒绝安装。")
    for info in names:
        candidate = Path(info)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise UpdateError("更新包包含可疑路径，已拒绝安装。")


def download_update(
    info: UpdateInfo,
    *,
    progress: Callable[[int, int], None] | None = None,
    timeout: int = 60,
) -> DownloadResult:
    if not info.release_url or not info.tag or info.latest is None:
        raise UpdateError("还没有可下载的 Release。")
    releases = fetch_releases(repo=info.repo)
    release = next((item for item in releases if item.tag == info.tag), None)
    if release is None:
        raise UpdateError("Release 已发生变化，请重新检查更新。")
    package = release.asset(WINDOWS_ASSET)
    if package is None:
        raise UpdateError(f"Release 中没有 {WINDOWS_ASSET}。")
    expected = get_checksum(release, package.name)
    target = app_data_dir() / "updates" / info.latest / "downloads" / WINDOWS_ASSET
    actual = _download_file(package.download_url, target, timeout=timeout, progress=progress)
    if actual.lower() != expected:
        target.unlink(missing_ok=True)
        raise UpdateError("下载文件的 SHA-256 与 SHA256SUMS.txt 不一致，已删除且拒绝安装。")
    verify_release_archive(target, "pixma-lab.exe")
    return DownloadResult(
        version=info.latest,
        tag=info.tag,
        asset_name=package.name,
        path=target,
        sha256=actual,
        size=target.stat().st_size,
        release_url=info.release_url,
        checksum_asset=CHECKSUM_ASSET,
    )


def _ps_quote(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _write_update_helper(
    helper_path: Path,
    log_path: Path,
    target: Path,
    backup: Path,
    staged_new: Path,
    version: str,
) -> None:
    lines = [
        "param([int]$OldPid)",
        "$ErrorActionPreference = 'Stop'",
        f"$log = {_ps_quote(log_path)}",
        "function Write-Log([string]$m) {",
        "  try { Add-Content -LiteralPath $log -Value ((Get-Date).ToString('o') + ' ' + $m) -Encoding UTF8 } catch {}",
        "}",
        "try {",
        "  Write-Log ('helper started for pid ' + $OldPid)",
        "  for ($i = 0; $i -lt 240; $i++) {",
        "    if (-not (Get-Process -Id $OldPid -ErrorAction SilentlyContinue)) { break }",
        "    Start-Sleep -Milliseconds 250",
        "  }",
        "  if (Get-Process -Id $OldPid -ErrorAction SilentlyContinue) { throw 'old process did not exit' }",
        "  $ok = $false",
        "  for ($i = 0; $i -lt 60; $i++) {",
        "    try {",
        f"      if (Test-Path -LiteralPath {_ps_quote(target)}) {{ Move-Item -LiteralPath {_ps_quote(target)} -Destination {_ps_quote(backup)} -Force }}",
        f"      Move-Item -LiteralPath {_ps_quote(staged_new)} -Destination {_ps_quote(target)} -Force",
        "      $ok = $true; break",
        "    } catch {",
        "      Write-Log ('replace attempt failed: ' + $_.Exception.Message)",
        f"      if (-not (Test-Path -LiteralPath {_ps_quote(target)}) -and (Test-Path -LiteralPath {_ps_quote(backup)})) {{",
        f"        try {{ Move-Item -LiteralPath {_ps_quote(backup)} -Destination {_ps_quote(target)} -Force }} catch {{ Write-Log ('rollback failed: ' + $_.Exception.Message) }}",
        "      }",
        "      Start-Sleep -Milliseconds 500",
        "    }",
        "  }",
        "  if (-not $ok) { throw 'could not replace executable' }",
        f"  Write-Log ('updated to {version}')",
        f"  Remove-Item -LiteralPath {_ps_quote(staged_new)} -Force -ErrorAction SilentlyContinue",
        "  exit 0",
        "} catch {",
        "  Write-Log ('ERROR: ' + $_.Exception.Message)",
        "  exit 1",
        "}",
    ]
    helper_path.parent.mkdir(parents=True, exist_ok=True)
    helper_path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8-sig")


def install_update(
    info: UpdateInfo,
    *,
    progress: Callable[[int, int], None] | None = None,
    target_executable: Path | None = None,
) -> InstallPlan:
    if not is_frozen():
        raise UpdateError("当前是源码运行，不能用 update install 自替换；请使用 git pull 和 uv sync。")
    if sys.platform != "win32":
        raise UpdateError("自动替换目前只支持 Windows 便携 exe；其他系统请用 update download。")
    target = (target_executable or Path(sys.executable)).resolve()
    if not target.is_file():
        raise UpdateError("找不到当前可执行文件。")
    result = download_update(info, progress=progress)
    release_dir = app_data_dir() / "updates" / info.latest
    staging = release_dir / "staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(result.path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            destination = (staging / member.filename).resolve()
            if not destination.is_relative_to(staging.resolve()):
                raise UpdateError("更新包包含越界路径，已拒绝安装。")
            archive.extract(member, staging)
    new_exe = staging / "pixma-lab.exe"
    if not new_exe.is_file():
        raise UpdateError("更新包解压后没有 pixma-lab.exe。")

    staged_new = target.with_name(target.name + ".new")
    backup = target.with_name(target.name + ".bak")
    try:
        shutil.copy2(new_exe, staged_new)
        probe = target.with_name(target.name + ".write-probe")
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as exc:
        staged_new.unlink(missing_ok=True)
        raise UpdateError(f"无法写入程序目录，请把便携包放在用户可写目录：{exc}") from exc

    helper = release_dir / "apply_update.ps1"
    log_file = release_dir / "install.log"
    _write_update_helper(helper, log_file, target, backup, staged_new, info.latest)
    shell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not shell:
        staged_new.unlink(missing_ok=True)
        raise UpdateError("找不到 PowerShell，无法启动更新辅助进程。")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        process = subprocess.Popen(
            [
                shell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-File",
                str(helper),
                "-OldPid",
                str(os.getpid()),
            ],
            creationflags=flags,
            close_fds=True,
        )
    except OSError as exc:
        staged_new.unlink(missing_ok=True)
        raise UpdateError(f"无法启动更新辅助进程：{exc}") from exc
    return InstallPlan(
        version=info.latest,
        target=target,
        backup=backup,
        staged_new=staged_new,
        helper_script=helper,
        log_file=log_file,
        helper_pid=process.pid,
    )
