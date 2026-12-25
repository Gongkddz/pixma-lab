# Changelog

All notable changes follow [Keep a Changelog](https://keepachangelog.com/) and
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0-alpha.2] — 2026-12-26

### Fixed

- Update downloads now retry transient SSL/connection EOFs and partial bodies
  with exponential backoff (5 attempts), then still enforce SHA-256 and archive
  structure. This was found during the live `v0.1.0-alpha.1` acceptance run.
- GitHub Actions updated to `actions/checkout@v7` and `actions/setup-python@v7`
  (the Dependabot-tested versions), removing the Node 20 deprecation warning.

### Changed

- First real end-to-end self-update acceptance (alpha.1 → alpha.2 via GitHub)
  is performed on the maintainer's Windows machine.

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
