# Changelog

All notable changes to this template are recorded here. The skill version is `metadata.skill_version` in `SKILL.md` and follows semantic versioning:

- **MAJOR:** incompatible changes to the request schema, site profile schema, or output.
- **MINOR:** new schedulers, fields, or backward-compatible guidance.
- **PATCH:** clarifications and bug fixes.

## [Unreleased]

### Added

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
