# Contributing

## Where changes belong

- **Portable files** (`SKILL.md`, `scripts/`, `assets/slurm-template.sh`, `references/request-schema.md`, `references/customization-checklist.md`, `tests/`, `adapters/`): change them in this template repository.
- **Unit-owned files** (`assets/site-profile.yaml`, `references/site-policy.md`, `references/slurm.md`): these belong in each unit's fork. Never commit real site values to the template.

## Requirements for a pull request

1. `python3 tests/run_tests.py` passes.
2. New validation rules include both a positive and a negative case in `tests/cases/`.
3. Rendering changes update `tests/expected/` (`UPDATE_EXPECTED=1 python3 tests/run_tests.py`), and the diff is reviewed.
4. Test data uses obviously fake values (`example-*`, `*.invalid`, `/example/...`).
5. `CHANGELOG.md` is updated under `[Unreleased]`.

## Changes that need owner review

- Validation rules and resource-limit checks
- Anything that runs, suggests, or gates `sbatch`, `scancel`, deletion, or overwriting
- Security behavior (command and secret screening, path restrictions)
- Scheduler compatibility claims
- The request or profile schemas (bump `schema_version` for incompatible changes)

Scripts must stay free of network calls and must never execute scheduler commands. The safety tests enforce this.
