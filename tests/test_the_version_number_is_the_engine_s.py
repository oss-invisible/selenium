"""The first number of this package's version is the engine's number.

One number for every part of the product: a package called 77.x.y drives the
firefox-77 engine, and nothing else. This runs in the job `unit` of tests.yml
and in the job `gate` of publish.yml, which blocks the upload to PyPI.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from invisible_core import active_seal

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def engine_number() -> int:
    """From the seal of the installed core, never written here."""
    return int(active_seal().tag.split("-")[1])


def core_requirement() -> str:
    deps = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["dependencies"]
    found = [d for d in deps if re.match(r"invisible[-_]core\b", d)]
    assert len(found) == 1, "expected one invisible-core dependency, found %r" % found
    return found[0]


def wrong_numbers(version: str, engine: int, requirement: str) -> list[str]:
    """What is wrong with these numbers, one sentence per wrong one."""
    wrong = []
    major = int(version.split(".")[0])
    if major != engine:
        wrong.append(
            "version %s starts with %d, but the installed core drives firefox-%d: "
            "the first number must be %d" % (version, major, engine, engine))
    spec = re.sub(r"^invisible[-_]core\s*", "", requirement).replace(" ", "")
    exact = re.fullmatch(r"==(\d+)(\.\d+)*", spec)
    ranged = re.fullmatch(r">=(\d+)(\.\d+)*,<(\d+)", spec)
    if exact:
        core = int(exact.group(1))
    elif ranged and int(ranged.group(3)) == int(ranged.group(1)) + 1:
        core = int(ranged.group(1))
    else:
        wrong.append(
            "dependency %r can resolve to another first number: it must be "
            "==%d.x.y or >=%d.x,<%d" % (requirement, major, major, major + 1))
        return wrong
    if core != major:
        wrong.append(
            "dependency %r is of the %d line, but version %s is of the %d line: "
            "both first numbers must be the same" % (requirement, core, version, major))
    return wrong


def test_the_version_number_is_the_engine_s():
    project = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    wrong = wrong_numbers(project["version"], engine_number(), core_requirement())
    assert not wrong, "; ".join(wrong)


@pytest.mark.parametrize("version, requirement", [
    ("0.11.0", "invisible_core==51.48.0"),       # what was published before
    ("77.12.0", "invisible_core==51.48.0"),      # the old core under the new number
    ("77.12.0", "invisible_core>=77.0"),         # no upper bound
    ("77.12.0", "invisible_core>=77.0,<79"),     # two lines in one range
    ("77.12.0", "invisible_core"),               # anything
])
def test_each_wrong_number_is_refused(version, requirement):
    assert wrong_numbers(version, 77, requirement)


@pytest.mark.parametrize("requirement", [
    "invisible_core==77.91.0", "invisible_core>=77.91,<78",
])
def test_the_allowed_forms_pass(requirement):
    assert wrong_numbers("77.12.0", 77, requirement) == []
