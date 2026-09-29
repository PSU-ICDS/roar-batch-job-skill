# Other coding harnesses

These tools support the Agent Skills `SKILL.md` format and read `.agents/skills/`, so this repository's canonical layout works without copies. Paths were checked in September 2026. Confirm them against each tool's documentation.

## GitHub Copilot (VS Code agent mode, Copilot CLI, cloud agent)

- **Project:** `.agents/skills/`, `.github/skills/`, or `.claude/skills/`
- **Personal:** `~/.agents/skills/` or `~/.copilot/skills/`
- **Invoke:** type `/` in chat and choose `roar-batch-job`, or ask naturally.
- **Manual-only:** Copilot honors `disable-model-invocation: true` in the frontmatter. Add it to an installed copy, not the portable source.
- **Docs:** [About agent skills](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills), [Use Agent Skills in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-skills)

## Cursor

- **Project:** `.agents/skills/` or `.cursor/skills/`
- **Personal:** `~/.agents/skills/` or `~/.cursor/skills/`
- **Invoke:** the agent selects the skill from its description, or ask for it by name.
- **Docs:** [Agent Skills](https://cursor.com/docs/skills)

## OpenCode

- **Project:** `.agents/skills/`, `.opencode/skills/`, or `.claude/skills/`
- **Personal:** `~/.agents/skills/`, `~/.config/opencode/skills/`, or `~/.claude/skills/`
- **Invoke:** the agent loads the skill through its skill tool, or ask for it by name.
- **Models:** works with hosted providers and local models (for example, through Ollama).
- **Docs:** [Agent Skills](https://opencode.ai/docs/skills/)

## Install (any of the above)

```bash
# project
mkdir -p .agents/skills
ln -s /path/to/roar-batch-job-skill/.agents/skills/roar-batch-job .agents/skills/roar-batch-job
# personal
mkdir -p ~/.agents/skills
ln -s /path/to/roar-batch-job-skill/.agents/skills/roar-batch-job ~/.agents/skills/roar-batch-job
```

## Tools without skill support

For harnesses that do not load `SKILL.md` automatically (for example, Aider, or older versions of the tools above), point the agent at the skill from the instruction file the tool reads: `AGENTS.md`, `CONVENTIONS.md`, a rules file, or a system-prompt setting. Add:

```markdown
## Roar batch jobs

For any request to write, validate, submit, monitor, or debug a Roar batch job,
read and follow `.agents/skills/roar-batch-job/SKILL.md` before answering.
Resolve paths in that file relative to `.agents/skills/roar-batch-job/`.
Read `assets/site-profile.yaml` there before choosing any account, partition, QoS, GPU type, or limit.
Never run `sbatch`, `scancel`, or delete files without my explicit confirmation of the exact command.
```

Alternatively, load the files directly for a session. For example, with Aider:

```bash
aider --read .agents/skills/roar-batch-job/SKILL.md \
      --read .agents/skills/roar-batch-job/assets/site-profile.yaml \
      --read .agents/skills/roar-batch-job/references/request-schema.md
```

## Approvals (all tools)

Keep command approval on. Approve the skill's `validate_request.py` and `render_slurm.py` freely, since they make no network calls and never run scheduler commands. Review every `sbatch`, `scancel`, `rm`, or overwrite prompt. Where the tool supports permission rules, configure `sbatch` and `scancel` to always ask.
