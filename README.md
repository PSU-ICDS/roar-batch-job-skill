# roar-batch-job-skill

An AI skill that turns a workload description into a validated, policy-compliant Slurm batch script for **Roar**, the Penn State ICDS cluster. It uses the Agent Skills `SKILL.md` convention, so the same files work in Claude Code, Codex, Gemini CLI, chatbots, and self-hosted harnesses.

The site profile was verified against the Roar scheduler on 2026-09-29 (Slurm 26.05.1, cluster `2e`). Support: icds@psu.edu.

| You are... | Read |
|---|---|
| A Roar user who wants to use the skill (chatbot or coding agent, hosted or self-hosted model) | [USING.md](USING.md) |
| Maintaining the skill | [CONTRIBUTING.md](CONTRIBUTING.md), [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md) |

## What the skill does

1. Collects a structured resource request and asks for missing values instead of inventing them.
2. Validates the request against Roar's site profile: accounts (`open`, credit accounts, reserved allocations), partitions (`basic`, `standard`, `himem`, `sla-prio`), node classes, QoS, GPU types, storage roots, and unsafe commands.
3. Recommends the cheapest partition that fits, using Roar's credit billing ratios, and lets the user choose.
4. Renders a Slurm script from a template, with deterministic logging.
5. Presents the script and a runbook, including `job_estimate` and `get_balance`. It never submits, cancels, or deletes without explicit confirmation, and submission is disabled.

## Layout

```text
.agents/skills/roar-batch-job/       the skill (install this directory)
├── SKILL.md                         instructions and portable frontmatter
├── references/
│   ├── site-policy.md               Roar rules the profile cannot express
│   ├── slurm.md                     Slurm directives, pitfalls, and Roar notes
│   ├── request-schema.md            structured request format
│   └── examples.md                  worked Roar examples
├── scripts/
│   ├── validate_profile.py          checks the site profile
│   ├── validate_request.py          checks a request against the profile
│   ├── render_slurm.py              renders a validated request
│   └── hpc_common.py                shared helpers
└── assets/
    ├── site-profile.yaml            Roar accounts, partitions, limits, and commands
    └── slurm-template.sh            script template
tests/                               validator cases (fake profile) and tests/unit/ (Roar profile)
tools/roar-facts.sh                  collects scheduler facts on a submit node to re-verify the profile
adapters/                            install notes: chatbots, Claude Code, Codex, Gemini CLI,
                                     Copilot/Cursor/OpenCode, self-hosted harness
```

## Requirements

- Python 3.6+ and PyYAML. On a Roar submit node both are already present (`python3` is 3.6.8 with PyYAML 3.12), so the validators run with no setup. For a newer interpreter, `module load python/3.12.12`.
- Bash, for syntax-checking rendered scripts in tests
- Slurm tools only on the cluster, for optional `sbatch --test-only` checks

The scripts make no network calls and never run scheduler commands.

## Try it

```bash
S=.agents/skills/roar-batch-job/scripts
python3 $S/validate_profile.py                                  # checks the Roar profile
python3 $S/validate_request.py tests/unit/cases/mig-inference.yaml   # ready
python3 $S/render_slurm.py tests/unit/cases/mig-inference.yaml       # prints a script
```

## Tests

```bash
python3 tests/run_tests.py
UPDATE_EXPECTED=1 python3 tests/run_tests.py   # after an intentional rendering change
```

Tests cover frontmatter portability, profile validation, request validation (ready, needs_input, and invalid cases), rendering against expected output, shell syntax, overwrite protection, and a check that the scripts cannot run commands or use the network. `tests/unit/` checks Roar-specific behavior against the real profile; `tests/cases/` checks validator behavior against a fixed fake profile so those cases do not change when Roar does.

## Re-verifying the profile

Re-run `bash tools/roar-facts.sh` on a submit node after maintenance windows and whenever partitions, limits, QoS, accounts, or GPU hardware change, then update `policy_last_verified` in `assets/site-profile.yaml` and `references/site-policy.md`. See [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md#collecting-cluster-facts).

## Compatibility

- **Scheduler:** Slurm only.
- **Submission:** disabled (`policies.allow_submission: false`). Users run `sbatch` themselves.
- **Adapters:** Claude Code is the tested tool. Adapters for OpenAI Codex, Gemini CLI, GitHub Copilot, Cursor, OpenCode, tools without skill support, chatbots, and self-hosted harnesses are included but not yet tested. See [USING.md](USING.md).

## Governance

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md). Licensed under Apache-2.0; see [LICENSE](LICENSE) and [NOTICE](NOTICE).
