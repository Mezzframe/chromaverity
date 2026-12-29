"""The release SBOM check: a wrong parts list must never reach the signing step."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "check_sbom.py"
spec = importlib.util.spec_from_file_location("check_sbom", SCRIPT)
check_sbom = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_sbom)


def sbom(name="chromaverity", version="1.2.3", **extra):
    root = {"name": name, "type": "application"}
    if version is not None:
        root["version"] = version
    base = {"bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": "urn:uuid:0-1"}
    return {**base, "metadata": {"component": root}, **extra}


def run(tmp_path, text, version="1.2.3"):
    path = tmp_path / "sbom.json"
    path.write_text(text, encoding="utf-8")
    return check_sbom.main([str(path), "--version", version])


@pytest.mark.parametrize("version", ["1.2.3", "0.9.0rc1"])
@pytest.mark.parametrize("extra", [{}, {"components": []}])
def test_a_right_sbom_passes(tmp_path, version, extra):
    assert run(tmp_path, json.dumps(sbom(version=version, **extra)), version) == 0


@pytest.mark.parametrize(
    ("bad", "says"),
    [
        (sbom(version="1.2.4"), "version is '1.2.4'"),
        (sbom(version=None), "version is None"),               # what the usual command gave us
        (sbom(components=[{"name": "pip"}]), "don't ship: pip"),   # and this
        (sbom(components="pip"), "not a list"),
        (sbom(serialNumber=None), "has no serialNumber"),      # what stopped v0.1.1
        (sbom(serialNumber=""), "has no serialNumber"),
        (sbom(specVersion=None), "has no specVersion"),
        (sbom(name="chromaverity-evil"), "describes 'chromaverity-evil'"),
        ({"bomFormat": "CycloneDX"}, "describes None"),
        ({"bomFormat": "CycloneDX", "metadata": []}, "describes None"),
        ({"spdxVersion": "SPDX-2.3"}, "not a CycloneDX SBOM"),
        ([], "not a CycloneDX SBOM"),
    ],
)
def test_a_wrong_sbom_fails_and_says_why(tmp_path, capsys, bad, says):
    assert run(tmp_path, json.dumps(bad)) == 1
    assert says in capsys.readouterr().err


def test_every_problem_is_listed():
    bad = sbom(name="x", version="9", components=[{"name": "pip"}, {"name": "wheel"}])
    assert len(check_sbom.problems(bad, "1.2.3")) == 3


def test_broken_json_fails(tmp_path):
    assert run(tmp_path, "{not json") == 1


def test_missing_file_fails(tmp_path):
    assert check_sbom.main([str(tmp_path / "nope.json"), "--version", "1.2.3"]) == 1
