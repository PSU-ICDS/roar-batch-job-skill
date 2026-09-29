# Structured request schema

Every job goes through this intermediate format before a script is rendered. Fill in known values. Keep unknown values as `null` and ask for them. Never replace `null` with a guess.

```yaml
schema_version: 1
mode: generate            # plan | generate | validate | submit | monitor | debug
job_name: train-resnet    # 1-64 chars: letters, digits, . _ -
command: python train.py --config configs/base.yaml   # single line
workdir: /absolute/path/under/an/allowed/root          # literal path, no $USER
account: null             # must be listed in, or match a pattern in, the site profile
partition: null           # must be listed in the site profile; the validator recommends one
qos: null                 # null uses default_qos, or is omitted when qos_required is false.
                          # Must stay null for a partition whose allowed_qos is empty.
resources:
  nodes: 1                # default 1
  ntasks: 1               # processes (MPI ranks); default 1
  cpus_per_task: 8        # threads per process; default 1
  memory_gb: 64
  memory_scope: per_node  # per_node (--mem) | per_cpu (--mem-per-cpu)
  gpus_per_node: 0        # default 0
  gpu_type: null          # a type from the partition, or "any"; required when gpus_per_node > 0
  walltime: "04:00:00"    # HH:MM:SS or D-HH:MM:SS, quoted
  constraint: null        # optional list of node features, e.g. [cascadelake]; rendered as --constraint=a&b
array: null               # or: {spec: "0-99", max_concurrent: 10}
dependency: null          # e.g. "afterok:123456"
environment:
  modules: []             # e.g. [cuda/12.2, python/3.11]
  conda_env: null         # requires environment.conda_init in the profile
  container: null         # or: {image: /absolute/path/image.sif}
output:
  stdout: logs/%x-%j.out  # relative paths resolve against workdir
  stderr: logs/%x-%j.err  # arrays must use %A and %a, e.g. logs/%x-%A_%a.out
```

## Field rules

| Field | Rule |
|---|---|
| `command` | One line. For multi-step work, write a script and run `bash run.sh`. Do not include `srun`: the renderer adds it when `ntasks > 1`. Never include `sbatch`, `scancel`, `sudo`, downloads piped into a shell, backgrounding (`&`, `nohup`), or credentials. |
| `workdir`, `output.*`, `container.image` | Literal absolute paths (or output paths relative to `workdir`) under a `storage.allowed_roots` entry. `#SBATCH` lines do not expand shell variables, so write the real username instead of `$USER`. Slurm filename patterns such as `%x`, `%j`, `%A`, `%a`, and `%u` are allowed in output paths. |
| `account`, `partition`, `qos`, `gpu_type` | Must come from the site profile. Ask the user when unknown. |
| `constraint` | Features from the chosen partition's `node_classes`. Use only when the user needs specific hardware; otherwise leave `null` and let the scheduler choose. |
| `memory_scope` | Always an explicit choice. `per_cpu` multiplies by CPUs per node when checking node limits. |
| `array.spec` | `N`, `N-M`, `N-M:STEP`, or comma-separated combinations. Put the concurrency limit in `max_concurrent`, not `%` in the spec. |

## Validator statuses

| Status | Exit | Meaning |
|---|---|---|
| `ready` | 0 | Complies with the profile; safe to render. |
| `invalid` | 1 | Violates the profile or safety rules; see `errors`. |
| `needs_input` | 2 | Required values are missing; ask the listed `questions`. |
| `config_error` | 3 | The profile or request could not be read, or the profile is not configured. |

The report also includes `notes` (defaults applied, billing and cost hints, policy reminders), `recommendation` (partitions that fit, cheapest first, when `partition` is `null` and wall time and memory are known), and `prepare` (commands such as `mkdir -p` that must run before submission, because Slurm does not create output directories).
