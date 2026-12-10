import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pytest

import lint

FIX = Path(__file__).parent / "fixtures" / "lint"
STRICT = {"Home.xml"}


def test_clean_fixture_has_no_findings():
    assert lint.run(FIX / "clean", STRICT) == []


@pytest.mark.parametrize(
    "fixture,rule",
    [
        ("bad_wellformed", "xml-wellformed"),
        ("bad_include", "include-defined"),
        ("bad_include_dup", "include-unique"),
        ("bad_include_unused", "include-used"),
        ("bad_texture", "texture-exists"),
        ("bad_string", "string-defined"),
        ("bad_color", "no-color-literal"),
        ("bad_font", "no-raw-font"),
    ],
)
def test_fixture_violates_exactly_one_rule(fixture, rule):
    findings = lint.run(FIX / fixture, STRICT)
    assert [f[2] for f in findings] == [rule], findings


@pytest.mark.parametrize("fixture", ["bad_color", "bad_font"])
def test_strict_rules_only_apply_to_strict_files(fixture):
    assert lint.run(FIX / fixture, set()) == []
