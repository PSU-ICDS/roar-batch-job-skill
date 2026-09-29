# Contributing

## Where changes belong

- **Roar facts** (`assets/site-profile.yaml`, `references/site-policy.md`, the Roar notes in `references/slurm.md`, `references/examples.md`): take values from the scheduler, not the user guide. Re-run `bash tools/roar-facts.sh` on a submit node, record the source in a comment, and update `policy_last_verified` in both the profile and `site-policy.md`. Where the scheduler and the user guide disagree, the scheduler wins; note the conflict and report it to ICDS.
- **Validator, renderer, and `SKILL.md` behavior** (`scripts/`, `assets/slurm-template.sh`, `references/request-schema.md`): these came from the generic hpc-batch-job template. Record changes that other sites could use in [`review.md`](review.md) so they can be proposed upstream.

## Requirements for a pull request

1. `python3 tests/run_tests.py` passes on a Roar submit node.
2. Roar-specific behavior has a case in `tests/unit/cases/` with its expectation in `tests/unit/expected/`.
3. New validation rules include both a positive and a negative case, in `tests/unit/` or, for behavior that does not depend on Roar's values, in `tests/cases/`.
4. Rendering changes update the expected scripts (`UPDATE_EXPECTED=1 python3 tests/run_tests.py`), and the diff is reviewed.
5. Test data never contains real user IDs or account names. Use placeholders such as `abc123`, `exampleuser`, or `example_sc_default`. Data in `tests/cases/` and `tests/fixtures/` stays obviously fake (`example-*`, `*.invalid`, `/example/...`).
6. `CHANGELOG.md` is updated under `[Unreleased]`.

## Changes that need owner review

- Validation rules and resource-limit checks
- Anything that runs, suggests, or gates `sbatch`, `scancel`, deletion, or overwriting
- Security behavior (command and secret screening, path restrictions)
- Enabling `policies.allow_submission`
- The request or profile schemas (bump `schema_version` for incompatible changes)

Scripts must stay free of network calls and must never execute scheduler commands. The safety tests enforce this.

## Python version

The scripts and the test suite must run on **Python 3.6**, because that is the stock `python3` on Roar submit nodes and users should not have to load a module before validating a request. In practice that rules out `date.fromisoformat`, the `subprocess.run` kwargs `capture_output` and `text`, walrus assignments, and dataclasses. f-strings are fine.
