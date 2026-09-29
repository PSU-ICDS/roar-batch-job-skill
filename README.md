# hpc-batch-job-skill (generic template)

A model-agnostic AI skill that turns a workload description into a validated, policy-compliant Slurm batch script. It uses the Agent Skills `SKILL.md` convention, so the same files work in Claude Code, Gemini CLI, chatbots, and self-hosted harnesses.

> **This is a generic template.** It contains no real accounts, partitions, paths, or policy. It refuses to mark any job as ready until your unit supplies and validates its own site profile. See **[CUSTOMIZING.md](CUSTOMIZING.md)** for step-by-step adoption instructions, or [the customization checklist](.agents/skills/hpc-batch-job/references/customization-checklist.md) for the short version.

The design follows [`hpc-batch-ai-skill-guide.md`](hpc-batch-ai-skill-guide.md).

| You are... | Read |
|---|---|
| A cluster user who wants to use the skill (chatbot or coding agent, hosted or self-hosted model) | [USING.md](USING.md) |
| Setting the skill up for your unit | [CUSTOMIZING.md](CUSTOMIZING.md) |
| Contributing to the template | [CONTRIBUTING.md](CONTRIBUTING.md) |

## What the skill does

1. Collects a structured resource request and asks for missing values instead of inventing them.
2. Validates the request against the unit's site profile: accounts, partitions, QoS, limits, GPU types, storage roots, and unsafe commands.
3. Renders a Slurm script from a template, with deterministic logging.
4. Presents the script and a runbook. It never submits, cancels, or deletes without explicit confirmation, and submission is disabled by default.

## Layout

```text
.agents/skills/hpc-batch-job/        canonical skill location (portable)
├── SKILL.md                         instructions and portable frontmatter
├── references/
│   ├── request-schema.md            structured request format
│   ├── site-policy.template.md      → copy to site-policy.md (unit-owned)
│   ├── slurm.template.md            → copy to slurm.md (unit-owned)
│   ├── customization-checklist.md   adoption steps
│   └── examples.md                  worked examples
├── scripts/
│   ├── validate_profile.py          checks the site profile
│   ├── validate_request.py          checks a request against the profile
│   ├── render_slurm.py              renders a validated request
│   └── hpc_common.py                shared helpers
└── assets/
    ├── site-profile.template.yaml   → copy to site-profile.yaml (unit-owned)
    └── slurm-template.sh            script template
tests/                               template cases (fake profile); tests/unit/ holds a unit's own cases
adapters/                            install notes: chatbots, Claude Code, Codex, Gemini CLI,
                                     Copilot/Cursor/OpenCode, self-hosted harness
```

## Requirements

- Python 3.6+ and PyYAML. On a Roar submit node both are already present (`python3` is 3.6.8 with PyYAML 3.12), so the validators run with no setup. For a newer interpreter, `module load python/3.12.12`.
- Bash, for syntax-checking rendered scripts in tests
- Slurm tools only on the cluster, for optional `sbatch --test-only` checks

The scripts make no network calls and never run scheduler commands.

## Quick start (for an adopting unit)

```bash
cd .agents/skills/hpc-batch-job
cp assets/site-profile.template.yaml assets/site-profile.yaml
cp references/site-policy.template.md references/site-policy.md
cp references/slurm.template.md references/slurm.md
# edit the three files with values verified by your HPC center, then:
python3 scripts/validate_profile.py
```

Then follow [CUSTOMIZING.md](CUSTOMIZING.md) to add unit tests, verify on the cluster and in your AI tools, get review, and install for users.

## Try it with the fake test profile

```bash
S=.agents/skills/hpc-batch-job/scripts
P=tests/fixtures/example-profile.yaml
python3 $S/validate_request.py tests/cases/missing-info.yaml --profile $P   # needs_input
python3 $S/validate_request.py tests/cases/invalid-policy.yaml --profile $P # invalid
python3 $S/render_slurm.py tests/cases/gpu-training.yaml --profile $P       # prints a script
```

## Tests

```bash
python3 tests/run_tests.py
UPDATE_EXPECTED=1 python3 tests/run_tests.py   # after an intentional rendering change
```

Tests cover frontmatter portability, profile validation, request validation (ready, needs_input, and invalid cases), rendering against expected output, shell syntax, overwrite protection, and a check that the scripts cannot run commands or use the network.

## Compatibility

- **Scheduler:** Slurm only in this release. The request schema and skill layout leave room to add PBS or LSF references later.
- **Submission:** intentionally disabled by default (`policies.allow_submission: false`).
- **Adapters:** Claude Code, OpenAI Codex, Gemini CLI, GitHub Copilot, Cursor, OpenCode, tools without skill support (instruction-file fallback), chatbots (upload or paste), and self-hosted models and harnesses. See [USING.md](USING.md).

## Governance

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CHANGELOG.md](CHANGELOG.md). Changes to validation rules, side-effecting commands, or safety behavior need review from the template owners.
