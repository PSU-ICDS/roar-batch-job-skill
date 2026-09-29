# Site policy — Roar (ICDS)

<!--
Rules the site profile (assets/site-profile.yaml) cannot express. Numeric
limits, names, and paths live in the profile. Source: the Roar User Guide at
https://docs.icds.psu.edu. Keep this file free of credentials and non-public
details.
-->

- **Owner:** ICDS Client Support
- **Support contact:** icds@psu.edu (also ServiceNow, or a support ticket from the Roar Portal)
- **Policy last verified:** REPLACE_WITH_YYYY-MM-DD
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
- **basic:** single-node CPU jobs whose memory per core is at most 4 GB. It is the cheapest per core, but it has no Infiniband, so never use it for multi-node jobs.
- **standard:** multi-node (MPI) jobs, jobs needing about 4–8 GB per core, and **all GPU jobs**.
- **himem:** jobs needing more than about 8 GB per core.
- **sla-prio:** only with a reserved allocation account. Never recommend it otherwise.
- The `interactive` partition and QoS serve Portal sessions. Do not use them for batch jobs.
- Only request multiple nodes when the software uses MPI. Most multithreaded software should run on one node.
- QoS is applied automatically by partition, so do not set `--qos` unless the user wants one of these:
  - `debug`: testing, debugging, and compiling. One job per user, 4 hours at most. Suggest it for a short trial run before a long job.
  - `express`: rush jobs, charged at **2×**. Only use it when the user explicitly accepts the extra cost.
  - `preempt`: 20% cheaper, but the job may be preempted after its first 15 minutes, and it can run for at most 48 hours. Only suggest it for jobs that checkpoint and can restart.
- **GPUs:** always request a specific type (`a100`, `a40`, `v100`, `p100`). A generic `--gres=gpu:N` may be assigned the most expensive GPU. Choose the cheapest type that meets the job's GPU memory needs: P100 (12 GB), V100 (32 GB), A100 (40 GB), A40 (48 GB). Requesting GPUs for software that is not GPU-enabled only wastes credits.
- **CPU-only jobs on GPU nodes:** allowed. A CPU-only job in `standard` may be placed on a GPU node, and the validator counts GPU nodes as fitting CPU-only requests. Do not add constraints to keep CPU jobs off GPU nodes. Use `--constraint` only when the user needs a specific CPU family (for example `icelake`), which also keeps the job on those nodes. Whether a CPU-only job on a GPU node is charged differently is not yet confirmed (see OPEN-QUESTIONS.md P1a).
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
- Data classification: follow Penn State and ICDS policies on data protection and regulated data. For regulated or sensitive data, direct users to ICDS or the Office of Information Security before generating jobs.

## Job arrays, dependencies, and fair share

- Use a job array for many independent runs, with a `max_concurrent` limit so one user does not flood the queue.
- Chain work with `--dependency`, never with `sbatch` inside a job.
- For jobs that must run on a schedule, `scrontab` exists. It is outside this skill; point users to the Batch jobs page.
- A job pending with `QOSMax...PerUserLimit` has hit a per-user limit on cores, nodes, or jobs. It will start when earlier jobs finish.

## Maintenance and reservations

- REPLACE_WITH_MAINTENANCE_GUIDANCE
  <!-- Ask ICDS: where maintenance windows are announced, and whether jobs whose wall time overlaps a window are held. -->

## Escalation

- Search the user guide (https://docs.icds.psu.edu), then email icds@psu.edu, open a ServiceNow ticket, or use the Roar Portal support ticket.
- ICDS office hours run on Zoom every Tuesday and Friday, 12–1 pm Eastern.
- When a job fails, reproduce it at a smaller scale first, and include the job ID, the script, and the exact error text.
