# Gemini CLI adapter

Gemini CLI discovers skills in `.gemini/skills/` and in the interoperable `.agents/skills/` alias. Because this repository keeps the skill in `.agents/skills/roar-batch-job/`, no copy is needed when Gemini CLI runs from the repository root.

To use the skill from another project, link it into that project or into your user skills directory:

```bash
mkdir -p ~/.gemini/skills
ln -s "$PWD/.agents/skills/roar-batch-job" ~/.gemini/skills/roar-batch-job
```

Run `/skills list` in a Gemini CLI session to check that the skill is listed (`/skills reload` picks up newly added skills). Gemini asks for your permission each time it activates a skill. Then test activation with a prompt such as:

```text
Write a Slurm script to run `python train.py` on one GPU. Don't submit it.
```

The skill should ask for missing values (account, partition, wall time, memory scope, GPU type) instead of inventing them. Configure Gemini CLI's tool-approval settings so that `sbatch` and `scancel` always require confirmation.
