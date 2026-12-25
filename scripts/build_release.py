"""Build the Windows x64 portable preview and SHA-256 checksum.

This script is intentionally runnable with only the project dev environment:
    python scripts/build_release.py [--check-tag]
Artifacts land in ``release/`` and are never committed to the source tree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pixma_lab._version import __version__  # noqa: E402

ASSET_NAME = "pixma-lab-windows-x64.zip"
EXE_NAME = "pixma-lab.exe"
PACKAGE_FILES = [
    "README.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "CHANGELOG.md",
]


def _run(argv: list[str]) -> None:
    print("+", " ".join(argv), flush=True)
    subprocess.run(argv, cwd=ROOT, check=True)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(256 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _add(zf: zipfile.ZipFile, arcname: str, data: bytes) -> None:
    info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def build() -> dict:
    if sys.platform != "win32":
        raise SystemExit("Windows x64 release builds must run on Windows.")

    build = ROOT / "build"
    dist = build / "pyinstaller-dist"
    work = build / "pyinstaller-work"
    spec = build / "pyinstaller-spec"
    for directory in (dist, work, spec):
        if directory.exists():
            shutil.rmtree(directory)
    dist.mkdir(parents=True)

    _run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--console",
            "--name",
            "pixma-lab",
            "--paths",
            str(SRC),
            "--distpath",
            str(dist),
            "--workpath",
            str(work),
            "--specpath",
            str(spec),
            str(ROOT / "launcher.py"),
        ]
    )
    exe = dist / EXE_NAME
    if not exe.is_file():
        raise SystemExit(f"PyInstaller did not produce {exe}")

    probe = subprocess.run(
        [str(exe), "version", "--json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    reported = json.loads(probe.stdout)["version"]
    if reported != __version__:
        raise SystemExit(f"Built exe reports {reported}, expected {__version__}")

    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    asset = release / ASSET_NAME
    if asset.exists():
        asset.unlink()
    with zipfile.ZipFile(asset, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        _add(archive, EXE_NAME, exe.read_bytes())
        for relative in PACKAGE_FILES:
            source = ROOT / relative
            if not source.is_file():
                raise SystemExit(f"Missing release file: {source}")
            _add(archive, relative, source.read_bytes())

    digest = _sha256(asset)
    sums = release / "SHA256SUMS.txt"
    sums.write_text(f"{digest}  {ASSET_NAME}\n", encoding="ascii", newline="\n")
    summary = {
        "version": __version__,
        "asset": str(asset),
        "size": asset.stat().st_size,
        "sha256": digest,
        "checksums": str(sums),
        "exe_selftest": reported,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check-tag",
        action="store_true",
        help="require GITHUB_REF_NAME to equal v<project version>",
    )
    args = parser.parse_args()
    if args.check_tag:
        tag = os.environ.get("GITHUB_REF_NAME", "")
        expected = f"v{__version__}"
        if tag != expected:
            raise SystemExit(f"Tag mismatch: GITHUB_REF_NAME={tag!r}, expected {expected!r}")
    build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
