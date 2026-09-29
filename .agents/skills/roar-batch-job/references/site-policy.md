# Site policy — Roar (ICDS)

<!--
Rules the site profile (assets/site-profile.yaml) cannot express. Numeric
limits, names, and paths live in the profile. Source: the Roar User Guide at
https://docs.icds.psu.edu. Keep this file free of credentials and non-public
details.
-->

- **Owner:** ICDS Client Support
- **Support contact:** icds@psu.edu (also ServiceNow, or a support ticket from the Roar Portal)
- **Policy last verified:** 2026-09-29 (scheduler values confirmed on a submit node with `tools/roar-facts.sh`)
- **Authoritative source:** https://docs.icds.psu.edu and https://www.icds.psu.edu/services/roar/user-policies/

## Account and allocation rules

- Roar charges **credits** for the hardware a job *requests*, whether or not the job uses it. Right-sizing a request saves money, so always propose the smallest plausible request.
- Every user has the free `open` account, filled with READ credits each month. Unused automatic credits do not roll over. Users can apply for supplemental READ credits, which do roll over.
- Paid **credit accounts** (`<prefix>_cr_<suffix>`, or child accounts `<prefix>_crch_<suffix>`) pay for use of any hardware in the `basic`, `standard`, and `himem` partitions. Coordinators may set per-user credit limits, so a job may be refused even when the account has a balance.
- Paid **reserved allocations** (`<prefix>_<type>_<suffix>`) reserve specific hardware. Jobs charged to an allocation must use `--partition=sla-prio` and must not name a hardware partition. Any `--constraint` or GPU request must match what the allocation includes. The validator cannot check allocation terms, so tell the user to confirm the request matches their allocation.
- The validator only checks that an account name has the right *format*. Tell users to run `get_balance` to see the accounts they may charge and their balances.
- Never guess the user's account from their user ID. Ask, even though credit accounts often follow `<userID>_cr_default`.

## Partition and QoS guidance

Choose the partition by best fit. The validator ranks partitions that fit the request by billed cost, and the skill **recommends** the cheapest one. The user always confirms.

- Roar bills the larger of the requested cores and the memory-equivalent cores (memory ÷ the partition's GB-per-core ratio). For example, 4 cores with 128 GB is billed as 32 cores on `basic` (4 GB/core), 16 on `standard` (8 GB/core), and about 7 on `himem` (20 GB/core). The user guide's example shows `himem` about 45% cheaper than `basic` for that job.
- The GB-per-core ratios and the relative cost of a core come straight from each partition's `TRESBillingWeights`: `basic` 4 GB/core at weight 1.00, `standard` 8 GB/core at 2.01, `himem` 20 GB/core at 2.76. So a core on `himem` costs about 2.8 times a core on `basic`, which is why the memory-heavy example above still comes out cheaper there.
- **basic:** single-node CPU jobs whose memory per core is at most 4 GB. It is the cheapest per core, but it has no Infiniband, so never use it for multi-node jobs. The scheduler does **not** enforce this: `basic` is configured with `MaxNodes=UNLIMITED` and would accept a multi-node job, which would then run its MPI traffic over Ethernet and waste credits. Steer multi-node work to `standard`.
- **standard:** multi-node (MPI) jobs, jobs needing about 4–8 GB per core, and **all GPU jobs**.
- **himem:** jobs needing more than about 8 GB per core.
- **sla-prio:** only with a reserved allocation account. Never recommend it otherwise. **Never set `--qos` on an sla-prio job.** The scheduler assigns the right QoS from the allocation's association, and naming one explicitly risks a rejected job or one billed against the wrong QoS. `debug`, `express`, and `preempt` are unavailable there in any case (`AllowQos=normal,reserved`), and the profile records `allowed_qos: []` for the partition so the renderer emits no `--qos` line and the validator rejects a request that carries one. The scheduler enforces the account split in both directions: the hardware partitions set `DenyAccounts=reserved_allocation` and `sla-prio` sets `AllowAccounts=reserved_allocation`.
- The `interactive` partition and QoS serve Portal sessions. Do not use them for batch jobs.
- Only request multiple nodes when the software uses MPI. Most multithreaded software should run on one node.
- The free `open` account may use all four QoS on `basic`, `standard`, and `himem`; `sbatch --test-only` accepts `normal`, `debug`, `express`, and `preempt` for it. (The `QOS` column of `sacctmgr show assoc` shows only the default, not the permitted set, so do not read a restriction into it.)
- QoS is applied automatically by partition, so do not set `--qos` unless the user wants one of these — and on `sla-prio`, not even then:
  - `debug`: testing, debugging, and compiling. One running and one queued job per user, 4 hours at most, and capped at 64 cores, 512 GB, and 2 nodes. Suggest it for a short trial run before a long job.
  - `express`: rush jobs, charged at **2×** (`UsageFactor 2.0`). Only use it when the user explicitly accepts the extra cost.
  - `preempt`: 20% cheaper (`UsageFactor 0.8`), but the job may be preempted after its first 15 minutes, and it can run for at most 48 hours. Only suggest it for jobs that checkpoint and can restart.
- **GPUs:** always request a specific type. A generic `--gres=gpu:N` may be assigned the most expensive GPU. Requesting GPUs for software that is not GPU-enabled only wastes credits.
  - Choose the cheapest type that meets the job's GPU memory needs. Memory per type comes from the user guide: P100 (12 GB), V100 (32 GB), A100 (40 GB), A40 (48 GB).
  - Price order is not the same as memory order. From `standard`'s `TRESBillingWeights`, the per-GPU cost in units of one `standard` core (weight 144.44) is: **p100 2.6, a100_1g 3.3, a100_2g 7.7, a100_3g 11.6, v100 18.8, a100 23.1, a40 24.6.** A P100 is roughly nine times cheaper than an A100, and an A40 is the most expensive GPU on the system despite being slower than an A100 for most training work.
  - **MIG slices** (`a100_1g`, `a100_2g`, `a100_3g`) are fractions of an A100 and are the cheapest way to get Ampere-generation hardware: a `a100_1g` costs about 1/7 of a whole A100. Offer one for small inference, prototyping, and single-GPU debugging. Two caveats: only **two nodes** carry slices (with 2× `a100_1g`, 1× `a100_2g`, and up to 4× `a100_3g` per node), so the queue can be long; and their memory is a fraction of the A100's 40 GB in proportion to the slice, which ICDS has not documented, so tell the user to confirm the slice fits their model rather than promising a figure.
  - Request slices by name exactly as the scheduler reports them, for example `--gres=gpu:a100_1g:1`.
- **CPU-only jobs on GPU nodes:** allowed, and **billed identically**. A CPU-only job in `standard` may be placed on a GPU node, and the validator counts GPU nodes as fitting CPU-only requests. Billing is per requested TRES, not per node type: the same 8-core, 64 GB, 4-hour job estimates at 0.0894 credits with `--constraint=icelake` and with `--constraint=a100`, and only rises (to 0.3481) when the job actually requests the GPU. Do not add constraints to keep CPU jobs off GPU nodes, and never tell a user it will cost more. Use `--constraint` only when the user needs a specific CPU family (for example `icelake`), which also keeps the job on those nodes.
- **Out of scope — `mgc-*` partitions.** The cluster also has `mgc-open`, `mgc-mri`, `mgc-nih`, and two `-debug` variants, holding RTX 6000, T4, V100, and V100S GPUs. They are restricted by `AllowAccounts` to the `mgc_mri` and `mgc_nih` accounts and bill at zero. This skill does not generate jobs for them; if a user has one of those accounts, point them to ICDS. These are the node groups the older user-guide `sinfo` example showed as `mri`, `nih`, `v100s`, `t4`, and `rtx_6000` — they are not part of `sla-prio`.
- Suggest `job_estimate <script>` before submitting, and `seff <jobid>` after a job, to right-size memory and cores.

## Software environment

- Roar uses Lmod. Start batch scripts with `module purge`, load only what is needed, and give full module versions (for example, `python/3.11.2`). Use `module spider <name>` to find versions.
- Do not load modules in `~/.bashrc`; it can cause conflicts and even prevent login.
- **Anaconda:** load it with `module load anaconda`, and use it only on compute nodes, never on submit nodes. If a user's `~/.bashrc` runs `conda init`, advise removing that or running `conda deactivate` first. Keep environments out of the 16 GB home quota by creating them under work with `conda create -p`.
- **Containers:** Apptainer only. Docker and Docker Compose are not supported, and images cannot be built on Roar. Build the `.sif` elsewhere and copy it to work or group storage.
  - Run `module purge` before starting the container, and do not load host modules meant for use inside it.
  - Use `/tmp` for sandboxes, not scratch, because scratch can corrupt containers.
  - Set `APPTAINER_CACHEDIR` to work storage to protect the home quota.
  - Home, work, group, scratch, and `/tmp` are bound into containers automatically.
- **MPI in containers:** the container must be built with the same MPI as the host module (for example, OpenMPI with PMIx, launched as `srun --mpi=pmix`). Recommend contacting ICDS before a multi-node container job.

## Storage and data handling

- **Work** (`/storage/work/<user>`, 128 GB): the user's own data, backed up by daily snapshots kept 90 days. It is the default place for job directories, logs, and container images.
- **Scratch** (`/scratch/<user>`): large temporary files, not backed up. **Files older than 30 days are deleted automatically.** Never keep the only copy of results or checkpoints there, and remind users to copy results to work or group storage.
- **Group** (`/storage/group/<group>`): shared, backed-up group storage purchased by PIs.
- **Home** (`/storage/home/<user>`, 16 GB): configuration files only. Jobs should not write there, and watch for `.conda`, `.local`, and `.apptainer` filling it.
- All filesystems have inode (file count) quotas. Avoid jobs that create millions of small files. `quota_check` shows usage, and exceeding a quota can make jobs fail.
- Archive storage is reachable only through Globus and cannot be used from jobs. Do not put sensitive data in archive storage.
- **Data classification:** Roar Collab is approved for **Low and Moderate** classification data only. **High / restricted data (for example HIPAA, CUI, or ITAR) must not be placed on Roar Collab**; it belongs on a different ICDS service. If a user's description of their data suggests a High classification, stop and direct them to ICDS and the Penn State Office of Information Security before generating any job. When the classification is unclear, ask rather than assume, and follow Penn State policy AD95 on data protection.

## Job arrays, dependencies, and fair share

- Use a job array for many independent runs, with a `max_concurrent` limit so one user does not flood the queue.
- Chain work with `--dependency`, never with `sbatch` inside a job.
- For jobs that must run on a schedule, `scrontab` exists. It is outside this skill; point users to the Batch jobs page.
- A job pending with `QOSMax...PerUserLimit` has hit a per-user limit on cores, nodes, or jobs. It will start when earlier jobs finish.

## Maintenance and reservations

- ICDS announces maintenance windows by email to Roar users and in the Roar Portal. Watch for them before planning a long run.
- A window is implemented as a Slurm reservation with the `MAINT` flag covering every node. **Jobs whose wall time would run into the window are held, not killed:** they stay pending until the window ends, which can be many days. Running jobs are not interrupted by the reservation being created.
- Users can see scheduled windows themselves with `scontrol show reservation`; a `MAINT` reservation's `StartTime` is when the cluster stops accepting jobs that would overlap.
- Before a window, advise shortening `--time` so the job fits in the gap, or accepting the wait. A job pending with `ReqNodeNotAvail` near an announced window is almost always blocked by the maintenance reservation, not by a problem with the script.

## Escalation

- Search the user guide (https://docs.icds.psu.edu), then email icds@psu.edu, open a ServiceNow ticket, or use the Roar Portal support ticket.
- ICDS office hours run on Zoom every Tuesday and Friday, 12–1 pm Eastern.
- When a job fails, reproduce it at a smaller scale first, and include the job ID, the script, and the exact error text.
