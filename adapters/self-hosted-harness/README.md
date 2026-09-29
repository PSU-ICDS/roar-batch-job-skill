# Self-hosted harness adapter

Self-hosted models (vLLM, TGI, Ollama, or an internal model gateway) do not discover skills by themselves. The harness that talks to the model must load the skill, expose tools, and enforce approvals. `loader.py` is a minimal reference for those pieces. It does not call a model.

## Lifecycle

1. **Discover:** `discover()` finds `SKILL.md` files under `.agents/skills/`.
2. **Present:** `catalog()` gives the model names and descriptions.
3. **Activate:** Let the model choose the skill, or, for smaller models, activate it explicitly for HPC requests.
4. **Load:** `build_context(skill, references)` returns `SKILL.md` plus only the references needed for this request (usually `references/slurm.md` and `assets/site-profile.yaml`).
5. **Expose narrow tools** instead of an unrestricted shell:

   ```text
   read_skill_file(path)                 -> loader.read_skill_file
   validate_request(request_yaml)        -> scripts/validate_request.py
   render_batch_script(request_yaml)     -> scripts/render_slurm.py
   request_submission_confirmation(cmd)  -> your UI
   submit_batch_job(cmd)                 -> disabled until approved
   ```

6. **Gate side effects:** Run every shell command through `requires_approval()`. Anything that submits, cancels, or deletes must wait for an explicit approval action from the user, not for the model's own claim that the user agreed.
7. **Audit:** Record the skill version (`metadata.skill_version`), model, prompt, tool calls, generated script, and approval state.

## Try it

```bash
python3 adapters/self-hosted-harness/loader.py list
python3 adapters/self-hosted-harness/loader.py context roar-batch-job --reference references/request-schema.md
python3 adapters/self-hosted-harness/loader.py check-command "sbatch --test-only job.sbatch"   # read-only
python3 adapters/self-hosted-harness/loader.py check-command "sbatch job.sbatch"               # requires approval
```

## Explicit activation prompt for smaller models

```text
Use the roar-batch-job skill for this request.
Load only the Slurm reference and the site profile.
Return a structured resource plan (references/request-schema.md) before writing a script.
Do not submit or cancel jobs.
```
