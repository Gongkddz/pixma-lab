"""PyInstaller entry point. Keeps package-relative imports intact."""

from pixma_lab.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
