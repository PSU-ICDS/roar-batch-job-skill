# OpenAI Codex adapter

Codex (CLI and IDE extension) reads Agent Skills from `.agents/skills/`, which is this repository's canonical location, so no copy is needed. See [Build skills](https://developers.openai.com/codex/skills).

| Scope | Location |
|---|---|
| Repository | `.agents/skills/` in the current directory, its parents, and the repository root |
| Personal | `~/.agents/skills/` |
| Administrator | `/etc/codex/skills/` (system-wide, for shared machines such as login nodes) |

## Install

- **Working inside the skill repository:** nothing to do. Start `codex` from the repository.
- **Your own project:**
  ```bash
  mkdir -p .agents/skills
  ln -s /path/to/roar-batch-job-skill/.agents/skills/roar-batch-job .agents/skills/roar-batch-job
  ```
- **All your projects:**
  ```bash
  mkdir -p ~/.agents/skills
  ln -s /path/to/roar-batch-job-skill/.agents/skills/roar-batch-job ~/.agents/skills/roar-batch-job
  ```
- **Everyone on a shared system (administrators):** install a released copy under `/etc/codex/skills/roar-batch-job/`.

## Use

Codex can select the skill automatically from its description. To invoke it explicitly, mention it with `$roar-batch-job`, or pick it from the `/skills` menu:

```text
$roar-batch-job Write a Slurm script for `python train.py` on one GPU for 4 hours. Don't submit it.
```

## Optional: manual invocation only

Codex supports an optional `agents/openai.yaml` file inside the skill directory. To require explicit `$roar-batch-job` invocation, add it in your installed copy (not the portable source, to keep the core model-neutral):

```yaml
policy:
  allow_implicit_invocation: false
```

## Approvals

Keep Codex's approval settings so that it asks before running commands, and do not use modes that auto-approve all shell commands in directories where it could run `sbatch` or `scancel`. Approve `validate_request.py` and `render_slurm.py` freely. They make no network calls and never run scheduler commands.

## Self-hosted models

Codex can use other model providers, including local OpenAI-compatible servers. The skill works the same way. For small models, invoke it explicitly with `$roar-batch-job` and ask for the structured plan first.
