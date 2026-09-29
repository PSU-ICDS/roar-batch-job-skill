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
HETERO_PROFILE = ROOT / "tests" / "fixtures" / "example-hetero-profile.yaml"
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
    # stdout/stderr=PIPE and universal_newlines, not capture_output/text:
    # Roar submit nodes ship Python 3.6 and those kwargs arrived in 3.7.
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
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

    def test_license_and_notice_are_bundled(self):
        # Users install by copying the skill folder alone, so the attribution
        # files must travel with it and stay identical to the repo-root copies.
        for name in ("LICENSE", "NOTICE"):
            bundled = SKILL / name
            self.assertTrue(bundled.exists(), f"{name} is missing from the skill folder")
            self.assertEqual(
                bundled.read_text(encoding="utf-8"),
                (ROOT / name).read_text(encoding="utf-8"),
                f"{name} in the skill folder has drifted from the repo root; copy it again",
            )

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
            if subprocess.run(["bash", "-n"], input=script, universal_newlines=True).returncode != 0:
                self.fail("rendered script has shell syntax errors")

    return test


for _cls, _cases, _expected, _profile in (
    (CaseTests, CASES, EXPECTED, PROFILE),
    (UnitCaseTests, UNIT_CASES, UNIT_EXPECTED, UNIT_PROFILE),
):
    for _path in sorted(_cases.glob("*.yaml")):
        setattr(_cls, "test_" + _path.stem.replace("-", "_"), make_case_test(_path, _expected, _profile))


class OptionalFeatureTests(unittest.TestCase):
    """Account patterns, node classes, constraints, billing ratios, and optional QoS."""

    @classmethod
    def setUpClass(cls):
        cls.profile = load(HETERO_PROFILE)

    def request(self, **overrides):
        req = {
            "schema_version": 1,
            "job_name": "t",
            "command": "python run.py",
            "workdir": "/example/work/jdoe/run",
            "account": "example-free",
            "partition": "large",
            "resources": {"nodes": 1, "ntasks": 1, "cpus_per_task": 4, "memory_gb": 16,
                          "memory_scope": "per_node", "walltime": "01:00:00"},
            "output": {"stdout": "logs/%x-%j.out", "stderr": "logs/%x-%j.err"},
        }
        res = overrides.pop("resources", {})
        req["resources"].update(res)
        req.update(overrides)
        return req

    def check(self, req):
        return validate_request(req, self.profile)

    def test_fixture_is_valid(self):
        self.assertEqual(validate_profile(self.profile), [])

    def test_account_pattern_matches_and_notes_verification(self):
        report = self.check(self.request(account="abc123_cr_default"))
        self.assertEqual(report["status"], "ready", report)
        self.assertTrue(any("example_accounts" in n for n in report["notes"]))

    def test_account_pattern_rejects_other_names(self):
        report = self.check(self.request(account="Robert'); DROP"))
        self.assertIn("is not an allowed account", " ".join(report["errors"]))

    def test_account_allowed_partitions(self):
        report = self.check(self.request(account="abc123_sc_default"))
        self.assertIn("may only use partitions: reserved", " ".join(report["errors"]))
        report = self.check(self.request(account="abc123_sc_default", partition="reserved"))
        self.assertEqual(report["status"], "ready", report)

    def test_qos_optional(self):
        report = self.check(self.request())
        self.assertNotIn("qos", {q["field"] for q in report["questions"]})
        script = render(self.request(), self.profile, report["resolved"])
        self.assertNotIn("--qos", script)

    def test_gpu_count_checked_per_type(self):
        report = self.check(self.request(resources={"gpus_per_node": 2, "gpu_type": "bigfake"}))
        self.assertEqual(report["status"], "ready", report)
        report = self.check(self.request(resources={"gpus_per_node": 3, "gpu_type": "bigfake"}))
        self.assertIn("no node in large has 3 bigfake GPU(s)", " ".join(report["errors"]))
        report = self.check(self.request(resources={"gpus_per_node": 4, "gpu_type": "smallfake"}))
        self.assertEqual(report["status"], "ready", report)

    def test_gpu_node_limits_apply_to_matching_class(self):
        # 32 CPUs fits large CPU nodes but not the 24-core smallfake GPU nodes.
        report = self.check(self.request(resources={"cpus_per_task": 32, "gpus_per_node": 1, "gpu_type": "smallfake"}))
        self.assertIn("exceeds the large limit of 24 for the node classes", " ".join(report["errors"]))

    def test_any_gpu_type_can_be_disallowed(self):
        report = self.check(self.request(resources={"gpus_per_node": 1, "gpu_type": "any"}))
        self.assertIn("'any' is not allowed", " ".join(report["errors"]))
        report = self.check(self.request(resources={"gpus_per_node": 1}))
        question = next(q for q in report["questions"] if q["field"] == "resources.gpu_type")
        self.assertNotIn("any", question["question"])

    def test_constraint_validated_and_rendered(self):
        req = self.request(resources={"constraint": ["newcpu"], "cpus_per_task": 64})
        report = self.check(req)
        self.assertEqual(report["status"], "ready", report)
        self.assertIn("#SBATCH --constraint=newcpu", render(req, self.profile, report["resolved"]))
        report = self.check(self.request(resources={"constraint": ["oldcpu"], "cpus_per_task": 64}))
        self.assertIn("exceeds the large limit of 40", " ".join(report["errors"]))
        report = self.check(self.request(resources={"constraint": ["nosuch"]}))
        self.assertIn("constraint feature 'nosuch' is not available", " ".join(report["errors"]))
        report = self.check(self.request(partition="small", resources={"constraint": ["newcpu"]}))
        self.assertIn("declares no node features", " ".join(report["errors"]))

    def test_cpu_and_memory_must_fit_one_class(self):
        # 64 CPUs only on cpu-new (500 GB); 450 GB fits cpu-new; 64 CPUs + 450 GB is fine.
        report = self.check(self.request(resources={"cpus_per_task": 64, "memory_gb": 450}))
        self.assertEqual(report["status"], "ready", report)
        # 48 CPUs fits cpu-new or gpu-big; 600 GB fits none.
        report = self.check(self.request(resources={"cpus_per_task": 48, "memory_gb": 600}))
        self.assertIn("exceeds the large limit of 500 GB", " ".join(report["errors"]))

    def test_recommends_cheapest_fitting_partition(self):
        cases = [
            ({"cpus_per_task": 4, "memory_gb": 16}, "small"),     # fits the 4 GB/core ratio
            ({"cpus_per_task": 4, "memory_gb": 128}, "fat"),      # 32x1 vs 16x2 vs 7x2.5
            ({"nodes": 2, "ntasks": 2, "memory_gb": 16}, "large"),  # small is single-node
            ({"gpus_per_node": 1, "gpu_type": "bigfake"}, "large"),
        ]
        for res, expected in cases:
            report = self.check(self.request(partition=None, resources=res))
            self.assertEqual(report["recommendation"][0]["partition"], expected, (res, report["recommendation"]))
            question = next(q for q in report["questions"] if q["field"] == "partition")
            self.assertIn(f"Recommended: {expected}", question["question"])

    def test_recommendation_never_picks_restricted_partition(self):
        report = self.check(self.request(partition=None))
        self.assertNotIn("reserved", [r["partition"] for r in report["recommendation"]])

    def test_recommendation_respects_account_partitions(self):
        report = self.check(self.request(partition=None, account="abc123_sc_default"))
        self.assertEqual(report["recommendation"], [])
        question = next(q for q in report["questions"] if q["field"] == "partition")
        self.assertIn("Options: reserved", question["question"])

    def test_chosen_partition_gets_billing_and_cheaper_notes(self):
        report = self.check(self.request(partition="small", resources={"memory_gb": 100}))
        notes = " ".join(report["notes"])
        self.assertIn("billed as 25 cores", notes)
        self.assertIn("fat may cost less", notes)

    def test_partition_level_hardware_rejected_with_node_classes(self):
        profile = load(HETERO_PROFILE)
        profile["partitions"][1]["cpus_per_node"] = 64
        self.assertIn("must not be set when node_classes is used", " ".join(validate_profile(profile)))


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
