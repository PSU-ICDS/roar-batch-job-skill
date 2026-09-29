# Worked examples

These examples use the Roar site profile (`assets/site-profile.yaml`). `abc123` stands in for a Penn State user ID; always use the user's real ID and account, and never guess an account from the user ID. Each request below was run through `scripts/validate_request.py`, and the results shown are what it reports.

## 1. Vague request → ask, don't guess

> "Run `python train.py` on a GPU for a few hours."

Plan:

```yaml
job_name: train
command: python train.py
workdir: /storage/work/abc123/train
account: null          # unknown: ask
partition: null        # GPU work, but ask
resources:
  cpus_per_task: 8     # assumption: data-loader threads; confirm
  memory_gb: 64        # assumption; confirm
  memory_scope: null   # ask
  gpus_per_node: 1
  gpu_type: null       # ask; Roar does not allow untyped GPU requests
  walltime: null       # "a few hours" is not a wall time; ask
```

The validator returns `needs_input` with questions for `account` (options: `open`, a credit account such as `abc123_cr_default`, or a reserved allocation), `partition`, `resources.walltime`, `resources.memory_scope`, and the output paths. Ask them together. Once the partition is chosen, it also asks for `resources.gpu_type`.

## 2. Single-GPU training on `standard`

`open` account, 1 node, 1 task, 8 CPUs, 64 GB per node, 1 A100, 6 hours, conda environment `research`. The validator reports `ready` and that only the `gpu-a100` node class fits. It renders:

```bash
#SBATCH --account=open
#SBATCH --partition=standard
#SBATCH --time=06:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:a100:1
...
module load anaconda; eval "$(conda shell.bash hook)"
conda activate research
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
```

No `--qos` line appears: the partition's default QoS applies. For small inference jobs, suggest an A100 MIG slice (`gpu_type: a100_1g`, rendered as `--gres=gpu:a100_1g:1`) as the cheaper Ampere option.

## 3. Parameter sweep on `basic`

200 independent runs, 2 CPUs and 8 GB each, 30 minutes, at most 50 running at once, in `/scratch/abc123/sweep`. Use `partition: basic` (single node, 4 GB/core, cheapest) and `array: {spec: "0-199", max_concurrent: 50}`. It renders `--array=0-199%50`. Output paths must use `%A_%a`, and the command reads `$SLURM_ARRAY_TASK_ID`. Array indices on Roar run 0–5000 at most. Remind the user that scratch files older than 30 days are purged.

## 4. Multi-node MPI on `standard` with a credit account

Account `abc123_cr_default`, 2 nodes, 96 ranks, 4 GB per CPU (`--mem-per-cpu=4G`), 12 hours, `module load openmpi`, launched with `srun`, starting only after job 123456 succeeds (`--dependency=afterok:123456`).

The validator reports `ready` with two notes to relay:

- The account matched the credit-account *pattern*, so only its format was checked. Tell the user to confirm they may charge it with `get_balance`.
- It says `basic` may cost less. **Do not offer `basic` here.** `basic` has no Infiniband, so multi-node jobs belong on `standard` even though the scheduler would accept them on `basic` (see `site-policy.md`).

## 5. Memory-heavy job → partition recommendation

4 CPUs and 128 GB for 1 day, with `partition: null`. The validator returns `needs_input` with a ranked `recommendation`:

| Partition | Billed cores | Relative cost |
|---|---|---|
| `himem` | 7 (20 GB/core) | 19.3 |
| `basic` | 32 (4 GB/core) | 32.0 |
| `standard` | 16 (8 GB/core) | 32.2 |

Present `himem` as the suggestion with the alternatives, and let the user choose. Never fill in the partition yourself.

## 6. Reserved allocation on `sla-prio`

Account `abc123_sc_default` (a reserved allocation), `partition: sla-prio`, and **no `qos` field**. The validator reports `ready` and the rendered script has no `--qos` line; the scheduler assigns the QoS from the allocation. Tell the user to confirm the request matches what their allocation includes, because the validator cannot check allocation terms. See `tests/unit/cases/sla-prio-no-qos.yaml`.

## 7. Container job

2 A100 GPUs on `standard` with `environment.container.image: /storage/work/abc123/images/infer.sif`. It renders `--gres=gpu:a100:2` and runs the command with `apptainer exec --nv IMAGE`.

## 8. Rejections

| Request | Validator error |
|---|---|
| `qos: express` on `sla-prio` | `partition sla-prio takes no QoS; remove the qos field and let the scheduler assign one` |
| `account: open` on `sla-prio` | `account open may only use partitions: basic, standard, himem` |
| `gpu_type: any` | untyped GPU requests are not allowed on Roar because they may get the most expensive GPU |
| 700 GB with an A40 on `standard` | no A40 node has that much memory (A40 nodes have 493 GB, not the 1024 GB the user guide claims) |
| `workdir: /scratch/$USER/run` | write the literal username, not `$USER`; Slurm does not expand variables in `#SBATCH` lines |
| `curl ... \| bash` in the command | piping a download into a shell is prohibited |
| `array: {spec: "0-9999"}` | 10000 tasks exceeds the limit of 5000 |
| Array logs without `%A` and `%a` | tasks would overwrite each other's logs |

When a request is rejected, explain each error and propose a compliant alternative using only values from the site profile.
