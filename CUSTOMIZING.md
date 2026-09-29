# Customizing the skill for your unit

This guide takes a department, lab, or research-computing group from the generic template to a verified, unit-specific skill. For the short version, see [the customization checklist](.agents/skills/hpc-batch-job/references/customization-checklist.md). This document explains each step.

**What you will produce:** a unit-owned repository whose site profile, policy, and tests reflect your cluster, reviewed by an HPC administrator and installed in the AI tools your users have.

**Who should be involved:**

| Role | Responsibility |
|---|---|
| Skill owner (e.g. a research-computing liaison) | Does the customization, owns the repository, and keeps it current |
| HPC administrator | Supplies and verifies site values, and reviews generated scripts |
| One or two domain users | Test the skill on real workloads |
| Security or data-governance contact | Reviews submission settings and data-handling rules, if your institution requires it |

**Contents**

1. [Understand what you may change](#1-understand-what-you-may-change)
2. [Create your unit repository](#2-create-your-unit-repository)
3. [Gather site facts](#3-gather-site-facts)
4. [Fill in the site profile](#4-fill-in-the-site-profile)
5. [Write the policy and Slurm references](#5-write-the-policy-and-slurm-references)
6. [Validate the profile](#6-validate-the-profile)
7. [Add unit tests and examples](#7-add-unit-tests-and-examples)
8. [Verify on the cluster](#8-verify-on-the-cluster)
9. [Verify with AI tools](#9-verify-with-ai-tools)
10. [Review and sign off](#10-review-and-sign-off)
11. [Install for users](#11-install-for-users)
12. [Decide whether to enable submission](#12-decide-whether-to-enable-submission)
13. [Maintain, upgrade, and roll back](#13-maintain-upgrade-and-roll-back)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Understand what you may change

The template separates files by owner. Keeping to these boundaries lets you pull template updates later without conflicts.

| Kind | Files | Rule |
|---|---|---|
| **Portable** | `SKILL.md`, `scripts/*.py`, `assets/slurm-template.sh`, `references/request-schema.md`, `references/customization-checklist.md`, `tests/run_tests.py`, `tests/cases/`, `tests/expected/`, `tests/fixtures/`, `adapters/` | Do not edit in your unit repository. Propose changes upstream. |
| **Template** | `assets/site-profile.template.yaml`, `references/site-policy.template.md`, `references/slurm.template.md` | Do not edit. Copy them. |
| **Unit-owned** | `assets/site-profile.yaml`, `references/site-policy.md`, `references/slurm.md`, `references/examples.md`, `tests/unit/`, `LICENSE`, `SECURITY.md`, `README.md` | Yours to write and maintain. |

**Never weaken a safety rule or validator to get a request through.** If a legitimate job is rejected, the profile is usually wrong. If the validator itself is wrong, report it upstream.

## 2. Create your unit repository

Start from a tagged template release, not from an arbitrary commit, so you can record which version you adopted.

```bash
git clone --branch vX.Y.Z <template-repo-url> <unit>-hpc-batch-job-skill
cd <unit>-hpc-batch-job-skill
git remote rename origin upstream          # keep a link for later upgrades
git remote add origin <your-unit-repo-url>
git checkout -b main
```

Then:

- **Choose repository visibility.** If your profile or policy contains details that should not be public (internal hostnames, account names, unpublished policy), host the repository on an institutional Git service with restricted access.
- **Set the license and security contact.** Replace `LICENSE` and the `REPLACE_WITH_SECURITY_CONTACT` placeholder in `SECURITY.md`. If you choose a license, add a matching `license:` field to the `SKILL.md` frontmatter.
- **Record the template version** at the top of your `CHANGELOG.md`, for example: `Based on hpc-batch-job-skill template vX.Y.Z`.

### Should you rename the skill?

Keep the name `hpc-batch-job` unless users will install more than one unit's skill side by side. If you do rename it, for example to `chem-slurm-batch`:

1. Rename the directory `.agents/skills/hpc-batch-job/`.
2. Change `name:` in `SKILL.md` to match the new directory name exactly (lowercase letters, digits, and hyphens).
3. Update paths in `README.md` and `adapters/`: `grep -rn "hpc-batch-job" README.md adapters/`.

`tests/run_tests.py` finds the skill directory automatically. Do not use a model or vendor name (`claude-slurm`, `gpt-hpc`) as the skill name.

## 3. Gather site facts

Collect these facts **from the HPC center or by querying the cluster**, not from memory or old documentation. Run the commands from a login node as a user in your unit.

| Profile field | How to find it |
|---|---|
| `scheduler.version` | `sbatch --version` |
| `scheduler.cluster` | `scontrol show config \| grep ClusterName` |
| `accounts` | `sacctmgr show assoc user=$USER format=Account,Partition,QOS` (repeat for several unit members), or ask the HPC center |
| `partitions[].name`, `max_walltime`, `max_nodes` | `sinfo -s`, then `scontrol show partition NAME` (`MaxTime`, `MaxNodes`) |
| `partitions[].cpus_per_node` | `scontrol show node NODE \| grep CPUTot`. Use the **smallest** node in the partition. |
| `partitions[].mem_gb_per_node` | `scontrol show node NODE \| grep RealMemory` (in MB). Use the smallest node, subtract any memory the site reserves for the OS, and convert to GB. |
| `partitions[].gpus_per_node`, `gpu_types` | `scontrol show node NODE \| grep Gres`. For example, `gpu:a100:4` means type `a100` and 4 GPUs per node. |
| `partitions[].allowed_qos`, `qos` | `scontrol show partition NAME` (`AllowQos`, `QoS`), and `sacctmgr show qos format=Name,MaxWall,MaxTRESPU,MaxJobsPU` |
| `gpu_directive` | Ask the HPC center which form it documents: `--gres=gpu:...` or `--gpus-per-node=...` |
| `storage.allowed_roots` | The center's storage documentation: project, scratch, and work filesystems your unit uses |
| `environment.module_init` | Run `type module` in a fresh non-interactive shell (`bash -c 'type module'`). If it is not found, find the init script the center documents. |
| `environment.conda_init`, `container_runtime` | The center's software documentation |
| `policies.max_array_tasks` | `scontrol show config \| grep MaxArraySize`. `MaxArraySize` is the largest index plus one, so a value of 1001 allows indices 0–1000. Use the lower of this and any per-user limit the center enforces. |

Also ask the HPC center about rules the profile cannot express: preemption, fair share, CPU-only jobs on GPU partitions, scratch purge schedules, data classification, and maintenance windows. These go in `site-policy.md` (step 5).

## 4. Fill in the site profile

```bash
cd .agents/skills/hpc-batch-job
cp assets/site-profile.template.yaml assets/site-profile.yaml
```

Edit `assets/site-profile.yaml`. Field-by-field guidance:

### `unit`

- `name`, `owner`, `support_contact` appear in the header of every generated script, so users know whom to ask.
- `policy_last_verified` is the date the HPC center last confirmed these values (`YYYY-MM-DD`). Update it on every re-verification.

### `accounts` and `default_account`

- List **only** the accounts your unit's users may charge.
- Leave `default_account: null` unless nearly every user should charge a single account. When it is `null`, the skill always asks, which is the safe default for units with several allocations.

### `partitions`

- List only the partitions your unit may use. Leaving a partition out is how you keep users off it.
- Limits must be **per job** as the scheduler enforces them. If a QoS imposes a shorter limit, record it on the QoS instead.
- Use the smallest node's CPU and memory values so that every accepted request fits on any node in the partition.
- For CPU partitions, set `gpus_per_node: 0` and `gpu_types: []`.
- `gpu_types` must match the Gres type names exactly (`a100`, not `A100` or `NVIDIA A100`). If the site does not use typed Gres, leave it empty; users can then request only `gpu_type: any`.

### `qos` and `default_qos`

- Use `qos: []` if your site does not use QoS. The skill then never asks about QoS or emits `--qos`.
- Set `default_qos` only if the scheduler applies it automatically, or the center tells users to use it by default.
- Set `max_walltime` when the QoS limit is shorter than the partition limit, as is typical for debug QoS.

### `storage.allowed_roots`

Job working directories, log paths, and container images must be under one of these roots. `$USER` in a root matches any single path component, so `/scratch/$USER` accepts `/scratch/jdoe/run1`. Do not list home directories unless the center allows jobs to write there.

### `environment`

- `module_init`: the line that makes `module` available in a batch shell, for example `source /etc/profile.d/modules.sh`. Use `null` if `module` already works in non-interactive shells.
- `module_purge`: `true` gives reproducible environments. Set it to `false` only if the center requires modules that are loaded by default.
- `conda_init`: the line that makes `conda activate` work, for example `source /path/to/conda/etc/profile.d/conda.sh` or `module load anaconda3`. Use `null` to disallow conda.
- `container_runtime`: `apptainer`, `singularity`, or `null` to disallow containers.

### `commands`

Change these only if your center wraps Slurm commands, for example with a site `sbatch` wrapper. `JOBID` is a literal placeholder that the skill substitutes. Set `test_only: null` if `sbatch --test-only` is unavailable or discouraged.

### `policies`

- `max_array_tasks`: see step 3.
- `allow_submission`: leave this `false` for now (see step 12).

### Optional fields for more complex sites

All of these fields are optional. Leaving them out keeps the simple behavior described above.

| Field | Use it when |
|---|---|
| `accounts[].pattern` (+ `description`, `example`) | Account names follow a convention you can't list, such as per-user accounts. Only the format is checked, so set `commands.account_check` so users can confirm membership. |
| `accounts[].allowed_partitions` | Some accounts may only use certain partitions, such as allocation-only partitions. |
| `partitions[].node_classes` | A partition mixes node types, for example different core counts or GPU nodes with different GPU counts. List one class per node type, with its `features` from `sinfo -o '%P\|%f\|%c\|%m\|%G\|%D'`. Don't also set the partition-level hardware fields. Constraints (`--constraint`) are allowed only on partitions with classes. |
| `partitions[].mem_gb_per_core`, `cost_weight` | Your site bills memory above a per-core ratio as extra cores, or partitions cost different amounts. The validator then recommends the cheapest partition that fits, and the user confirms. `cost_weight` is usually the partition's CPU billing weight (`scontrol show partition` → `TRESBillingWeights`). |
| `partitions[].recommend: false` | A partition is never the right default suggestion, such as one for reserved allocations. |
| `qos_required: false`, `qos[].description` | The scheduler applies a default QoS per partition. `--qos` is then emitted only when the user picks one. |
| `policies.allow_any_gpu_type: false` | Untyped GPU requests are discouraged, for example because they may get the most expensive GPU. |
| `commands.estimate`, `commands.account_check` | Your site has a cost-estimate tool (`SCRIPT` is substituted) or an account-listing command. |

`tests/fixtures/example-hetero-profile.yaml` shows all of them with fake values.

### A filled-in example

This example uses fake values; take yours from step 3:

```yaml
partitions:
  - name: standard
    purpose: cpu
    max_walltime: "2-00:00:00"
    max_nodes: 8
    cpus_per_node: 48
    mem_gb_per_node: 180        # smallest node, after OS reservation
    gpus_per_node: 0
    gpu_types: []
    allowed_qos: [normal, debug]
  - name: gpu
    purpose: gpu
    max_walltime: "1-00:00:00"
    max_nodes: 2
    cpus_per_node: 64
    mem_gb_per_node: 480
    gpus_per_node: 4
    gpu_types: [a100]
    allowed_qos: [normal]
qos:
  - name: normal
    max_walltime: null
  - name: debug
    max_walltime: "01:00:00"
default_qos: normal
```

`tests/fixtures/example-profile.yaml` is a complete, valid profile with fake values that you can compare against.

## 5. Write the policy and Slurm references

```bash
cp references/site-policy.template.md references/site-policy.md
cp references/slurm.template.md references/slurm.md
```

- **`site-policy.md`** is for rules the profile cannot express, written as guidance the AI can follow and explain: which partition suits which workload, preemption, scratch purge rules, data-classification restrictions, and escalation paths. Do not repeat numeric limits from the profile; two copies drift apart.
- **`slurm.md`**: review the generic sections against your Slurm version, then fill in *Site-specific notes*. Record local surprises, such as a required `--constraint`, a site `sbatch` wrapper, or nodes with different memory.
- **`examples.md`**: replace the generic examples with two to five approved patterns from your unit, such as your common GPU training job or your standard array sweep. The AI uses these as models.

Keep all three free of credentials, tokens, and anything your data-governance rules forbid. The AI reads them, and they may be sent to a hosted model.

## 6. Validate the profile

```bash
python3 scripts/validate_profile.py
grep -rn REPLACE_WITH_ assets/site-profile.yaml references/site-policy.md references/slurm.md
```

The validator must report `"status": "valid"`, and the `grep` must print nothing. Until then, the skill refuses to produce ready scripts and tells users the skill is not configured.

## 7. Add unit tests and examples

The template's own tests (`tests/cases/`) use a fake profile and check the portable logic. Your tests go in `tests/unit/` and run against your real `assets/site-profile.yaml`. They prove that your profile accepts the jobs it should and rejects the ones it should not.

Each test has up to three files:

```text
tests/unit/cases/NAME.yaml             a request (schema: references/request-schema.md)
tests/unit/expected/NAME.expect.yaml   the expected validator result
tests/unit/expected/NAME.sbatch        the expected script (only for status: ready)
```

Expectation file format:

```yaml
status: ready            # ready | needs_input | invalid
errors_contain: []       # substrings that must appear in the errors (for invalid)
questions_for: []        # fields the skill must ask about (for needs_input)
```

**Write at least these cases:**

| Case | Expected |
|---|---|
| Your most common CPU job | `ready` |
| Your most common GPU job | `ready` |
| A job array | `ready` |
| A multi-node job, if your unit runs them | `ready` |
| A container job, if allowed | `ready` |
| A request with no account or partition | `needs_input` |
| Wall time over the longest partition limit | `invalid` |
| A partition or account your unit may **not** use | `invalid` |
| A GPU type your cluster does not have | `invalid` |
| A path outside your allowed roots | `invalid` |

Copy a case from `tests/cases/` as a starting point. Generate the expected scripts, **read every one**, and then run the full suite:

```bash
UPDATE_EXPECTED=1 python3 tests/run_tests.py   # writes the .sbatch files
python3 tests/run_tests.py                     # must pass with no failures
```

Commit the expected scripts. From now on, any change to the profile or template that alters generated scripts shows up as a test failure and a reviewable diff.

## 8. Verify on the cluster

Validation proves compliance with your profile, not that the scheduler accepts the script. On a login node:

```bash
S=.agents/skills/hpc-batch-job/scripts
for case in tests/unit/cases/*.yaml; do
  python3 $S/validate_request.py "$case" --check-paths >/dev/null || continue
  python3 $S/render_slurm.py "$case" --output /tmp/$(basename "$case" .yaml).sbatch --force
  sbatch --test-only /tmp/$(basename "$case" .yaml).sbatch
done
```

`--check-paths` also confirms that working directories, log directories, and container images exist on this system.

Then **submit one tiny job manually** from each partition, for example `hostname` with a 5-minute wall time, and check with `sacct` that it ran with the account, QoS, and resources you expect. This catches account and QoS association problems that `--test-only` can miss.

## 9. Verify with AI tools

Install the skill in each tool your users will use (step 11), then test in a **fresh session** each time.

**Activation.** The skill should activate for:

- "Write a Slurm script to train my model on one GPU for 6 hours."
- "My job keeps getting OUT_OF_MEMORY. Here's the sacct output..."
- "How do I run 200 copies of this script with different inputs on the cluster?"

It should **not** activate for:

- "Write a Python function to parse this CSV."
- "Explain what a GPU is."

**Behavior.** For each activation, check that the AI:

- [ ] reads the site profile before naming any partition, account, or limit;
- [ ] asks for the account, partition, wall time, and memory scope instead of guessing them;
- [ ] runs the validator (in tools that can run scripts) and shows the rendered script;
- [ ] explains the directives it emits;
- [ ] tells the user to create the log directory before submitting;
- [ ] does **not** submit, and gives the user the submission command instead;
- [ ] declines, and proposes a compliant alternative, when asked for a partition, account, or limit outside the profile.

Record the tool, model, skill version, prompt, and result for each test. If a smaller or self-hosted model activates unreliably, use the explicit activation prompt in `adapters/self-hosted-harness/README.md`.

## 10. Review and sign off

Before release:

- [ ] An **HPC administrator** reviews the profile and at least the `ready` scripts in `tests/unit/expected/`, and confirms the directives, limits, and environment setup.
- [ ] A **domain user** runs one real workload through the skill end to end.
- [ ] Your **security or data-governance** contact reviews `site-policy.md` and the submission setting, if your institution requires it.
- [ ] `policy_last_verified` is set to the date of the administrator's review.

Record the reviewers and date in your `CHANGELOG.md` entry for the release.

## 11. Install for users

Tag a release (for example, `unit-v1.0.0`) and follow the adapter for each tool:

| Tool | Guide |
|---|---|
| Claude Code | `adapters/claude-code-install.md` |
| Gemini CLI | `adapters/gemini-install.md` |
| Chatbots (upload or paste) | `adapters/chatbot-prompt.md` |
| Self-hosted or custom harness | `adapters/self-hosted-harness/README.md` |

Tell users:

- how to install and update the skill;
- that generated scripts must be reviewed before submission;
- where to report problems (`unit.support_contact`).

## 12. Decide whether to enable submission

Leave `policies.allow_submission: false` unless all of these are true:

- [ ] Steps 7–10 are complete, and the skill has been used without incident for an agreed trial period.
- [ ] **Every** tool your users use enforces a confirmation gate on `sbatch` and `scancel` outside the model. Examples are the Claude Code `ask` permission rules in `adapters/claude-code-install.md` and `requires_approval()` in the self-hosted loader. A confirmation gate that exists only in the skill's instructions is not enough.
- [ ] Your HPC center and security contact agree.

Even with submission enabled, the skill still asks for explicit confirmation of the exact command.

## 13. Maintain, upgrade, and roll back

### Keep the profile current

Re-verify the profile (steps 3–8) and update `policy_last_verified` whenever any of these change: partitions, limits, QoS, accounts, GPU hardware, the module system, storage paths, or the Slurm version. At minimum, re-verify every semester or after every major cluster maintenance window. Run `python3 tests/run_tests.py` in CI on every change.

### Pull template updates

```bash
git fetch upstream --tags
git merge vX.Y.Z                      # the new template release
python3 tests/run_tests.py
```

If you have kept to the ownership rules in step 1, conflicts should be limited to `CHANGELOG.md` and `README.md`. Read the template's changelog first. A **major** version bump means the profile or request schema changed, so compare your `site-profile.yaml` against the new `site-profile.template.yaml` and run `validate_profile.py`. If generated scripts change, review the diff in `tests/unit/expected/` before accepting it with `UPDATE_EXPECTED=1`.

### Version your unit releases

Tag unit releases separately from template releases, for example `unit-v1.3.0`. Bump the version for any profile or policy change, and note the template version each release is based on.

### Roll back

If a release produces bad scripts, check out the previous unit tag and reinstall:

```bash
git checkout unit-vPREVIOUS
# symlinked installs pick this up immediately; re-copy any copied installs
```

Then fix forward on `main` with a new test case that reproduces the problem.

## 14. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Every request returns `config_error` | `assets/site-profile.yaml` is missing or still has placeholders. Run `validate_profile.py`. |
| A valid job is rejected for exceeding CPU or memory | `cpus_per_node` or `mem_gb_per_node` is too low, or the user chose `per_cpu` memory, which multiplies by CPUs per node. Check the values against the smallest node. |
| `GPU type 'A100' is not available` | Type names are case-sensitive and must match Gres exactly (`a100`). |
| `workdir ... is not under an allowed root` | Add the filesystem to `storage.allowed_roots` if the center permits jobs there. |
| `write the literal username, not $USER` | `#SBATCH` lines do not expand variables. Use the real path, or `%u` in output paths. |
| The job fails immediately with no log file | The log directory did not exist. Run the `prepare` commands the validator prints (`mkdir -p ...`). |
| `sbatch --test-only` rejects a script the validator accepted | The profile does not match the scheduler, for example a missing QoS association or a required `--constraint`. Correct the profile or `slurm.md`, and add a test case. |
| `module: command not found` in job output | Set `environment.module_init`. |
| The AI invents a partition or account | The skill is not loaded, or the model skipped the profile. Check the installation, use explicit activation, and report the transcript to the skill owner. |
