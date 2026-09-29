# Changelog

All notable changes to the Roar batch-job skill are recorded here. The skill version is `metadata.skill_version` in `SKILL.md` and follows semantic versioning:

- **MAJOR:** incompatible changes to the request schema, site profile schema, or output.
- **MINOR:** new schedulers, fields, or backward-compatible guidance.
- **PATCH:** clarifications and bug fixes.

> Based on hpc-batch-job-skill template commit `c50b455` (0.1.0 + Unreleased). Portable changes proposed upstream are listed in [`review.md`](review.md). Entries for 0.1.0 and the upstream Unreleased section describe the template as it was adopted.

## [Unreleased]

### Roar customization

- Renamed the skill to `roar-batch-job`.
- Added the Roar site profile, site policy, and Slurm notes.
- Set the security contact to icds@psu.edu.
- Licensed under Apache-2.0, with a `NOTICE` file requiring acknowledgement of Penn State ICDS and disclaiming liability.

### Verified against the cluster (2026-09-29)

`tools/roar-facts.sh --probe-job open` was run on a submit node. Every `REPLACE_WITH_` placeholder is now resolved and `policy_last_verified` is set to 2026-09-29. See `OPEN-QUESTIONS.md` for the per-item record.

- **Profile:** Slurm 26.05.1 on cluster `2e`; 14-day wall time on basic/standard/himem; `MaxArraySize` 5001; verified billing weights as partition cost (basic 1.00, standard 2.01, himem 2.76); real `RealMemory` for every node class; verified conda one-liner.
- **Corrected against the scheduler.** The user guide overstates A40 node memory (1024 GB documented, 493 GB real) and single-V100 node memory (512 GB documented, 241 GB real); both are now the real values, and the errors should be reported to ICDS. The A40 nodes also carry no CPU-family feature, so `features` no longer claims `icelake`.
- **Added node classes** that the draft missed: 4 CPU-only Cascade Lake nodes in `standard`, the A100 MIG slices (`a100_1g`, `a100_2g`, `a100_3g`, each its own class so per-type counts stay correct), and the two one-off `sla-prio` nodes (a 20-core/2973 GB `ma` node and a 64-core `rtx_pro_6000` node).
- **`sla-prio` jobs no longer carry a QoS at all.** The draft claimed all four QoS were available there; the scheduler allows only `normal` and `reserved`, and per the project owner the skill now sends none: the QoS comes from the allocation's association. The partition records `allowed_qos: []`, the renderer emits no `--qos` line, and a request that names one is rejected with `partition sla-prio takes no QoS`. This needed a portable change to `validate_request.py` — see `review.md` item 9.
- **`basic` is no longer capped at one node** in the profile. Slurm sets `MaxNodes=UNLIMITED`; the no-Infiniband warning moved to `site-policy.md` where it belongs.
- **Site policy:** filled in the maintenance and data-classification sections (Low/Moderate data only; High data belongs on another ICDS service), recorded verified GPU prices so the skill can recommend the cheapest adequate GPU, documented the `mgc-*` partitions as out of scope, and confirmed by measurement that a CPU-only job on a GPU node is billed identically.

### Removed template content

- Removed the generic template files: `CUSTOMIZING.md`, `hpc-batch-ai-skill-guide.md`, `references/customization-checklist.md`, and the `.template` copies of the site profile, site policy, and Slurm reference. They remain in the upstream template and in this repository's history (commit `f258a8b`).
- `SKILL.md` no longer carries `metadata.template`, describes the skill as Roar-specific, and states the real Python requirement (3.6+).
- `references/examples.md` now uses Roar partitions, accounts, and GPU types instead of the template's fake profile.
- `README.md`, `USING.md`, `CONTRIBUTING.md`, `SECURITY.md`, and the adapters describe the Roar skill rather than a template for adopting units.
- `tests/run_tests.py` requires the Roar profile instead of skipping when it is absent, and no longer tests the removed template profile.

### Fixed

- The scripts and test suite now run on Python 3.6, the stock interpreter on Roar submit nodes. `validate_profile.py` used `date.fromisoformat` and `tests/run_tests.py` used the `subprocess.run` kwargs `capture_output` and `text`, all of which are Python 3.7+; the whole suite failed on a submit node before this. All 37 tests now pass there.
- `LICENSE` and `NOTICE` are copied into the skill folder so that copy and zip installs keep the attribution, with a test that they do not drift from the repo-root copies.
- An empty `partitions[].allowed_qos` is now meaningful instead of malformed. It previously rejected every QoS with a message that trailed off after the colon, and would have asked "Which QoS?" with no options when `qos_required` was true.

### Tests

- `tests/unit/` now exercises the real Roar profile, covering the A100 MIG slices, the corrected A40 node memory, and both sides of the sla-prio QoS rule.

## [0.2.0] - unreleased

### Added

- `partitions[].node_classes` for heterogeneous partitions: a request must fit at least one class.
- `resources.constraint`, validated against node-class features and rendered as `--constraint=a&b`.
- Account `pattern` entries (full-match regex, with `description` and optional `example`) and `accounts[].allowed_partitions`.
- Partition recommendation: `mem_gb_per_core`, `cost_weight`, and `recommend` partition fields. The report has a `recommendation` list, and there are billing and cheaper-partition notes.
- `qos_required` and `qos[].description`, `policies.allow_any_gpu_type`, and `commands.estimate` / `commands.account_check`.
- `tests/fixtures/example-hetero-profile.yaml` and `OptionalFeatureTests`.

### Fixed

- The rendered script header uses the skill name from `SKILL.md` instead of a hardcoded `hpc-batch-job`.


### Template changes before this copy (upstream Unreleased)

- `CUSTOMIZING.md`: step-by-step adoption guide for units (site facts, profile fields, unit tests, cluster and AI-tool verification, sign-off, submission policy, upgrades, rollback, troubleshooting).
- `tests/unit/` suite that runs a unit's own cases against its real `assets/site-profile.yaml`.
- `USING.md`: end-user guide for chatbots and coding harnesses with hosted and self-hosted models.
- `adapters/codex-install.md` and `adapters/other-coding-harnesses.md` (GitHub Copilot, Cursor, OpenCode, and an instruction-file fallback for tools without skill support).

### Changed

- `tests/run_tests.py` finds the skill directory automatically, so units can rename the skill.
- `SKILL.md` states that paths are relative to the skill directory, and says what to do when scripts cannot be run.
- Chatbot and Gemini CLI adapters cover self-hosted chat interfaces and `/skills` commands.

## [0.1.0] - 2026-09-29

### Added

- Generic Slurm skill template under `.agents/skills/hpc-batch-job/`.
- Site profile template with fail-closed `REPLACE_WITH_` placeholders.
- `validate_profile.py`, `validate_request.py`, and `render_slurm.py`.
- Request schema, Slurm reference, site policy template, customization checklist, and examples.
- Regression tests with a fake profile, 11 request cases, and expected rendered scripts.
- Adapters for chatbots, Claude Code, Gemini CLI, and self-hosted harnesses.
