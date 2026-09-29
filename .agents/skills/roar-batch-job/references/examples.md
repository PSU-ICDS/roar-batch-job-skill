# Worked examples

These examples use the fake values in `tests/fixtures/example-profile.yaml` (accounts `example-acct`, partitions `example-cpu` and `example-gpu`). Adopting units should replace them with approved patterns that use their own profile. The complete request files are in the template repository's `tests/cases/`, and the rendered scripts are in `tests/expected/`. Those directories are not installed with the skill.

## 1. Vague request → ask, don't guess

> "Run `python train.py` on a GPU for a few hours."

Plan:

```yaml
job_name: train
command: python train.py
account: null          # unknown: ask
partition: null        # GPU work, but ask which partition
resources:
  cpus_per_task: 8     # assumption: data-loader threads; confirm
  memory_gb: 64        # assumption; confirm
  memory_scope: null   # ask
  gpus_per_node: 1
  gpu_type: null       # ask
  walltime: null       # "a few hours" is not a wall time; ask
```

The validator returns `needs_input` with questions for `account`, `partition`, `resources.walltime`, and `resources.memory_scope`. Ask them together. After the partition is chosen, it also asks for `resources.gpu_type`. See `tests/cases/missing-info.yaml`.

## 2. Single-GPU training

`tests/cases/gpu-training.yaml`: 1 node, 1 task, 8 CPUs, 64 GB per node, 1 `fakegpu80` GPU, 4 hours, conda environment. It renders `--gres=gpu:fakegpu80:1`, `--mem=64G`, and `OMP_NUM_THREADS`.

## 3. Parameter sweep

`tests/cases/cpu-array.yaml`: 100 array tasks with at most 20 running at once (`--array=0-99%20`). Output paths use `%A_%a`. The command reads `$SLURM_ARRAY_TASK_ID`.

## 4. Multi-node MPI with a dependency

`tests/cases/mpi-multinode.yaml`: 2 nodes, 64 ranks, 1.5 GB per CPU (`--mem-per-cpu=1536M`), launched with `srun`. It starts only after job 123456 succeeds.

## 5. Container job

`tests/cases/container-gpu.yaml`: 2 GPUs of any type, run with `apptainer exec --nv IMAGE`.

## 6. Rejections

| Case | Why it is rejected |
|---|---|
| `invalid-policy.yaml` | Unknown account, wall time above the partition limit, GPU on a CPU partition, too much memory, workdir outside allowed roots |
| `qos-walltime.yaml` | Wall time above the debug QoS limit |
| `unit/sla-prio-no-qos.yaml` | An allocation job on `sla-prio`: no `--qos` is requested or emitted |
| `unit/sla-prio-express.yaml` | Naming any QoS on `sla-prio` is refused |
| `unit/mig-inference.yaml` | An A100 MIG slice (`--gres=gpu:a100_1g:1`) |
| `unit/a40-memory.yaml` | A memory request larger than a real A40 node |
| `unsafe-command.yaml` | Download piped into a shell; API key on the command line |
| `array-output-collision.yaml` | Array logs without `%A`/`%a`; too many array tasks |
| `shell-variable-path.yaml` | `$USER` in a directive path, which Slurm would not expand |

When a request is rejected, explain each error and propose a compliant alternative using only values from the site profile.
