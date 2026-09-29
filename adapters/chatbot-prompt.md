# Chatbot adapter

Most chatbots do not scan a repository for skills. Use one of these patterns. End-user instructions for specific chatbots, including self-hosted chat interfaces, are in [USING.md](../USING.md#4-chatbot-interfaces).

## Pattern A: upload a skill bundle

If the chatbot supports custom skills (for example, Claude's hosted products), zip the skill directory and upload it:

```bash
cd .agents/skills
zip -r roar-batch-job.zip roar-batch-job -x '*/__pycache__/*'
```

Upload only a customized copy. The generic template has no site profile, so it will refuse to produce ready scripts.

## Pattern B: paste an activation prompt

For chatbots without skill support, attach `SKILL.md`, `assets/site-profile.yaml`, and the reference that matches the request (usually `references/slurm.md`). Then paste:

```text
You are using the HPC batch-job skill in the attached files.
Before answering, read SKILL.md, the site profile, and only the scheduler reference relevant to this request.
Follow the skill's intake, validation, and confirmation rules.
Build the structured request first, keep unknown values null, and ask me for them.
You cannot run the validator here, so check every value against the site profile yourself and tell me the script has not been machine-validated.
Do not submit or cancel jobs unless I explicitly confirm the exact command.
If you cannot access the files, say so and ask me to provide the relevant contents.
```

Do not paste the whole site manual into every conversation. Attach only what this request needs.

## Self-hosted chat interfaces

For Open WebUI, LM Studio, AnythingLLM, and similar tools on top of Ollama, vLLM, or a model gateway, save a reusable assistant or preset. Put the contents of `SKILL.md`, `assets/site-profile.yaml`, and `references/request-schema.md` in its system prompt. Pasting is more reliable than document retrieval, which may return fragments. Use a context window of at least 16k tokens, and start conversations with explicit activation:

```text
Use the roar-batch-job skill for this request.
Return the structured resource plan (YAML) first, with unknown values as null, and ask me for them.
Use only accounts, partitions, QoS, and GPU types listed in the site profile.
Do not submit or cancel jobs.
```

## Pattern C: retrieval-backed chatbot

Store the skill's Markdown and YAML files in an approved document store, and retrieve `SKILL.md` plus the relevant references per request. Keep `scripts/` out of the retrieval corpus. Expose the validators as controlled tools instead (see `self-hosted-harness/README.md`).
