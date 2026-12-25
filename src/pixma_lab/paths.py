"""Stable local paths and runtime-shape helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "pixma-lab"


def app_data_dir() -> Path:
    """Return the per-user state directory without creating it."""
    override = os.environ.get("PIXMA_LAB_HOME")
    if override:
        return Path(override).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / APP_DIR_NAME
        return Path.home() / "AppData" / "Local" / APP_DIR_NAME
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return Path(xdg).expanduser() / APP_DIR_NAME
    return Path.home() / ".local" / "state" / APP_DIR_NAME


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def executable_path() -> Path | None:
    return Path(sys.executable).resolve() if is_frozen() else None
