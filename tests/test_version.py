from __future__ import annotations

import tomllib
from pathlib import Path

from pixma_lab._version import __version__


def test_display_version_matches_pep440_project_version() -> None:
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    expected = (
        __version__.replace("-alpha.", "a").replace("-beta.", "b").replace("-rc.", "rc")
    )
    assert project["project"]["version"] == expected


def test_project_declares_zero_runtime_dependencies() -> None:
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == []
