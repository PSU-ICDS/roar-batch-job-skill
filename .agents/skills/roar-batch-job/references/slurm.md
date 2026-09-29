# Slurm reference

<!-- Roar (ICDS). General Slurm guidance first; Roar-specific notes at the end. -->

## Directives the renderer emits

| Directive | Meaning | Request field |
|---|---|---|
| `--job-name` | Name shown in `squeue`; `%x` in output paths | `job_name` |
| `--account` | Allocation charged for the job | `account` |
| `--partition` | Set of nodes the job may run on | `partition` |
| `--qos` | Quality of service: priority and limits | `qos` |
| `--time` | Wall-time limit; the job is killed when it expires | `resources.walltime` |
| `--nodes` | Number of nodes | `resources.nodes` |
| `--ntasks` | Number of processes (e.g. MPI ranks) across all nodes | `resources.ntasks` |
| `--cpus-per-task` | CPU cores per process (threads) | `resources.cpus_per_task` |
| `--mem` | Memory **per node** | `memory_gb` with `memory_scope: per_node` |
| `--mem-per-cpu` | Memory **per allocated CPU** | `memory_gb` with `memory_scope: per_cpu` |
| `--gres=gpu[:type]:N` | N GPUs **per node** | `gpus_per_node`, `gpu_type` (`gpu_directive: gres`) |
| `--gpus-per-node=[type:]N` | N GPUs **per node** | `gpus_per_node`, `gpu_type` (`gpu_directive: gpus-per-node`) |
| `--constraint=A&B` | Run only on nodes with all listed features | `resources.constraint` |
| `--array=SPEC[%MAX]` | Job array; `%MAX` limits concurrently running tasks | `array` |
| `--dependency` | Start only after other jobs reach a state | `dependency` |
| `--chdir` | Working directory; relative output paths resolve against it | `workdir` |
| `--output`, `--error` | stdout and stderr files | `output.stdout`, `output.stderr` |

## Choosing tasks and CPUs

- **Single process, multithreaded** (OpenMP, PyTorch data loaders, NumPy/BLAS): `ntasks: 1`, `cpus_per_task: N`.
- **MPI**: `ntasks` equal to the number of ranks, `cpus_per_task: 1` (or more for hybrid MPI+OpenMP). The renderer launches with `srun`.
- **Many independent runs**: use a job array, not many tasks in one job.
- When `cpus_per_task > 1`, the renderer exports `OMP_NUM_THREADS` to match. When it also uses `srun`, it exports `SRUN_CPUS_PER_TASK`, because some Slurm versions do not pass `--cpus-per-task` from `sbatch` to `srun`.

## Common commands

| Purpose | Command |
|---|---|
| Check a script without submitting | `sbatch --test-only job.sbatch` |
| Submit | `sbatch job.sbatch` |
| Queue status | `squeue -j JOBID` or `squeue -u USERNAME` |
| Accounting after completion | `sacct -j JOBID --format=JobID,JobName,State,Elapsed,MaxRSS,ExitCode` |
| Efficiency summary (if installed) | `seff JOBID` |
| Cancel | `scancel JOBID` |
| Partition limits | `sinfo -s` and `scontrol show partition NAME` |
| Your associations | `sacctmgr show assoc user=USERNAME format=Account,Partition,QOS` |

The site profile's `commands` section is authoritative. Use it when it differs from this table.

## Pitfalls

1. **Directive placement.** `sbatch` stops reading `#SBATCH` lines at the first command that is not a comment. Keep every directive above the first command.
2. **No variable expansion in directives.** `#SBATCH --output=/scratch/$USER/x.out` creates a literal `$USER` directory. Use literal paths or filename patterns (`%u` = username, `%x` = job name, `%j` = job ID, `%A`/`%a` = array job ID/task index).
3. **Output directories must exist.** Slurm does not create the parent directory of `--output` or `--error`. If it is missing, the job fails without any log. Run `mkdir -p` before submitting.
4. **Memory semantics.** `--mem` and `--mem-per-cpu` are mutually exclusive. `--mem=0` requests all memory on the node, so avoid it unless site policy allows it.
5. **GPU counts.** `--gres=gpu:N` and `--gpus-per-node=N` are per node. `--gpus=N` is per job. The renderer never emits `--gpus`.
6. **Wall time.** Jobs are killed at the limit. Checkpoint long jobs, and request a realistic time plus a margin. Shorter requests often start sooner through backfill.
7. **Arrays.** Without `%A` and `%a` in output paths, tasks overwrite each other's logs. Use `%MAX` to avoid flooding the queue.
8. **Backgrounded processes.** If the main command is backgrounded (`&`, `nohup`), the batch script exits and Slurm ends the job.
9. **Nested submission.** Do not call `sbatch` from inside a job to chain work. Use `--dependency`.
10. **Diagnosing failures.** In `sacct`, `OUT_OF_MEMORY` means raise memory (compare with `MaxRSS`), `TIMEOUT` means raise wall time or checkpoint, and `FAILED` with a non-zero `ExitCode` means read the job's stderr file.

## Site-specific notes

- **Slurm version:** 26.05.1 (cluster name `2e`), confirmed on a submit node 2026-09-29
- **Differences from the general guidance above:**
  - Jobs are billed in credits for the *requested* resources. Memory above the partition's GB-per-core ratio is billed as extra cores (see `site-policy.md`). `job_estimate SCRIPT` estimates the cost before submission, and `credit_estimate -j JOBID` estimates it after.
  - QoS is set automatically from the partition, so omit `--qos` unless the user picks `debug`, `express`, or `preempt`. On `sla-prio`, omit it always: the scheduler assigns the QoS from the allocation's association and the skill never emits the directive there.
  - The user guide's examples use `--ntasks=N` for a multithreaded single-node job. This skill uses `--ntasks=1 --cpus-per-task=N` instead, which gives the same cores and exports `OMP_NUM_THREADS` correctly. The billing is identical, confirmed with `job_estimate`: both forms of an 8-core, 64 GB, 4-hour job on `standard` estimate at 0.0894 credits. Explain this when users compare with the guide.
  - Use `--gres=gpu:<type>:<count>`, and always name the type.
- **Required directives beyond those listed:** none. `--constraint` is optional; use it only when the job needs a CPU family or a specific node feature (for example, `--constraint=icelake`). Features come from `sinfo --Format=features:30,nodelist:20,cpus:5,memory:10,gres:30`.
- **Known local pitfalls:**
  - `--partition=sla-prio` is required for jobs charged to a reserved allocation, and hardware partitions must not be named. An sla-prio job carries no `--qos` line at all.
  - A generic `--gres=gpu:1` may land on the most expensive GPU. Name the type: `a100`, `a40`, `v100`, `p100`, or a MIG slice (`a100_1g`, `a100_2g`, `a100_3g`).
  - `MaxArraySize` is 5001, so array indices run 0-5000.
  - `sla-prio` has `MaxTime=UNLIMITED`; the profile records a nominal 365-day ceiling so the validator has something to check, and the allocation's own terms govern.
  - The default wall time is 1 day on every partition, so a job without `--time` is not unlimited.
  - Anaconda processes on submit nodes are often killed. Run conda setup inside jobs.
  - Scratch files older than 30 days are purged.
  - `debug` allows one running and one queued job per user, and caps a job at 64 cores, 512 GB, and 2 nodes. A third debug job is rejected at submission rather than queued, because the QoS sets `DenyOnLimit`.
  - `preempt` jobs can be killed after 15 minutes, so they need checkpointing.
