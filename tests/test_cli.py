from __future__ import annotations

import json

import pytest

from pixma_lab import cli
from pixma_lab.updater import Asset, UpdateError, UpdateInfo


def test_version_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["version", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["name"] == "pixma-lab"
    assert payload["repo"] == "Gongkddz/pixma-lab"
    assert "version" in payload


def test_empty_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 0
    assert "usage: pixma-lab" in capsys.readouterr().out


def test_doctor_json_with_no_devices(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "enumerate_canon_devices", lambda: [])
    assert cli.main(["doctor", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["service_mode_validated"] is False
    assert payload["service_commands_available"] is False
    assert payload["canon_devices"] == []


def test_update_check_human_and_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    info = UpdateInfo(
        current="0.1.0-alpha.1",
        latest="0.1.0-alpha.2",
        has_update=True,
        channel="preview",
        repo="Gongkddz/pixma-lab",
        tag="v0.1.0-alpha.2",
        release_url="https://example.invalid/release",
        assets=(Asset("pixma-lab-windows-x64.zip", 10, "https://example.invalid/p"),),
    )
    seen: dict = {}

    def fake_check(*, allow_prerelease=None):
        seen["allow"] = allow_prerelease
        return info

    monkeypatch.setattr(cli, "check_for_update", fake_check)
    assert cli.main(["update", "check"]) == 0
    text = capsys.readouterr().out
    assert "发现更新" in text
    assert "0.1.0-alpha.2" in text
    assert seen["allow"] is None

    assert cli.main(["update", "check", "--stable", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["has_update"] is True
    assert seen["allow"] is False


def test_update_check_reports_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(*, allow_prerelease=None):
        raise UpdateError("network down")

    monkeypatch.setattr(cli, "check_for_update", fail)
    assert cli.main(["update", "check"]) == 1
    assert "network down" in capsys.readouterr().err


def test_update_download_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path
) -> None:
    info = UpdateInfo(
        current="0.1.0-alpha.1",
        latest="0.1.0-alpha.2",
        has_update=True,
        channel="preview",
        repo="Gongkddz/pixma-lab",
        tag="v0.1.0-alpha.2",
        release_url="https://example.invalid/release",
    )
    monkeypatch.setattr(cli, "check_for_update", lambda *, allow_prerelease=None: info)

    class Result:
        def to_dict(self):
            return {
                "version": "0.1.0-alpha.2",
                "path": str(tmp_path / "pixma-lab-windows-x64.zip"),
                "sha256": "a" * 64,
                "size": 42,
                "checksum_verified": True,
            }

    monkeypatch.setattr(cli, "download_update", lambda info: Result())
    assert cli.main(["update", "download", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["checksum_verified"] is True
    assert payload["has_update"] is True
