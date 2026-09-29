# Using the HPC batch-job skill

This guide is for **researchers and other cluster users**. It explains how to use the skill with popular hosted AI models (Claude, ChatGPT/Codex, Gemini, GitHub Copilot, and others) and with self-hosted models (Ollama, vLLM, LM Studio, and similar), in both **chatbot** interfaces and **coding harnesses** (terminal or editor agents that can read files and run commands).

If you maintain the skill for your unit, see [CUSTOMIZING.md](CUSTOMIZING.md) instead.

> Product menus and features change often. Tool-specific steps here were checked in September 2026. If a step no longer matches, follow the linked vendor documentation. The skill files themselves do not change between tools.

**Contents**

1. [Before you start](#1-before-you-start)
2. [Choose your setup](#2-choose-your-setup)
3. [Working with the skill (all setups)](#3-working-with-the-skill-all-setups)
4. [Chatbot interfaces](#4-chatbot-interfaces)
5. [Coding harnesses](#5-coding-harnesses)
6. [Self-hosted models](#6-self-hosted-models)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Before you start

- **Use your unit's customized copy.** The generic template contains no real accounts, partitions, or limits, and it will tell you it is not configured. Ask your unit's research-computing contact for the repository or ZIP file. The support contact appears in the header of every script the skill generates.
- **The skill writes and checks job scripts. It does not submit them.** Unless your unit has explicitly enabled submission, you run `sbatch` yourself after reviewing the script.
- **Check the data rules before using a hosted AI service.** Only use services your institution approves for your data's classification. Do not paste credentials, tokens, private keys, or restricted data into any AI tool. Job scripts and logs rarely need them.
- **The AI can be wrong.** The bundled validator checks the script against your unit's policy, and the scheduler has the final word. Review every script before submitting it.

## 2. Choose your setup

|  | **Hosted models** (Claude, GPT, Gemini, and others) | **Self-hosted models** (via Ollama, vLLM, LM Studio, etc.) |
|---|---|---|
| **Chatbot** (web or desktop chat) | [4.1 Chatbots with skill support](#41-chatbots-with-skill-support-claude) · [4.2 Chatbots without skill support](#42-chatbots-without-skill-support-chatgpt-gemini-copilot-and-others) · [4.3 Institutional chatbots](#43-institutional-chatbots) | [6.1 Self-hosted chatbots](#61-self-hosted-chatbots) |
| **Coding harness** (terminal or editor agent) | [5. Coding harnesses](#5-coding-harnesses) | [6.2 Self-hosted models in coding harnesses](#62-self-hosted-models-in-coding-harnesses) |

**Which should you pick?** A coding harness running on a cluster login node gives the best results. The AI can run the validator, check that your directories exist, and run `sbatch --test-only`. A chatbot works well for drafting and learning, but it cannot see your files or the cluster, so you run the checks yourself.

## 3. Working with the skill (all setups)

### Have this information ready

The skill asks for anything missing, but you get a better first answer if you include:

- the **command** you want to run and the **directory** to run it in;
- roughly **how long** it runs and **how much memory** it needs, if you know;
- **CPUs**, **GPUs** (count and type, if it matters), and the number of **nodes** or MPI ranks;
- your **account/allocation** and **partition**, if you know them;
- whether it is **one run** or **many similar runs** (a job array);
- how the **software environment** is set up: modules, a conda environment, or a container image.

It is fine to say "I don't know". The skill should ask, or suggest a small starting request, rather than guess.

### Example requests

```text
Write a Slurm script to run `python train.py --config base.yaml` in /project/mylab/resnet.
It needs one GPU, about 6 hours, and uses the "research" conda environment. Don't submit it.
```

```text
I need to run analyze.R on 250 input files in /scratch/jdoe/inputs, one file per job,
each about 20 minutes and 4 GB of memory. Set it up as a job array.
```

```text
My job 4821337 failed. Here is the sacct output and the last 30 lines of the .err file:
<paste>
What went wrong and what should I change?
```

### What to expect

1. **A resource plan.** The AI restates your request as a structured plan and lists its assumptions.
2. **Questions.** It asks for any required value it does not have, such as the account, partition, wall time, whether memory is per node or per CPU, or the GPU type. Answer them. The skill is designed never to guess these.
3. **Validation.** Where it can run scripts, the AI runs the validator. You may be asked to approve the command.
4. **The script and a runbook.** The runbook explains the resources, directives, and log locations, plus the commands to prepare, test, submit, monitor, and cancel.
5. **No submission.** You submit the job yourself, unless your unit has enabled submission, in which case the AI asks you to confirm the exact command first.

### Before you submit

- [ ] The account, partition, and wall time are what you intended.
- [ ] The memory and CPU requests are reasonable for your program. Oversized requests wait longer in the queue and use up your allocation.
- [ ] The working directory and log paths are correct, and the log directory exists (`mkdir -p logs`). Slurm does not create it.
- [ ] The command is exactly what you would run by hand.

On the cluster, check the script without submitting it, then submit and monitor it:

```bash
sbatch --test-only job.sbatch
sbatch job.sbatch
squeue -j JOBID
sacct -j JOBID --format=JobID,JobName,State,Elapsed,MaxRSS,ExitCode
```

### Checking a script yourself

If you used a chatbot, or want to double-check, run the validator from your unit's copy of the skill on the cluster. It uses the structured request (YAML) the AI produced:

```bash
S=path/to/roar-batch-job/scripts
python3 $S/validate_request.py request.yaml --check-paths
python3 $S/render_slurm.py request.yaml --output job.sbatch
```

The validator needs Python 3.6+ and PyYAML, both already installed on Roar submit nodes. `ready` means the request complies with your unit's policy. Anything else comes with the errors or questions to resolve.

## 4. Chatbot interfaces

Chatbots do not see your files or the cluster. They follow the skill's instructions, and you run the checks.

### 4.1 Chatbots with skill support (Claude)

Claude's web and desktop apps support uploaded skills. See [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

**One-time setup:**

1. Turn on **code execution and file creation** in Claude's settings. On Team and Enterprise plans, an organization owner may need to allow it.
2. Get your unit's skill ZIP file (`roar-batch-job.zip`). If your organization provisions skills centrally, it may already be in your skills list.
3. Upload it from the Skills section of Claude's settings (currently **Customize → Skills → + → Upload a skill**) and make sure it is toggled on.

**Use:** Ask naturally ("Write a Slurm job for…"), or name the skill ("Use the roar-batch-job skill to…"). Claude may run the bundled validator in its sandbox, but the sandbox cannot see your cluster. Run `sbatch --test-only`, and optionally `validate_request.py --check-paths`, yourself.

**Updating:** When your unit releases a new version, upload the new ZIP to replace the old one.

### 4.2 Chatbots without skill support (ChatGPT, Gemini, Copilot, and others)

For chatbots that cannot load a skill bundle, give the chatbot the skill files and an activation prompt.

**Files to provide** (from your unit's copy of `.agents/skills/roar-batch-job/`):

| File | Why |
|---|---|
| `SKILL.md` | The skill's instructions (always) |
| `assets/site-profile.yaml` | Your unit's accounts, partitions, and limits (always) |
| `references/request-schema.md` | The request format (always) |
| `references/slurm.md` | Slurm details and pitfalls (for writing or debugging scripts) |
| `references/site-policy.md` | Local rules (when choosing partitions or storage) |
| `references/examples.md` | Approved patterns (optional) |

**Set it up once, if you can.** Many chatbots let you save instructions and files for reuse: for example, projects with instructions and files in ChatGPT and Claude, Gems in Gemini, or custom assistants in institutional tools. Add the files above as project or assistant files, and paste the activation prompt below as the instructions. Every conversation in that project then uses the skill.

**Otherwise, per conversation:** attach the files and paste the prompt as your first message.

**Activation prompt** (also in [`adapters/chatbot-prompt.md`](adapters/chatbot-prompt.md)):

```text
You are using the HPC batch-job skill in the attached files.
Before answering, read SKILL.md, the site profile, and only the scheduler reference relevant to this request.
Follow the skill's intake, validation, and confirmation rules.
Build the structured request first, keep unknown values null, and ask me for them.
You cannot run the validator here, so check every value against the site profile yourself and tell me the script has not been machine-validated.
Do not submit or cancel jobs unless I explicitly confirm the exact command.
If you cannot access the files, say so and ask me to provide the relevant contents.
```

**Then:** ask the chatbot for the final structured request as YAML along with the script. Save it as `request.yaml` and validate it on the cluster ([Checking a script yourself](#checking-a-script-yourself)). Chatbots that can run code in a sandbox (for example, ChatGPT or Gemini with code execution) may also be able to run the validator on the attached scripts if you attach them. Even so, nothing in a chatbot sandbox can check paths on your cluster.

### 4.3 Institutional chatbots

Your institution may run a chatbot that already includes the skill, for example through a document store or a pre-configured assistant. In that case, just ask your question. To confirm the skill is in use, check that the answer uses your unit's partitions and asks for missing values rather than inventing them. If it suggests a partition or account that is not in your unit's profile, report it to the chatbot's administrators.

## 5. Coding harnesses

A coding harness (Claude Code, Codex, Gemini CLI, GitHub Copilot agent mode, Cursor, OpenCode, and others) can read the skill's files and run its validator and renderer itself. All of the tools below support the Agent Skills `SKILL.md` format and read skills from standard directories.

### 5.1 Get the skill

Pick one:

- **Work inside your unit's skill repository.** Clone it, `cd` into it, and start your tool there. The skill is in `.agents/skills/roar-batch-job/`, which most tools read automatically.
- **Add it to your own project.** Link the skill into your project's `.agents/skills/` (or the tool's own directory; see the table):
  ```bash
  mkdir -p .agents/skills
  ln -s /path/to/unit-skill-repo/.agents/skills/roar-batch-job .agents/skills/roar-batch-job
  ```
- **Install it for all your projects.** Link it into your personal skills directory (see the table):
  ```bash
  mkdir -p ~/.agents/skills
  ln -s /path/to/unit-skill-repo/.agents/skills/roar-batch-job ~/.agents/skills/roar-batch-job
  ```

Symlinks keep you on your unit's current version. Run `git pull` in the skill repository to update.

### 5.2 Tool reference

| Tool | Project directory | Personal directory | Invoke explicitly | Docs |
|---|---|---|---|---|
| **Claude Code** | `.claude/skills/` | `~/.claude/skills/` | `/roar-batch-job` | [adapters/claude-code-install.md](adapters/claude-code-install.md) |
| **OpenAI Codex** (CLI, IDE) | `.agents/skills/` | `~/.agents/skills/` | `$roar-batch-job`, or pick from `/skills` | [adapters/codex-install.md](adapters/codex-install.md) |
| **Gemini CLI** | `.agents/skills/` or `.gemini/skills/` | `~/.agents/skills/` or `~/.gemini/skills/` | Ask for it by name; approve the activation prompt. `/skills list` shows loaded skills. | [adapters/gemini-install.md](adapters/gemini-install.md) |
| **GitHub Copilot** (VS Code, Copilot CLI) | `.agents/skills/`, `.github/skills/`, or `.claude/skills/` | `~/.agents/skills/` or `~/.copilot/skills/` | `/roar-batch-job` in chat | [adapters/other-coding-harnesses.md](adapters/other-coding-harnesses.md) |
| **Cursor** | `.agents/skills/` or `.cursor/skills/` | `~/.agents/skills/` or `~/.cursor/skills/` | Ask for it by name | [adapters/other-coding-harnesses.md](adapters/other-coding-harnesses.md) |
| **OpenCode** | `.agents/skills/`, `.opencode/skills/`, or `.claude/skills/` | `~/.agents/skills/` or `~/.config/opencode/skills/` | Ask for it by name | [adapters/other-coding-harnesses.md](adapters/other-coding-harnesses.md) |
| **Tools without skill support** (e.g. Aider, older versions) | Instruction file (`AGENTS.md`, rules file) | — | Ask for it by name | [adapters/other-coding-harnesses.md](adapters/other-coding-harnesses.md#tools-without-skill-support) |

Claude Code documents `.claude/skills/` as its skill directory. If your version does not find the skill in `.agents/skills/`, link it into `.claude/skills/` as well.

Most tools pick the skill automatically when your request matches its description. If the tool does not pick it up, invoke it explicitly or say "Use the roar-batch-job skill."

### 5.3 Where to run the harness

| Where | What works | Notes |
|---|---|---|
| **Cluster login node** (recommended, if your site allows it) | Everything: validation, `--check-paths`, `sbatch --test-only` | Some centers restrict what may run on login nodes. Check your site policy. The harness itself is lightweight, but never let it run your actual workload on a login node. |
| **Your laptop or workstation** | Planning, validation, and rendering | Paths cannot be checked. Copy the script to the cluster and run `sbatch --test-only` there. |
| **A remote development session on the cluster** (e.g. VS Code Remote-SSH) | Same as a login node | Subject to the same site policy. |

The validator needs Python 3.6+ and PyYAML. On a Roar submit node the system `python3` (3.6.8) and its PyYAML are enough, so nothing needs installing. If you prefer a newer interpreter, run `module load python/3.12.12` first.

### 5.4 Permissions: keep yourself in the loop

- **Approve** the skill's own scripts (`validate_request.py`, `render_slurm.py`) when asked. They make no network calls and never run scheduler commands.
- **Always read** any prompt to run `sbatch`, `scancel`, `rm`, or to overwrite files. Approve submission only for a script you have reviewed.
- **Do not** use modes that auto-approve every shell command (sometimes called "auto", "full-auto", or "yolo" modes) in a directory where the AI could submit jobs.
- Your unit may supply permission settings that make `sbatch` and `scancel` always ask first. See your tool's adapter page.

### 5.5 Example session

```text
> /roar-batch-job  (or $roar-batch-job, or "use the roar-batch-job skill")
  Create a job for `python sweep.py --index N` for N = 0..199 in /scratch/jdoe/sweep.
  Each run takes about 15 minutes on 2 CPUs with 4 GB of memory. Don't submit.

AI: Plan: array 0-199, 1 task, 2 CPUs, 4 GB per node, 00:30:00 (15 min plus margin)...
    I need: which account (lab-a or lab-b)? Should I limit concurrent tasks?
> lab-a, at most 50 at a time
AI: [runs validate_request.py → ready] [runs render_slurm.py → sweep.sbatch]
    Before submitting: mkdir -p /scratch/jdoe/sweep/logs
    Test: sbatch --test-only sweep.sbatch   Submit: sbatch sweep.sbatch
```

## 6. Self-hosted models

Self-hosted models (served with Ollama, vLLM, LM Studio, llama.cpp, TGI, or an institutional model gateway) do not discover skills by themselves. The interface you use, whether a chat UI or a coding harness, has to load the skill. The model server only generates text.

**Choosing a model:**

- **Context window:** the core skill files are about 5,000 tokens. Use a context window of at least 16k tokens for chat and 32k or more for coding harnesses. Many local servers default to a smaller context, so raise it explicitly (for example, the context-length setting in Ollama or `--max-model-len` in vLLM).
- **Instruction following:** larger, instruction-tuned models follow the skill's ask-don't-guess rules much more reliably. Small models tend to invent partitions or accounts, so validate everything.
- **Tool calling:** coding harnesses need a model that supports tool or function calling.

### 6.1 Self-hosted chatbots

For Open WebUI, LM Studio, AnythingLLM, and similar chat interfaces:

1. **Create a reusable assistant.** Most of these tools support a saved system prompt, model preset, or workspace. Paste the contents of `SKILL.md`, then `assets/site-profile.yaml`, then `references/request-schema.md` into its system prompt. Alternatively, add them as workspace documents, but pasting is more reliable because document retrieval may return only fragments.
2. **Attach `references/slurm.md`** in conversations where you write or debug scripts.
3. **Start each conversation with explicit activation.** Smaller models need it:
   ```text
   Use the roar-batch-job skill for this request.
   Return the structured resource plan (YAML) first, with unknown values as null, and ask me for them.
   Use only accounts, partitions, QoS, and GPU types listed in the site profile.
   Do not submit or cancel jobs.
   ```
4. **Validate on the cluster** with the YAML the model produces ([Checking a script yourself](#checking-a-script-yourself)). With self-hosted chat models, this step is essential, not optional.

### 6.2 Self-hosted models in coding harnesses

Several harnesses can use a local or institutional model through an OpenAI-compatible endpoint, which Ollama, vLLM, LM Studio, and most gateways provide. OpenCode, Codex, Continue, and Aider are examples. Configure the harness's provider to point at your model server (see the harness's documentation), then install the skill as in [5.1](#51-get-the-skill).

- If the harness supports Agent Skills (see the table in [5.2](#52-tool-reference)), the skill loads just as it does with hosted models.
- If it does not, use the instruction-file approach in [adapters/other-coding-harnesses.md](adapters/other-coding-harnesses.md#tools-without-skill-support), or pass the files directly (for example, `aider --read .agents/skills/roar-batch-job/SKILL.md --read .agents/skills/roar-batch-job/assets/site-profile.yaml`).
- Activate the skill explicitly, and ask for the structured plan before the script.
- Keep command approval on. Local models are more likely to propose wrong commands.

**Building your own harness?** If your group is wiring a model into its own tool, [adapters/self-hosted-harness/README.md](adapters/self-hosted-harness/README.md) and `loader.py` show how to discover and load the skill, expose the validators as narrow tools, and require approval before submission.

## 7. Troubleshooting

| Problem | What to do |
|---|---|
| The AI says the skill is not configured, or the validator reports `config_error` | You have the generic template, or your unit's profile is incomplete. Get your unit's customized copy (see [1](#1-before-you-start)). |
| The skill does not activate | Invoke it explicitly (see [5.2](#52-tool-reference)). Check that it is installed: `SKILL.md` must be in a folder named `roar-batch-job` directly under a skills directory. Restart or reload your tool. |
| The AI suggests a partition, account, or GPU type that is not in your unit's profile | The skill or profile was not loaded, or the model ignored it. Point it at `assets/site-profile.yaml` and ask it to use only listed values. Always validate. |
| The AI asks many questions | This is intended: it will not guess resources. Include more detail up front (see [3](#have-this-information-ready)). |
| `ModuleNotFoundError: No module named 'yaml'` | You are probably in a conda environment or a loaded Python module without PyYAML. Run `module purge` to fall back to the system `python3`, or `python3 -m pip install --user pyyaml`. |
| The validator says `write the literal username, not $USER` | Slurm does not expand variables in `#SBATCH` lines. Use the real path, such as `/scratch/jdoe/...`. |
| The job fails immediately with no log file | The log directory did not exist. Run `mkdir -p` for it (the runbook lists the command) and resubmit. |
| `sbatch --test-only` rejects a script the validator accepted | Your unit's profile may be out of date. Report it to the support contact in the script header. |
| The job ran out of memory or time | Paste the `sacct` output (`State`, `MaxRSS`, `Elapsed`) and the end of the `.err` file into the conversation, and ask the skill to diagnose it. |

For problems with the skill itself, contact your unit's support contact listed in the generated script header.

## Sources

- Claude: [Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude)
- OpenAI Codex: [Build skills](https://developers.openai.com/codex/skills)
- Gemini CLI: [Agent Skills](https://geminicli.com/docs/cli/skills/)
- GitHub Copilot: [About agent skills](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills), [Use Agent Skills in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-skills)
- Cursor: [Agent Skills](https://cursor.com/docs/skills)
- OpenCode: [Agent Skills](https://opencode.ai/docs/skills/)
