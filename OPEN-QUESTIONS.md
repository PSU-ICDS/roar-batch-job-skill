# Open questions — Roar customization

Everything that still has to be confirmed before the `roar-batch-job` skill can be released. Each question says who can answer it, how, and where the answer goes. Template-level issues are tracked separately in [`review.md`](review.md).

**How to close items:**
- **F** items: run `bash tools/roar-facts.sh` on a submit node (see [Collecting cluster facts](#collecting-cluster-facts)) and share `roar-facts.txt`.
- **P** items: ask ICDS staff.
- **R** items: decide as the project owner.

When every item is closed, set `unit.policy_last_verified` in the profile and `site-policy.md`.

Status key: **open**, **assumed** (a provisional answer is in the draft; confirm it), **closed**.

## F — Cluster facts (answered by `tools/roar-facts.sh`)

| # | Question | Status | Draft assumption | Goes to |
|---|---|---|---|---|
| F1 | Slurm version and cluster name | open | — | `scheduler.version`, `scheduler.cluster`, `slurm.md` |
| F2 | `MaxTime` and `MaxNodes` for basic, standard, himem, and sla-prio | open | — | `partitions[].max_walltime`, `max_nodes` |
| F3 | `AllowQos` per partition. Can `debug`, `express`, and `preempt` run on every partition? | assumed | all four on every partition | `partitions[].allowed_qos` |
| F4 | QoS `MaxWall` and per-user limits (`MaxJobsPU`, `MaxTRESPU`) | assumed | normal/express 14 days, debug 4 hours, preempt 48 hours (user guide) | `qos[]`, `site-policy.md` |
| F5 | Real node classes: features, cores, `RealMemory`, `MemSpecLimit`, and GPUs per node | open | user guide hardware table | `partitions[].node_classes` |
| F6 | Hardware table vs. `sinfo` example: A40 memory (1024 vs. 500 GB), single-V100 memory (512 vs. 256 GB), and whether the Broadwell, Haswell, and Cascade Lake CPU nodes in the example still exist | open | table values in comments | `node_classes`; report doc fixes to ICDS (`review.md`) |
| F7 | Memory reserved for the OS per node (`MemSpecLimit`; the guide says "< 10 GB") | open | — | `node_classes[].mem_gb_per_node` |
| F8 | `TRESBillingWeights` per partition, as the relative cost per core | open | about basic 1 : standard 2 : himem 2.5–2.8 (from the guide's cost example) | `partitions[].cost_weight` |
| F9 | Allocation account type codes (the `<type>` in `<prefix>_<type>_<suffix>`) | open | — | allocation `pattern` in `accounts` |
| F10 | Account name characters: any uppercase, hyphens, or names that aren't three parts? | assumed | `[a-z0-9]` prefix and suffix | account `pattern`s |
| F11 | `MaxArraySize` and any per-user submit limit (`MaxSubmitPU`) | open | — | `policies.max_array_tasks` |
| F12 | Is `module` available in a batch shell without setup? | assumed | yes (`module_init: null`) | `environment.module_init` |
| F13 | The working one-line conda setup for batch jobs | open | `module load anaconda; eval "$(conda shell.bash hook)"` | `environment.conda_init` |
| F14 | Are `job_estimate`, `get_balance`, `seff`, and `apptainer` on the path of submit nodes? | assumed | yes | `commands`, `environment.container_runtime` |
| F15 | Are Python 3.9+ and PyYAML available on submit nodes, so users can run the validators? | open | — | `README.md`, `USING.md` |

## P — Policy questions for ICDS

| # | Question | Status | Draft assumption | Goes to |
|---|---|---|---|---|
| P1 | Can CPU-only jobs in `standard` be scheduled on GPU nodes? | **closed** (2026-09-29, project owner): yes; the skill does not steer them away | GPU node classes fit CPU-only requests | `site-policy.md` |
| P1a | Is a CPU-only job on a GPU node billed differently from one on a CPU node? If it is, the skill should warn users and offer a CPU-family `--constraint` | open | billed the same | `site-policy.md` |
| P2 | Is `basic` limited to single-node jobs by policy or only by guidance? | assumed | `max_nodes: 1` (single node, no Infiniband) | `partitions[basic].max_nodes` |
| P3 | Are MIG slices (`a100_1g`, `a100_3g`) available to credit accounts in `standard`? Which should the skill offer? | open | not offered | `node_classes`, GPU guidance |
| P4 | Special node groups in the `sinfo` example (`mri`, `nih`, `ma`, `v100s`, `t4`, `rtx_6000`): allocation-only? Should they appear under `sla-prio`? | open | excluded | `partitions[sla-prio].node_classes` |
| P5 | Credit accounts only in basic/standard/himem, and allocations only in `sla-prio`: is that strict both ways? | assumed | yes | `accounts[].allowed_partitions` |
| P6 | Can the free `open` account use `express` and `preempt`? | assumed | yes | `site-policy.md` |
| P7 | Relative GPU prices by type, so the skill can recommend the cheapest adequate GPU | open | recommend by GPU memory only | `site-policy.md`; template proposal B |
| P8 | Where are maintenance windows announced, and are jobs that overlap a window held? | open | — | `site-policy.md` → Maintenance |
| P9 | Data classification: which data levels are allowed on Roar Collab, and where should users with regulated data go? | open | general pointer to ICDS and the Office of Information Security | `site-policy.md` → Storage and data handling |
| P10 | May jobs write to `/storage/group/<group>` directly? Is home ever acceptable for job output? | assumed | group yes, home no | `storage.allowed_roots` |
| P11 | Does `job_estimate` accept scripts using `--chdir` and `%x`/`%j` output patterns as rendered by the skill? | open | yes | `commands.estimate` |
| P12 | The user guide recommends `--ntasks=N` for multithreaded jobs. The skill uses `--ntasks=1 --cpus-per-task=N`. Is ICDS content with this, and is billing the same? | assumed | same billing | `slurm.md` |

## R — Release decisions

| # | Question | Status | Notes |
|---|---|---|---|
| R1 | Penn State approval to release under Apache-2.0 in ICDS's name | open | Ask the Office of Technology Management. `LICENSE` and `NOTICE` are in place. |
| R2 | Repository visibility: `PSU-ICDS/roar-batch-job-skill` public, or a restricted Penn State service | open | The profile names partitions, paths, and account conventions. All are in the public user guide, but confirm. |
| R3 | Should `LICENSE` and `NOTICE` be copied into the skill folder, so zip and copy installs keep the attribution? | open | Needs a sync test if yes. |
| R4 | Reviewers for sign-off (CUSTOMIZING.md step 10): HPC administrator, domain user, security or data-governance contact | open | Record them in `CHANGELOG.md`. |
| R5 | Which AI tools to support and test first (Claude Code, Codex, Gemini CLI, Copilot, chatbots) | open | CUSTOMIZING.md step 9 |
| R6 | Keep `allow_submission: false` for the first release? | assumed | yes (strongly recommended) |
| R7 | Propose `review.md` changes upstream: who owns that, and to which template repository? | open | |

## Collecting cluster facts

```bash
ssh <userid>@submit.hpc.psu.edu
git clone git@github.com:PSU-ICDS/roar-batch-job-skill.git
cd roar-batch-job-skill
bash tools/roar-facts.sh                       # read-only; writes roar-facts.txt
bash tools/roar-facts.sh --probe-job open      # optional: also runs a 2-minute debug job on basic
```

`roar-facts.txt` is git-ignored. It reports account type codes and counts only, never account names. The "Your associations" section lists only your partitions and QoS. Review the file before sharing it.

The optional probe job (F12, F13, F14) checks the real batch-shell environment: `module`, conda setup, and `apptainer`. It costs a few seconds of `open` credits. It needs `/scratch/<userid>` to exist.
