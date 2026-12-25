from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path

import pytest

from pixma_lab import updater
from pixma_lab.updater import (
    Asset,
    DownloadResult,
    UpdateError,
    UpdateInfo,
    check_for_update,
    download_update,
    install_update,
    parse_checksums,
    parse_release,
    select_release,
)


def _payload(
    tag: str,
    *,
    prerelease: bool = False,
    draft: bool = False,
    assets: list[dict] | None = None,
) -> dict:
    return {
        "tag_name": tag,
        "name": f"Pixma Lab {tag}",
        "html_url": f"https://github.com/Gongkddz/pixma-lab/releases/tag/{tag}",
        "published_at": "2026-12-26T00:00:00Z",
        "prerelease": prerelease,
        "draft": draft,
        "body": "notes",
        "assets": assets or [],
    }


def _release(tag: str, **kwargs):
    return parse_release(_payload(tag, **kwargs))


def test_select_release_uses_semver_not_api_order() -> None:
    releases = [
        _release("v0.1.0-alpha.9", prerelease=True),
        _release("v0.1.0-alpha.10", prerelease=True),
        _release("v0.1.0-alpha.2", prerelease=True),
    ]
    selected = select_release(releases, "0.1.0-alpha.1")
    assert selected is not None
    assert selected.tag == "v0.1.0-alpha.10"


def test_stable_channel_ignores_prereleases() -> None:
    releases = [
        _release("v0.2.0-alpha.1", prerelease=True),
        _release("v0.1.0"),
    ]
    assert select_release(releases, "0.1.0-alpha.1", allow_prerelease=False).tag == "v0.1.0"
    assert select_release(releases, "0.1.0-alpha.1", allow_prerelease=True).tag == "v0.2.0-alpha.1"


def test_auto_channel_follows_current_version() -> None:
    releases = [_release("v0.2.0-alpha.1", prerelease=True)]
    assert select_release(releases, "0.1.0-alpha.1", allow_prerelease=None).version.is_prerelease
    assert select_release(releases, "0.1.0", allow_prerelease=None) is None


def test_drafts_are_ignored() -> None:
    releases = [
        _release("v9.0.0", prerelease=False, draft=True),
        _release("v0.1.0"),
    ]
    assert select_release(releases, "0.1.0", allow_prerelease=False).tag == "v0.1.0"


def test_release_assets_are_parsed() -> None:
    release = _release(
        "v0.1.0-alpha.1",
        prerelease=True,
        assets=[
            {
                "name": "pixma-lab-windows-x64.zip",
                "size": 123,
                "browser_download_url": "https://example.invalid/pixma.zip",
            }
        ],
    )
    assert release.asset("pixma-lab-windows-x64.zip").size == 123
    assert release.version.is_prerelease


def test_check_for_update_honors_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    releases = [_release("v0.1.0-alpha.2", prerelease=True)]
    monkeypatch.setattr(updater, "fetch_releases", lambda **_: releases)
    preview = check_for_update(current="0.1.0-alpha.1")
    assert preview.has_update is True
    assert preview.channel == "preview"
    assert preview.latest == "0.1.0-alpha.2"
    stable = check_for_update(current="0.1.0-alpha.1", allow_prerelease=False)
    assert stable.has_update is False
    assert stable.latest is None


def test_parse_checksums_handles_binary_marker_and_crlf() -> None:
    good = "ab" * 32
    other = "cd" * 32
    text = f"{other}  other.zip\r\n{good} *pixma-lab-windows-x64.zip\r\nbad  pixma-lab-windows-x64.zip\r\n"
    assert parse_checksums(text, "pixma-lab-windows-x64.zip") == good
    assert parse_checksums(text, "missing.zip") is None


def _make_zip(path: Path, exe_bytes: bytes = b"new-exe") -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("pixma-lab.exe", exe_bytes)
        archive.writestr("README.md", "hello")


def _info(tag: str = "v0.1.0-alpha.2") -> UpdateInfo:
    return UpdateInfo(
        current="0.1.0-alpha.1",
        latest=tag.lstrip("v"),
        has_update=True,
        channel="preview",
        repo="Gongkddz/pixma-lab",
        tag=tag,
        release_url="https://example.invalid/release",
        assets=(
            Asset("pixma-lab-windows-x64.zip", 100, "https://example.invalid/pixma.zip"),
            Asset("SHA256SUMS.txt", 100, "https://example.invalid/sums.txt"),
        ),
    )


def test_download_update_verifies_and_verifies_zip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PIXMA_LAB_HOME", str(tmp_path))
    zip_source = tmp_path / "source.zip"
    _make_zip(zip_source)
    expected = hashlib.sha256(zip_source.read_bytes()).hexdigest()
    release = _release(
        "v0.1.0-alpha.2",
        prerelease=True,
        assets=[
            {
                "name": "pixma-lab-windows-x64.zip",
                "size": 100,
                "browser_download_url": "https://example.invalid/pixma.zip",
            },
            {
                "name": "SHA256SUMS.txt",
                "size": 100,
                "browser_download_url": "https://example.invalid/sums.txt",
            },
        ],
    )
    monkeypatch.setattr(updater, "fetch_releases", lambda **_: [release])
    monkeypatch.setattr(
        updater,
        "_download_text",
        lambda *_, **__: f"{expected}  pixma-lab-windows-x64.zip\n",
    )

    def fake_download(url: str, target: Path, **_kwargs) -> str:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(zip_source, target)
        return hashlib.sha256(target.read_bytes()).hexdigest()

    monkeypatch.setattr(updater, "_download_file", fake_download)
    result = download_update(_info())
    assert result.path.is_file()
    assert result.sha256 == expected
    assert result.to_dict()["checksum_verified"] is True


def test_download_update_rejects_checksum_mismatch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PIXMA_LAB_HOME", str(tmp_path))
    release = _release(
        "v0.1.0-alpha.2",
        prerelease=True,
        assets=[
            {
                "name": "pixma-lab-windows-x64.zip",
                "size": 1,
                "browser_download_url": "https://example.invalid/p",
            },
            {
                "name": "SHA256SUMS.txt",
                "size": 1,
                "browser_download_url": "https://example.invalid/s",
            },
        ],
    )
    monkeypatch.setattr(updater, "fetch_releases", lambda **_: [release])
    monkeypatch.setattr(updater, "_download_text", lambda *_, **__: f"{'0' * 64}  pixma-lab-windows-x64.zip\n")
    monkeypatch.setattr(updater, "_download_file", lambda *_, **__: "f" * 64)
    with pytest.raises(UpdateError, match="SHA-256"):
        download_update(_info())
    target = tmp_path / "updates" / "0.1.0-alpha.2" / "downloads" / "pixma-lab-windows-x64.zip"
    assert not target.exists()


def _download_stub(zip_path: Path) -> DownloadResult:
    return DownloadResult(
        version="0.1.0-alpha.2",
        tag="v0.1.0-alpha.2",
        asset_name="pixma-lab-windows-x64.zip",
        path=zip_path,
        sha256="a" * 64,
        size=zip_path.stat().st_size,
        release_url="https://example.invalid/release",
        checksum_asset="SHA256SUMS.txt",
    )


def test_install_source_mode_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(updater, "is_frozen", lambda: False)
    with pytest.raises(UpdateError, match="源码运行"):
        install_update(_info())


def test_install_stages_executable_and_helper(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PIXMA_LAB_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(updater, "is_frozen", lambda: True)
    monkeypatch.setattr(updater.sys, "platform", "win32")
    zip_source = tmp_path / "source.zip"
    _make_zip(zip_source, b"new-exe-contents")
    monkeypatch.setattr(updater, "download_update", lambda *_, **__: _download_stub(zip_source))
    monkeypatch.setattr(updater.shutil, "which", lambda name: "powershell.exe" if "powershell" in name else None)
    seen: dict = {}

    class FakePopen:
        def __init__(self, argv, **kwargs) -> None:
            seen["argv"] = argv
            seen["kwargs"] = kwargs
            self.pid = 4321

    monkeypatch.setattr(updater.subprocess, "Popen", FakePopen)
    target = tmp_path / "portable" / "pixma-lab.exe"
    target.parent.mkdir()
    target.write_bytes(b"old-exe")
    plan = install_update(_info(), target_executable=target)
    assert plan.staged_new.read_bytes() == b"new-exe-contents"
    assert target.read_bytes() == b"old-exe"
    helper_text = plan.helper_script.read_text(encoding="utf-8-sig")
    assert helper_text.startswith("param([int]$OldPid)")
    assert helper_text.count("Move-Item") >= 2
    assert "updated to 0.1.0-alpha.2" in helper_text
    assert seen["argv"][0] == "powershell.exe"
    assert "-OldPid" in seen["argv"]
    assert plan.helper_pid == 4321


class _FakeResponse:
    def __init__(self, data: bytes, declared_length: int | None = None) -> None:
        self._data = data
        length = len(data) if declared_length is None else declared_length
        self.headers = {"Content-Length": str(length)}

    def __enter__(self):
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self._data)
        chunk, self._data = self._data[:size], self._data[size:]
        return chunk


def test_download_file_retries_after_transport_eof(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = {"n": 0}
    payload = b"x" * 2000

    def flaky(*_args, **_kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError("SSL: UNEXPECTED_EOF_WHILE_READING")
        return _FakeResponse(payload)

    monkeypatch.setattr(updater.urllib.request, "urlopen", flaky)
    monkeypatch.setattr(updater.time, "sleep", lambda _seconds: None)
    target = tmp_path / "asset.zip"
    digest = updater._download_file("https://example.invalid/asset.zip", target)
    assert calls["n"] == 2
    assert target.read_bytes() == payload
    assert digest == hashlib.sha256(payload).hexdigest()
    assert not target.with_name(target.name + ".part").exists()


def test_download_file_retries_incomplete_body(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = {"n": 0}
    payload = b"complete-body"

    def truncated_first(*_args, **_kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return _FakeResponse(payload[:4], declared_length=len(payload))
        return _FakeResponse(payload)

    monkeypatch.setattr(updater.urllib.request, "urlopen", truncated_first)
    monkeypatch.setattr(updater.time, "sleep", lambda _seconds: None)
    target = tmp_path / "asset.zip"
    digest = updater._download_file("https://example.invalid/asset.zip", target)
    assert calls["n"] == 2
    assert target.read_bytes() == payload
    assert digest == hashlib.sha256(payload).hexdigest()


def test_download_file_reports_retry_exhaustion(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = {"n": 0}

    def always_fail(*_args, **_kwargs):
        calls["n"] += 1
        raise OSError("network unavailable")

    monkeypatch.setattr(updater.urllib.request, "urlopen", always_fail)
    monkeypatch.setattr(updater.time, "sleep", lambda _seconds: None)
    with pytest.raises(UpdateError, match="已重试 5 次"):
        updater._download_file("https://example.invalid/asset.zip", tmp_path / "asset.zip")
    assert calls["n"] == 5
