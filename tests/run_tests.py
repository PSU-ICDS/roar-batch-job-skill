#!/usr/bin/env python3
"""Regression tests for the hpc-batch-job skill template.

Usage:
    python3 tests/run_tests.py            # run all tests
    UPDATE_EXPECTED=1 python3 tests/run_tests.py   # regenerate expected scripts

Two suites of request cases run:
    tests/cases/       checked against tests/fixtures/example-profile.yaml (fake values)
    tests/unit/cases/  checked against the unit's assets/site-profile.yaml, if it exists
Each case NAME.yaml needs expected/NAME.expect.yaml, plus expected/NAME.sbatch
when the expected status is ready.

Tests never contact a scheduler, submit, or cancel jobs.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The skill directory may be renamed by an adopting unit; find it by SKILL.md.
_skill_dirs = sorted(p.parent for p in (ROOT / ".agents" / "skills").glob("*/SKILL.md"))
if len(_skill_dirs) != 1:
    sys.exit(f"expected exactly one skill under .agents/skills/, found {len(_skill_dirs)}")
SKILL = _skill_dirs[0]
SCRIPTS = SKILL / "scripts"
CASES = ROOT / "tests" / "cases"
EXPECTED = ROOT / "tests" / "expected"
PROFILE = ROOT / "tests" / "fixtures" / "example-profile.yaml"
TEMPLATE_PROFILE = SKILL / "assets" / "site-profile.template.yaml"
UNIT_PROFILE = SKILL / "assets" / "site-profile.yaml"
UNIT_CASES = ROOT / "tests" / "unit" / "cases"
UNIT_EXPECTED = ROOT / "tests" / "unit" / "expected"

sys.path.insert(0, str(SCRIPTS))

import yaml  # noqa: E402
from render_slurm import render  # noqa: E402
from validate_profile import validate_profile  # noqa: E402
from validate_request import validate_request  # noqa: E402

PORTABLE_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_script(name, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        capture_output=True,
        text=True,
    )


class FrontmatterTests(unittest.TestCase):
    def test_skill_frontmatter_is_portable(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter")
        meta = yaml.safe_load(text.split("---", 2)[1])
        self.assertEqual(meta["name"], SKILL.name, "name must match the skill directory")
        self.assertRegex(meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(meta["name"]), 64)
        self.assertTrue(0 < len(meta["description"]) <= 1024)
        self.assertLessEqual(set(meta), PORTABLE_FRONTMATTER, "use only portable frontmatter fields")

    def test_referenced_files_exist(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for rel in set(re.findall(r"`((?:references|scripts|assets)/[\w./-]+)`", text)):
            if rel in ("assets/site-profile.yaml", "references/site-policy.md", "references/slurm.md"):
                continue  # created by each adopting unit from the .template files
            self.assertTrue((SKILL / rel).exists(), f"SKILL.md references missing file {rel}")


class ProfileTests(unittest.TestCase):
    def test_fixture_profile_is_valid(self):
        self.assertEqual(validate_profile(load(PROFILE)), [])

    def test_template_profile_fails_only_on_placeholders(self):
        errors = validate_profile(load(TEMPLATE_PROFILE))
        self.assertTrue(errors, "the template must not validate until customized")
        other = [e for e in errors if not e.startswith("unresolved placeholder")]
        self.assertEqual(other, [], "template has structural errors besides placeholders")

    def test_unconfigured_profile_blocks_requests(self):
        request = load(CASES / "gpu-training.yaml")
        report = validate_request(request, load(TEMPLATE_PROFILE))
        self.assertEqual(report["status"], "config_error")

    def test_unit_profile_is_valid(self):
        if not UNIT_PROFILE.exists():
            self.skipTest("no assets/site-profile.yaml yet (expected in the generic template)")
        self.assertEqual(validate_profile(load(UNIT_PROFILE)), [])

    def test_missing_profile_exits_config_error(self):
        result = run_script("validate_request.py", CASES / "gpu-training.yaml", "--profile", "/nonexistent.yaml")
        self.assertEqual(result.returncode, 3)


class CaseTests(unittest.TestCase):
    """One test per request in tests/cases/, checked against tests/expected/."""


class UnitCaseTests(unittest.TestCase):
    """One test per request in tests/unit/cases/, checked against tests/unit/expected/."""


def make_case_test(case_path, expected_dir, profile_path):
    def test(self):
        if not profile_path.exists():
            self.skipTest(f"{profile_path.name} does not exist")
        request = load(case_path)
        expect = load(expected_dir / (case_path.stem + ".expect.yaml"))
        profile = load(profile_path)
        report = validate_request(request, profile)
        self.assertEqual(report["status"], expect["status"], report)
        for fragment in expect.get("errors_contain", []):
            self.assertTrue(
                any(fragment in e for e in report["errors"]),
                f"no error contains {fragment!r}: {report['errors']}",
            )
        asked = {q["field"] for q in report["questions"]}
        for field in expect.get("questions_for", []):
            self.assertIn(field, asked)
        if report["status"] == "ready":
            script = render(request, profile, report["resolved"])
            expected = expected_dir / (case_path.stem + ".sbatch")
            if os.environ.get("UPDATE_EXPECTED"):
                expected.write_text(script, encoding="utf-8")
            self.assertTrue(expected.exists(), f"missing {expected}; run with UPDATE_EXPECTED=1")
            self.assertEqual(script, expected.read_text(encoding="utf-8"))
            if subprocess.run(["bash", "-n"], input=script, text=True).returncode != 0:
                self.fail("rendered script has shell syntax errors")

    return test


for _cls, _cases, _expected, _profile in (
    (CaseTests, CASES, EXPECTED, PROFILE),
    (UnitCaseTests, UNIT_CASES, UNIT_EXPECTED, UNIT_PROFILE),
):
    for _path in sorted(_cases.glob("*.yaml")):
        setattr(_cls, "test_" + _path.stem.replace("-", "_"), make_case_test(_path, _expected, _profile))


class RenderCliTests(unittest.TestCase):
    def test_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "job.sbatch"
            out.write_text("existing")
            result = run_script("render_slurm.py", CASES / "gpu-training.yaml", "--profile", PROFILE, "--output", out)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(out.read_text(), "existing")

    def test_refuses_to_render_invalid_request(self):
        result = run_script("render_slurm.py", CASES / "invalid-policy.yaml", "--profile", PROFILE)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("#SBATCH", result.stdout)


class SafetyTests(unittest.TestCase):
    def test_scripts_do_not_execute_commands_or_use_network(self):
        banned = re.compile(
            r"^\s*(import|from)\s+(subprocess|urllib|requests|socket|http)\b|\bos\.(system|popen|exec\w*|spawn\w*)\b",
            re.MULTILINE,
        )
        for path in SCRIPTS.glob("*.py"):
            self.assertIsNone(banned.search(path.read_text(encoding="utf-8")), f"{path.name} must not run commands or use the network")


if __name__ == "__main__":
    unittest.main(verbosity=2)
