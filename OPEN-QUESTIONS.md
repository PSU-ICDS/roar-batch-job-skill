# Open questions — Roar customization

Everything that still has to be confirmed before the `roar-batch-job` skill can be released. Each question says who can answer it, how, and where the answer goes. Template-level issues are tracked separately in [`review.md`](review.md).

**How to close items:**
- **F** items: run `bash tools/roar-facts.sh` on a submit node (see [Collecting cluster facts](#collecting-cluster-facts)) and share `roar-facts.txt`.
- **P** items: ask ICDS staff.
- **R** items: decide as the project owner.

When every item is closed, set `unit.policy_last_verified` in the profile and `site-policy.md`.

Status key: **open**, **assumed** (a provisional answer is in the draft; confirm it), **closed**.

> **2026-09-29 fact-collection run.** `tools/roar-facts.sh --probe-job open` was run on `submit01`. It closed every **F** item and all but one **P** item. The scheduler contradicted the user guide in several places; those are recorded below and should be reported to ICDS. Remaining work is the **R** release decisions plus P10 and P13.

## F — Cluster facts (answered by `tools/roar-facts.sh`)

| # | Question | Status | Answer | Went to |
|---|---|---|---|---|
| F1 | Slurm version and cluster name | **closed** | Slurm `26.05.1`, `ClusterName=2e` | `scheduler.version`, `scheduler.cluster`, `slurm.md` |
| F2 | `MaxTime` and `MaxNodes` for basic, standard, himem, and sla-prio | **closed** | `MaxTime=14-00:00:00` on basic/standard/himem, `UNLIMITED` on sla-prio; `DefaultTime=1-00:00:00` everywhere. **`MaxNodes=UNLIMITED` on all four** — no partition caps node count | `partitions[].max_walltime`, `max_nodes` |
| F3 | `AllowQos` per partition. Can `debug`, `express`, and `preempt` run on every partition? | **closed** | **No.** basic/standard/himem allow `normal,debug,express,preempt`; **sla-prio allows only `normal,reserved`**. The draft assumption was wrong. Per the project owner the skill goes further and sends **no `--qos` at all** on sla-prio, so the profile records `allowed_qos: []` there | `partitions[].allowed_qos` |
| F4 | QoS `MaxWall` and per-user limits (`MaxJobsPU`, `MaxTRESPU`) | **closed** | `debug` 4 h, `MaxTRES cpu=64,mem=512G,node=2`, `MaxJobsPU=1`, `MaxSubmitPU=1`, `DenyOnLimit`; `preempt` 48 h, `UsageFactor 0.8`; `express` no MaxWall, `UsageFactor 2.0`; `normal` and `reserved` no limits of their own | `qos[]`, `site-policy.md` |
| F5 | Real node classes: features, cores, `RealMemory`, `MemSpecLimit`, and GPUs per node | **closed** | 13 classes recorded in the profile, each with its real Slurm features | `partitions[].node_classes` |
| F6 | Hardware table vs. `sinfo` example: A40 memory (1024 vs. 500 GB), single-V100 memory (512 vs. 256 GB), and whether the Broadwell, Haswell, and Cascade Lake CPU nodes in the example still exist | **closed** | **The user guide is wrong twice.** A40 nodes have `RealMemory=505000` (493 GB), not 1024 GB. Single-V100 (haswell) nodes have `RealMemory=247000` (241 GB), not 512 GB. Broadwell (p100), Haswell (v100) and Cascade Lake nodes all still exist; there are also 4 CPU-only Cascade Lake nodes the profile had missed. **Report both memory errors to ICDS** | `node_classes`; doc fixes still to be reported ([below](#issues-found-in-the-roar-user-guide)) |
| F7 | Memory reserved for the OS per node (`MemSpecLimit`; the guide says "< 10 GB") | **closed** | **No node sets `MemSpecLimit`.** `RealMemory` is already net of the OS reservation, so nothing is subtracted from it | `node_classes[].mem_gb_per_node` |
| F8 | `TRESBillingWeights` per partition, as the relative cost per core | **closed** | basic `CPU=71.76,Mem=17.94G`; standard `CPU=144.44,Mem=18.05G`; himem `CPU=197.88,Mem=9.89G`; sla-prio all zero. Relative per core: **basic 1.00, standard 2.01, himem 2.76**. The weights also confirm the 4 / 8 / 20 GB-per-core ratios exactly | `partitions[].cost_weight` |
| F9 | Allocation account type codes (the `<type>` in `<prefix>_<type>_<suffix>`) | **closed** | Codes in use: `bc`, `sc`, `hc`, `sp`, `a100`, `a1001g`, `a1003g`, `p100`, `gh200`, `reserved`. Credit-side codes: `cr` (319), `crch` (205), `credits` (3) | allocation `pattern` in `accounts` |
| F10 | Account name characters: any uppercase, hyphens, or names that aren't three parts? | **closed** | No uppercase and no hyphens — 0 of 674 names have a character outside `[a-z0-9_]`. 647 names are three parts; the 9 one-part and 18 two-part names are system or group accounts (`open`, `mgc_mri`, `mgc_nih`, `reserved_allocation`), not user-chargeable, so the patterns do not need to match them | account `pattern`s |
| F11 | `MaxArraySize` and any per-user submit limit (`MaxSubmitPU`) | **closed** | `MaxArraySize=5001` (indices 0-5000), `MaxJobCount=100000`. `MaxSubmitPU` is set only on the `debug` QoS (1) | `policies.max_array_tasks` |
| F12 | Is `module` available in a batch shell without setup? | **closed** | Yes, verified inside a real batch job: `BASH_ENV=/usr/share/lmod/lmod/init/bash`, so `module` is already a shell function and `module purge` works | `environment.module_init: null` |
| F13 | The working one-line conda setup for batch jobs | **closed** | `module load anaconda; eval "$(conda shell.bash hook)"` — verified in a batch job, gives conda 4.11.0 | `environment.conda_init` |
| F14 | Are `job_estimate`, `get_balance`, `seff`, and `apptainer` on the path of submit nodes? | **closed** | All present, plus `credit_estimate` and `quota_check`: `/storage/icds/tools/bin/{job_estimate,get_balance,credit_estimate,quota_check}`, `/storage/sys/slurm/bin/seff`, `/usr/bin/apptainer` (1.5.3) and `/usr/bin/singularity` | `commands`, `environment.container_runtime` |
| F15 | Are Python 3.9+ and PyYAML available on submit nodes, so users can run the validators? | **closed** | **No — `python3` is 3.6.8 with PyYAML 3.12**, and the test suite failed outright on it. Fixed rather than documented around: `validate_profile.py` no longer uses `date.fromisoformat` and `tests/run_tests.py` no longer uses the 3.7-only `subprocess` kwargs. All 37 tests now pass on the stock submit-node interpreter. `module load python/3.12.12` is available for users who want a newer one | `README.md`, `USING.md`, scripts |

## P — Policy questions for ICDS

| # | Question | Status | Answer | Went to |
|---|---|---|---|---|
| P1 | Can CPU-only jobs in `standard` be scheduled on GPU nodes? | **closed** (2026-09-29, project owner) | Yes; the skill does not steer them away | `site-policy.md` |
| P1a | Is a CPU-only job on a GPU node billed differently from one on a CPU node? | **closed** (2026-09-29, measured) | **No.** The same 8-core, 64 GB, 4-hour job estimates at 0.0894 credits with `--constraint=icelake` and with `--constraint=a100`; it rises to 0.3481 only when the job actually requests the GPU. Billing is per requested TRES, not per node type | `site-policy.md` |
| P2 | Is `basic` limited to single-node jobs by policy or only by guidance? | **closed** | **Guidance only** — `basic` has `MaxNodes=UNLIMITED` and would accept a multi-node job. Per the project owner the profile now matches the scheduler (`max_nodes` = the partition's 120 nodes), and `site-policy.md` carries the warning that basic has no Infiniband so MPI belongs on `standard` | `partitions[basic].max_nodes`, `site-policy.md` |
| P3 | Are MIG slices (`a100_1g`, `a100_3g`) available to credit accounts in `standard`? Which should the skill offer? | **closed** | Available, and there is also an `a100_2g`. Two nodes carry them: one with 2× `a100_1g`, 1× `a100_2g`, 3× `a100_3g`, and one with 4× `a100_3g`. All three have billing weights in `standard`, so credit accounts can use them. Per the project owner all three are offered, each as its own node class so the per-type count stays right, with a queue-length warning | `node_classes`, GPU guidance |
| P4 | Special node groups in the `sinfo` example (`mri`, `nih`, `ma`, `v100s`, `t4`, `rtx_6000`): allocation-only? Should they appear under `sla-prio`? | **closed** | They are **not** in `sla-prio`. They live in five separate partitions — `mgc-open`, `mgc-mri`, `mgc-nih`, `mgc-mri-debug`, `mgc-nih-debug` — restricted by `AllowAccounts` to the `mgc_mri` and `mgc_nih` accounts, billing at zero. Per the project owner the skill documents them as out of scope rather than supporting them. Separately, `sla-prio` does contain two one-off nodes the profile had missed: a 20-core/2973 GB `ma` node and a 64-core node with an `rtx_pro_6000` | `site-policy.md`, `partitions[sla-prio].node_classes` |
| P4a | Should an sla-prio job ever set `--qos`? | **closed** (2026-09-29, project owner) | **No.** The scheduler assigns the QoS from the allocation's association. The skill emits no `--qos` line for sla-prio and rejects a request that names one | `partitions[sla-prio].allowed_qos`, `site-policy.md`, `slurm.md` |
| P5 | Credit accounts only in basic/standard/himem, and allocations only in `sla-prio`: is that strict both ways? | **closed** | **Yes, and the scheduler enforces it.** basic/standard/himem/interactive set `DenyAccounts=reserved_allocation`; sla-prio sets `AllowAccounts=reserved_allocation` | `accounts[].allowed_partitions` |
| P6 | Can the free `open` account use `express` and `preempt`? | **closed** | **Yes** — `sbatch --test-only` accepts `normal`, `debug`, `express`, and `preempt` for `--account=open` on `basic`, and the probe job ran on `open` with `--qos=debug`. Note the trap: `sacctmgr show assoc account=open format=QOS` prints only `normal`, which is the *default*, not the permitted set. Do not read a restriction into that column | `site-policy.md` |
| P7 | Relative GPU prices by type, so the skill can recommend the cheapest adequate GPU | **closed** | From `standard`'s `TRESBillingWeights`, per GPU: `p100` 380.31, `a100_1g` 477.28, `a100_2g` 1113.65, `a100_3g` 1670.48, `v100` 2716.77, `a100` 3340.96, `a40` 3555.51. In units of one standard core (144.44): **2.6, 3.3, 7.7, 11.6, 18.8, 23.1, 24.6.** An A40 is the most expensive GPU on the system, and a P100 is about nine times cheaper than an A100 | `site-policy.md` |
| P8 | Where are maintenance windows announced, and are jobs that overlap a window held? | **closed** (2026-09-29, project owner) | Announced by email to Roar users and in the Roar Portal. Jobs that would overlap are **held, not killed** — they stay pending until the window ends. Mechanism confirmed in the scheduler: windows appear as an all-node Slurm reservation with the `MAINT` flag, visible to any user with `scontrol show reservation` | `site-policy.md` → Maintenance |
| P9 | Data classification: which data levels are allowed on Roar Collab, and where should users with regulated data go? | **closed** (2026-09-29, project owner) | **Low and Moderate only.** High / restricted data (HIPAA, CUI, ITAR) must not be placed on Roar Collab and belongs on a different ICDS service. The skill stops and refers such users to ICDS and the Office of Information Security | `site-policy.md` → Storage and data handling |
| P10 | May jobs write to `/storage/group/<group>` directly? Is home ever acceptable for job output? | assumed | Group yes, home no. Not verifiable from the scheduler; needs an ICDS answer. The profile already allows `/storage/group` and excludes home | `storage.allowed_roots` |
| P11 | Does `job_estimate` accept scripts using `--chdir` and `%x`/`%j` output patterns as rendered by the skill? | **closed** | **Yes.** A skill-rendered script with `--chdir`, `logs/%x-%j.out`, and `--gres=gpu:a100_1g:1` estimated cleanly at 0.1263 credits, and `sbatch --test-only` placed it on the MIG node | `commands.estimate` |
| P12 | The user guide recommends `--ntasks=N` for multithreaded jobs. The skill uses `--ntasks=1 --cpus-per-task=N`. Is ICDS content with this, and is billing the same? | **closed** (billing), assumed (preference) | **Billing is identical** — both forms of an 8-core, 64 GB, 4-hour job on `standard` estimate at 0.0894 credits. Whether ICDS wants to keep recommending `--ntasks=N` in the guide is theirs to decide; raise it alongside the F6 memory errors | `slurm.md` |
| P13 | **New.** How much GPU memory does each MIG slice have (`a100_1g`, `a100_2g`, `a100_3g`)? | open | ICDS does not document it, and the scheduler does not report per-slice memory. Per the project owner the skill uses the user guide's whole-GPU figures (P100 12 GB, V100 32 GB, A100 40 GB, A40 48 GB) and tells users to confirm a slice fits their model rather than asserting a number | `site-policy.md` → GPUs |

## R — Release decisions

| # | Question | Status | Notes |
|---|---|---|---|
| R1 | Penn State approval to release under Apache-2.0 in ICDS's name | open | **Not started.** Contact the Office of Technology Management. `LICENSE` and `NOTICE` are in place, so nothing technical is blocked, but this gates publishing. |
| R2 | Repository visibility | **closed** (2026-09-29, project owner) | Private for now, public at broad release. The profile holds only cluster-wide facts — no credentials and no individual account names — so nothing in it blocks going public. Gated on R1. |
| R3 | Should `LICENSE` and `NOTICE` be copied into the skill folder, so zip and copy installs keep the attribution? | **closed** (2026-09-29, project owner) | Done. Both are now in `.agents/skills/roar-batch-job/`, and `tests/run_tests.py::test_license_and_notice_are_bundled` fails if they drift from the repo-root copies. |
| R4 | Reviewers for sign-off: HPC administrator, domain user, security or data-governance contact | open | Name them and record them in `CHANGELOG.md`. |
| R5 | Which AI tools to support and test first | **closed** (2026-09-29, project owner) | **Claude Code first.** The repo's `.agents/skills/` layout is native to it, so no adapter work is needed. The Codex, Gemini, and chatbot adapters stay in the repo untested for now; say so when publishing. |
| R6 | Keep `allow_submission: false` for the first release? | **closed** (2026-09-29, project owner) | Yes. The skill generates and validates but never submits; the user runs `sbatch`. |
| R7 | Propose `review.md` changes upstream: who owns that, and to which template repository? | open | |

## Still to do

1. **Report the user-guide errors to ICDS** (F6, and the [list below](#issues-found-in-the-roar-user-guide)): the A40 memory (1024 GB documented, 493 GB real) and the single-V100 memory (512 GB documented, 241 GB real). Optionally raise P12 at the same time.
2. **Ask ICDS P10** (writing to `/storage/group`, and whether home is ever acceptable) and **P13** (MIG slice memory).
3. **Start R1** with the Office of Technology Management, then flip the repo public (R2).
4. **Name the R4 reviewers** and record them in `CHANGELOG.md`.
5. **Re-verify** after the next maintenance window, and whenever partitions, limits, QoS, accounts, or GPU hardware change. Re-run `tools/roar-facts.sh` and update `policy_last_verified` in both the profile and `site-policy.md`.

## Issues found in the Roar user guide

Found while reading https://docs.icds.psu.edu. Report these to ICDS (see Still to do, item 1).

1. **System overview → QoS:** says "Roar has four QoS" and then lists five (normal, debug, express, interactive, preempt).
2. **Compute hardware vs. Hardware requests `sinfo` example disagree:**
   - A40 nodes: 1024 GB in the table, but 500 GB in `sinfo`.
   - Single-V100 nodes: 512 GB in the table, but 256 GB in `sinfo`.
   - **Confirmed by F6:** the `sinfo` values are right and the table is wrong (A40 493 GB, single-V100 241 GB).
   - The `sinfo` example includes CPU node types missing from the table: `basic` Broadwell with 24 cores and 126 GB, and `standard` Cascade Lake with 48 cores and 380 GB, plus Broadwell and Haswell.
3. **Hardware requests:** says multiple features are "separated by commas". In current Slurm, AND is `&` and OR is `|`.
4. **Resource requests:** the cost example leaves out the Standard partition script. It also shows `![][image1]` (a broken image) where the core calculation should be.
5. **Batch jobs:** the `squeue` example shows `PARTITION open` (the old queue name), and `C = completed` should be `CD`.
6. **Batch jobs:** `sbatch --export=VAR1=arg1, VAR2=arg2`. The space after the comma breaks the command.
7. **Using containers:** the example scripts render `#SBATCH` as `# SBATCH` (a Markdown heading artifact), which Slurm ignores.
8. **Typos:** "prempted" (System overview), "ineractively" and "genertaed" (Paid resources), "only only" (System overview), "specifing" (Using modules), "The can also be used" (Slurm scheduler).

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
