# Claude Code adapter

Claude Code loads project skills from `.claude/skills/<name>/SKILL.md` and personal skills from `~/.claude/skills/<name>/SKILL.md`. The source of truth stays in `.agents/skills/roar-batch-job/`. Link it into place rather than maintaining a second copy.

## Project install (shared with collaborators)

```bash
mkdir -p .claude/skills
ln -s ../../.agents/skills/roar-batch-job .claude/skills/roar-batch-job
```

If your platform or Git settings do not handle symlinks, copy the directory during installation instead (`cp -a .agents/skills/roar-batch-job .claude/skills/`). Regenerate the copy on every release, and never edit it by hand.

## Personal install

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD/.agents/skills/roar-batch-job" ~/.claude/skills/roar-batch-job
```

## Use

```text
/roar-batch-job

Create a Slurm script for my GPU training command. Read the site profile first, identify missing resource information, and do not submit the job.
```

## Optional Claude-specific overlay

Claude Code supports extra frontmatter fields that other tools may reject. To keep the portable `SKILL.md` unchanged, apply them only to the installed copy (use `cp -a`, not a symlink, for this). For submission-capable workflows, require manual invocation:

```yaml
---
name: roar-batch-job
description: Create and validate Slurm batch scripts for the Roar cluster; use for scheduler requests and job debugging.
disable-model-invocation: true
---
```

## Gate submission outside the model

Add permission rules so that submission and cancellation always prompt, even if a user has granted broader Bash access. For example, in `.claude/settings.json`:

```json
{
  "permissions": {
    "allow": [
      "Bash(python3 .agents/skills/roar-batch-job/scripts/validate_request.py:*)",
      "Bash(python3 .agents/skills/roar-batch-job/scripts/render_slurm.py:*)"
    ],
    "ask": ["Bash(sbatch:*)", "Bash(scancel:*)"]
  }
}
```

`ask` rules take precedence over `allow` rules, so `sbatch --test-only` also prompts. That is the safe default. Check the current Claude Code permissions documentation before relying on any rule syntax.
