# Changelog

All notable changes to this template are recorded here. The skill version is `metadata.skill_version` in `SKILL.md` and follows semantic versioning:

- **MAJOR:** incompatible changes to the request schema, site profile schema, or output.
- **MINOR:** new schedulers, fields, or backward-compatible guidance.
- **PATCH:** clarifications and bug fixes.

> **Roar (ICDS) unit copy.** Based on hpc-batch-job-skill template commit `c50b455` (0.1.0 + Unreleased). Portable changes proposed upstream are listed in [`review.md`](review.md).

## [Unreleased]

### Roar customization

- Renamed the skill to `roar-batch-job`.
- Added the Roar site profile, site policy, and Slurm notes (draft; `policy_last_verified` stays a placeholder until ICDS verifies the scheduler values).
- Set the security contact to icds@psu.edu.
- Licensed under Apache-2.0, with a `NOTICE` file requiring acknowledgement of Penn State ICDS and disclaiming liability.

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
