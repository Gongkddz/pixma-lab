# Third-party notices

Pixma Lab's original source code is licensed under the MIT License. The
project studies the publicly documented work of the following open-source
projects and communities. No third-party source code, binaries, firmware or
captured traces are bundled in the initial release.

## canon-megatank-reset

- Author: Jess Sullivan and contributors
- Repository: <https://github.com/Jesssullivan/canon-megatank-reset>
- License: zlib for code; CC-BY-4.0 for documentation and paper
- Relevance: reverse-engineered Canon G-series service-mode USB transport,
  protocol modelling, capture methodology and safety-gate design.
- Scope note: its hardware validation is for the G6020. Pixma Lab does not
  claim that its PIDs, commands or cipher apply to the MP288.

## canon-g6000-win

- Author: Frelsi778877 and contributors
- Repository: <https://github.com/Frelsi778877/canon-g6000-win>
- License: zlib (per repository README)
- Relevance: independent Windows C# implementation and an example of a
  directly readable Windows updater-friendly desktop utility.
- Scope note: targets the G6000 family, not MP288.

## Canon PIXMA service documentation

The MP280/MP287/MP288 service reference manual is cited as a primary source
for error codes, service-mode functions and ink-absorber counter handling.
Canon's manuals and service tools remain the property of Canon Inc.; no Canon
software or manuals are redistributed here.

## Python

The packaged Windows preview includes a Python runtime through PyInstaller.
Python is distributed under the Python Software Foundation License Version 2.
