# Changelog

All notable changes follow [Keep a Changelog](https://keepachangelog.com/) and
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Documentation
- Recorded dry-run negative result: Wetting Liquid Counter Set on MP280 returns
  official Error 002 locally (zero vendor frames).
- Recorded dry-run negative result: Clear Ink Counter with Absorber=Platen on
  MP280 returns official Error 002 locally (zero vendor frames); only Main was
  exercised successfully.
- Field-dictionary update from a controlled one-page copy diff: TPAGE TTL/COPY,
  SC TTL/COPY and ASF All/PP +1, PC.C +1, P_ON.S +1, LPT updated; ER/CH_*/IL unchanged.
- Verified `cmd 0x0D` target-value writes on the healthy printer: payload
  `00 01` → D=10.0%/DF=00009, `00 05` → D=50.0%/DF=00001 (status 0, only D/DF
  changed); each was restored with Clear Main to D=0.0%/DF=01000. Exact 0.1%
  values such as the prior 0.2% cannot be restored through this 10-point UI
  path; baseline is now D=0.0%/DF=01000. Additional 20% test (payload 00 02)
  gave D=20.0/DF=00004, confirming the strong DF relation
  `floor(100/D%)-1` for D>0 (0.0 shows 1000) across five controlled samples.

- Add [HANDBOOK.md](HANDBOOK.md): a single field guide / lab handbook for the
  MP280/MP288 service mode — verified USBPRINT transport, session seed, Type3
  envelope and cipher, EEPROM reading and clearing protocol, EEPROM field
  dictionary, official Service Tool capability matrix, Frida capture/dry-run
  methods, pitfalls and a two-minute handoff checklist for future agents.
- Refresh project conventions for the alpha.9 state: `AGENTS.md` now has a
  reading order, dual-printer identity rule, write-safety gates, current
  directory map and documentation sync matrix; `docs/ARCHITECTURE.md`,
  `docs/HARDWARE.md`, `docs/ROADMAP.md` and `docs/PROTOCOL.md` no longer claim
  writes are unimplemented or UNIT-A is missing. Sanitise real device serial
  numbers / instance suffixes from public docs and test fixtures.
- HANDBOOK §7.4 documents the current backup/restore boundary (EEPROM Information
  report, not a raw full-register image; no general restore-write yet) and the
  zero-write `Ink Absorber Counter` 50% dry-run finding (`cmd 0x0D`, payload
  `00 05`; mapping not yet proven).

## [0.1.0-alpha.10] — 2026-12-26

### Added

- Expanded `eeprom-read --json` field parsing: now returns `ER0..ER9`,
  `CH_NEW_BK_STD/MINI`, `CH_NEW_CL_STD/MINI`, `IL_BK/Y/M/C`, `P_ON`,
  `IF_USB2`, all `ASF_*` counters, and `INK_OFF_BK/CL` in addition to the
  headline/page/counter fields. Verified live on the healthy MP280
  (48 fields parsed, D=0.0%/DF=01000 at read time).
- Test for the extended synthetic EEPROM report; suite now 63 tests.

### Documentation / research

- HANDBOOK §7.4/§8 records the verified `cmd 0x0D` target-value encoding
  (`payload 00 01/02/05` → D 10/20/50%), the strong DF relation
  `floor(100/D%)-1` for D>0, the 0.1%-precision restoration limit, the
  backup-scope boundary, and the one-copy EEPROM field-delta fingerprint.
- Negative dry-run results recorded: Clear Ink Counter Absorber=Platen and
  Wetting Liquid Counter Set return official local Error 002 with zero vendor
  frames on MP280.

### Not changed

- No new write CLI command: only verified `clear-counter` remains exposed.
  `cmd 0x0D` target-value writes were validated by a private test script;
  the healthy printer is left at D=0.0%/DF=01000 after Clear Main restore.

## [0.1.0-alpha.9] — 2026-12-26

### Added

- `clear-counter` command (Windows service mode): controlled waste-ink counter
  reset for whitelisted MP280/MP288-family printers. Default is a read-only
  dry run; an actual write requires `--apply` **and** typing `CLEAR` (or an
  explicit `--yes` for automation). Before writing it auto-saves the full
  EEPROM JSON backup under the user data directory (`backups/`), then sends
  exactly one verified Clear Ink Counter Main frame (`cmd 0x0D`, payload
  `0000`), no retry, and immediately reads back the EEPROM. Result JSON is
  saved beside the backup.
- Type3 envelope/cipher support for the fixed `0x0D` command and a captured
  dry-run vector test.

### Verified on hardware (owner's healthy MP280, service mode)

- Healthy printer baseline: `D=53.1%`, `DF=00000`.
- After one Clear Ink Counter write: **`D=0.0%`, `DF=01000`** — only those two
  fields changed in the full EEPROM text diff.
- After owner power-cycled, printer returned to normal USB mode
  (`04A9:1746`) and the owner successfully used its Copy function (one page).
  Re-entering service mode read back `D=0.2%`, `DF=00499`, and normal counter
  increments (TPAGE/SC/LPT) from that copy; the reset persisted and the
  printer remained usable.
- P10 with its B200 fault returns official `Error! (error code : 009)` and
  unchanged D for the same command; this is documented as a hardware fault
  block, not a reset success.

### Fixed

- `eeprom-read` now recognises the `\n\r\n\r\n\r` end marker in addition to
  NUL padding, so healthy post-reset units with non-zero trailing EEPROM
  bytes still read correctly.

## [0.1.0-alpha.8] — 2026-12-26

### Added

- `eeprom-read` command: pure-Python, read-only MP280/MP288 EEPROM reader for
  Windows service mode (`04A9:12FE`). It performs the fixed handshake
  (`0x81 000003`), derives the per-session seed from GET `0x82`, builds the
  reversed Type3 envelopes for the fixed selector `0x10 0000` and query `0x15`,
  then decrypts the 20-byte `GET 0x86` blocks into the EEPROM information text.
- Public `mp280_protocol` module with the reversed Type3 index/code/shift
  tables, session-seed derivation, envelope construction, encrypt/decrypt,
  EEPROM reassembly and headline/counter field parsing.
- Test vectors captured from official Service Tool v3400 sessions and a live
  P10 read; synthetic EEPROM text is used in tracked tests (no real serial
  number is committed).

### Verified on hardware (UNIT-B, P10, service mode)

- Official Service Tool v3400 (run on the owner's Windows host under Frida
  tracing) opened **EEPROM Information** via `EEPROM Save` and reported
  `MP280`, `VER 1.050`, `D=020.7`, `DF=00003`, `ER0..ER9`, `PC`, `TPAGE`,
  `CH_BK=146`, `CH_CL=084`, `SC` and the rest of the dump.
- The independently written Python reader (`pixma-lab eeprom-read`) then
  produced the same 32-block dump and parsed values byte-for-byte, including
  `D_percent = 20.7`. Type3 encryption was verified against two captured
  plaintext/ciphertext pairs before going live.

### Safety / not changed

- Read-only: no waste-ink counter reset, no EEPROM write, no arbitrary vendor
  command parameter. Writes remain blocked behind the project's evidence,
  backup, dry-run, read-back and rollback gates.

## [0.1.0-alpha.7] — 2026-12-26

### Added

- `vendor-read` command: sends only the verified read-only vendor GET `0x8a`
  request header (`8a 00 00`) via `IOCTL_USBPRINT_VENDOR_GET_COMMAND`
  (`0x22003c`) to a service-mode MP288 and prints the opaque raw response.
  No SET command, no arbitrary command parameter, and no write path exists.
- Research notes for the quarantined Service Tool v3400 static analysis:
  `docs/research/v3400-static-analysis.md`.

## [0.1.0-alpha.6] — 2026-12-26

### Added

- `probe` command: enumerates the Windows usbprint device interface and sends
  only the standard read-only `IOCTL_USBPRINT_GET_1284_ID` request to a
  service-mode Canon device (`04A9:12FE`). Normal-mode devices are refused.
- Observed MP288 service-mode mapping: `04A9:12FE`, single printer-class interface
  `07/01/02`, bound to `usbprint.sys`, single friendly name `Canon Device`.
- Parser and tests for the observed two-byte `a7a7` prefix plus ASCII 1284 ID.

### Verified on hardware (UNIT-B, P10, service mode)

- `12FE` read-only request returned 167 bytes in one attempt, no admin required:
  `MFG:Canon;MDL:Device;DES:Canon Device;VER:1.050;STA:10;HRI:CHN;PDR:7;...`.
- No vendor set/get, EEPROM read or counter write has been sent.

### Self-update verified

- Live `alpha.5 → alpha.6` self-update from GitHub completed in ~2 s; new exe hash
  matches the official alpha.6 asset, `.bak` is the old alpha.5 exe, log shows PID,
  and the updated exe successfully ran `probe` against the live service-mode printer.

## [0.1.0-alpha.5] — 2026-12-26

### Added

- Read-only `watch` command for M1: polls Canon USB nodes, prints an initial
  snapshot and add/remove events, and can append every event as JSONL for later
  evidence. It never opens the printer for I/O or sends commands.
- Unit tests for snapshot, add/remove diffing, JSON serialization, empty device
  list and invalid interval handling (41 tests total locally).

### Not changed

- No printer write, service-mode handshake, EEPROM read or reset functionality.

### Verified

- Live GitHub self-update from the previously updated alpha.4 exe succeeded:
  alpha.5 installed in ~2 s, updated exe hash matches the alpha.5 release asset exe,
  `.bak` is the old alpha.4 exe, helper log shows the correct PID, second check is up to date.
- Updated exe's `watch --polls 1 --json` reports the normal-mode Canon node snapshot.

## [0.1.0-alpha.4] — 2026-12-26

### Changed

- Documentation and preview-status refresh; link the verification log from README.
- Acceptance target for the repaired self-updater path (alpha.3 → alpha.4).

### Not changed

- No printer communication or write capability was added; read-only only.

### Verified

- Downloaded the published alpha.3 from GitHub and ran its `update install --yes`:
  alpha.4 was downloaded, verified, and swapped in after the old process exited.
  The updated exe SHA-256 matches the alpha.4 release exe byte-for-byte; the `.bak`
  matches the original alpha.3 exe; second update check reports up to date.

## [0.1.0-alpha.3] — 2026-12-26

### Fixed

- The generated PowerShell self-update helper now declares `param([int]$OldPid)`.
  Live acceptance of alpha.2 showed the helper received an empty PID and exited
  before swapping; a local helper test now verifies the old exe is moved to `.bak`
  and the staged `.new` becomes the new exe. The full GitHub round-trip is verified
  by alpha.3 → alpha.4.

## [0.1.0-alpha.2] — 2026-12-26

### Fixed

- Update downloads now retry transient SSL/connection EOFs and partial bodies
  with exponential backoff (5 attempts), then still enforce SHA-256 and archive
  structure. This was found during the live `v0.1.0-alpha.1` acceptance run.
- GitHub Actions updated to `actions/checkout@v7` and `actions/setup-python@v7`
  (the Dependabot-tested versions), removing the Node 20 deprecation warning.

### Known issue

- In the first real GitHub self-update attempt from alpha.1 to alpha.2, download
  and checksum verification succeeded, but the generated PowerShell helper lacked
  the `param` declaration and did not swap the executable. Fixed in alpha.3.

## [0.1.0-alpha.1] — 2026-12-26

### Added

- Read-only Canon USB device enumeration on Windows (SetupAPI) and Linux (sysfs).
- `doctor`, `devices`, `update check`, `update download`, and `update install` CLI commands.
- GitHub Releases update channel pointed at `Gongkddz/pixma-lab`, with SemVer
  comparison, prerelease-aware selection, SHA-256 verification and a delayed
  Windows self-replacement helper.
- MIT license, project governance, roadmap, architecture notes, hardware/protocol
  ledgers, CI and tag-driven Windows release workflow.

### Not yet

- No service-mode transport, read command or EEPROM write has been validated yet.
- P10 hardware diagnosis and waste-ink reset are future milestones, not claims of this release.
