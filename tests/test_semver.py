from __future__ import annotations

import pytest

from pixma_lab.updater import SemVer


@pytest.mark.parametrize(
    "text",
    ["", "banana", "1.0.0-", "1.0.0-alpha..1", "1.0.0-01", "1.0.0-alpha_1", "1.2.3.4"],
)
def test_invalid_versions_are_rejected(text: str) -> None:
    with pytest.raises(ValueError):
        SemVer.parse(text)


def test_two_part_version_is_allowed() -> None:
    assert SemVer.parse("v1.2") == SemVer.parse("1.2.0")


def test_semver_precedence() -> None:
    ordered = [
        "0.1.0-alpha.1",
        "0.1.0-alpha.2",
        "0.1.0-alpha.10",
        "0.1.0-alpha.beta",
        "0.1.0-beta.1",
        "0.1.0-rc.1",
        "0.1.0",
        "0.1.1",
        "0.2.0",
    ]
    parsed = [SemVer.parse(item) for item in ordered]
    assert sorted(reversed(parsed)) == parsed
    assert all(left < right for left, right in zip(parsed, parsed[1:], strict=False))


def test_prerelease_is_not_the_same_as_release() -> None:
    assert SemVer.parse("0.1.0-alpha.1") < SemVer.parse("0.1.0")
    assert SemVer.parse("0.1.0-alpha.1").is_prerelease
    assert not SemVer.parse("0.1.0").is_prerelease


def test_build_metadata_does_not_change_precedence() -> None:
    assert SemVer.parse("1.0.0+build.1") == SemVer.parse("1.0.0+build.2")
    assert hash(SemVer.parse("1.0.0+a")) == hash(SemVer.parse("1.0.0+b"))
    assert str(SemVer.parse("v1.2.3-rc.1+abc")) == "1.2.3-rc.1+abc"
