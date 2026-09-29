# Template review: changes needed for Roar (ICDS)

This file records the changes the Roar customization needed in the **portable** parts of the `hpc-batch-job` template, so they can be proposed upstream separately from the Roar-specific configuration. Each item gives the Roar evidence, the change made in this repository, and upstream notes.

- **Based on:** template commit `c50b455` ("Initial Template", CHANGELOG `0.1.0` + Unreleased)
- **Skill version after changes:** `0.2.0` (all additions are optional and backward compatible, so this is a MINOR bump)
- **Roar source:** https://docs.icds.psu.edu
- **Commit:** the Roar customization commit on `main` after `c50b455`
- **Note:** the template-only files (`CUSTOMIZING.md`, `references/customization-checklist.md`, and the `.template` files) were later removed from this repository. Their Roar-era versions, including the changes listed below, are in commit `f258a8b`. Mentions of `CUSTOMIZING.md` below refer to the upstream template.

## How to upstream

The portable changes are in these files (paths use this repo's renamed skill directory `roar-batch-job/`; upstream it is `hpc-batch-job/`):

| File | Kind | Change |
|---|---|---|
| `scripts/hpc_common.py` | portable | `node_classes()`, `partition_max()`, `partition_gpu_types()`, `match_account()`, `describe_account()`, `skill_name()` |
| `scripts/validate_profile.py` | portable | validates the new optional fields (items 1–7) |
| `scripts/validate_request.py` | portable | node-class fit, constraints, account patterns, partition recommendation, optional QoS, empty `allowed_qos` (item 9), `any` GPU policy |
| `scripts/render_slurm.py` | portable | emits `--constraint`; header uses the skill name from `SKILL.md` |
| `SKILL.md` | portable | intake and workflow text for recommendations, constraints, pattern accounts, and cost estimates; version `0.2.0` |
| `references/request-schema.md` | portable | `resources.constraint`, `recommendation` in the report |
| `assets/site-profile.template.yaml` | template | documents every new optional field (defaults keep old behavior) |
| `references/slurm.template.md` | template | `--constraint` row |
| `tests/run_tests.py` | portable | `OptionalFeatureTests` (15 tests) |
| `tests/fixtures/example-hetero-profile.yaml` | portable | new fake fixture that exercises every optional field |
| `tests/expected/*.sbatch` | portable | header only: version `0.2.0`. Upstream the header keeps `hpc-batch-job`; regenerate with `UPDATE_EXPECTED=1`. |
| `CUSTOMIZING.md`, `CHANGELOG.md` | portable docs | guidance and changelog for the new fields |

Suggested upstream procedure: diff commit `f258a8b` against `c50b455` restricted to the files above, apply the diff with `roar-batch-job` → `hpc-batch-job` in paths, run `UPDATE_EXPECTED=1 python3 tests/run_tests.py`, and confirm that the only change to `tests/expected/*.sbatch` is the version line. Existing profiles validate unchanged, and every existing test case produces identical output apart from that line.

---

## Implemented changes

### 1. Heterogeneous partitions (`partitions[].node_classes`)

**Problem.** The template gives each partition one `cpus_per_node`, `mem_gb_per_node`, `gpus_per_node`, and `gpu_types`, and says to use the *smallest* node. Roar's `standard` partition holds 48-core Ice Lake and 64-core Genoa CPU nodes, plus every GPU node: 2×A100 (48 cores), 1×A40 (36), 1×V100 (24), 4×V100 (28), and 1×P100 (28), with MIG slices besides. No single set of values works:

- If `gpus_per_node` is the smallest (1), valid 2×A100 and 4×V100 jobs are rejected.
- If it is the largest (4), 4×A40 passes validation but the scheduler can't satisfy it.
- The smallest-node CPU value (24) wrongly rejects 48- and 64-core CPU jobs.

**Change.** A partition may list `node_classes` instead. Each class has `name`, `features`, `cpus_per_node`, `mem_gb_per_node`, `gpus_per_node`, and `gpu_types`. A request is valid if **at least one class** has the requested GPU type and count, the constraint features, the CPUs per node, and the memory per node, all together. The error messages keep the old wording (for example, `exceeds the <partition> limit of N`) and add `for the node classes that match this request` when classes exist. They also report a combined miss (`no single node class in X has both N CPUs and M GB per node`) and a GPU-count miss (`no node in X has 3 a100 GPU(s) per node (GPU nodes: …)`). The `ready` report notes which classes fit. Partitions without `node_classes` behave exactly as before, because they are treated as a single class. Setting both partition-level hardware fields and `node_classes` is a profile error.

**Upstream notes.** YAML anchors let a partition such as `sla-prio` reuse classes from other partitions (see this repo's `site-profile.yaml`). CUSTOMIZING.md step 3 should add `sinfo -o '%P|%f|%c|%m|%G|%D'` as the source for classes.

### 2. Node feature constraints (`resources.constraint` → `--constraint`)

**Problem.** Roar documents `--constraint=<feature>` (for example, `icelake` or `cascadelake`) as the way to pick CPU families. The template had no way to express or validate it.

**Change.** The request field `resources.constraint` is an optional list of features. Each must be declared on some node class of the chosen partition, and the request must fit a class that has all of them. It renders as `#SBATCH --constraint=a&b`, using Slurm AND syntax. Constraints on a partition without `node_classes` are rejected (fail closed), because there is nothing to check them against.

### 3. Account patterns and per-account partitions (`accounts[].pattern`, `allowed_partitions`)

**Problem.** A center-wide skill cannot list accounts. Roar users have `open` plus accounts named per user or PI: credit accounts `<prefix>_cr_<suffix>`, child credit accounts `<prefix>_crch_<suffix>`, and reserved allocations `<prefix>_<type>_<suffix>`. Allocations may run only in `sla-prio`, and credit accounts only in hardware partitions.

**Change.**
- An account entry sets either `name` (exact) or `pattern`, a full-match regex that requires a `description`. It may also have an optional `example` shown to users instead of the regex.
- Exact names win over patterns. `default_account` must be an exact name.
- A pattern match adds a note that only the *format* was checked, and gives the new `commands.account_check` command.
- `allowed_partitions` restricts an account, or a pattern, to listed partitions. It is enforced on explicit choices and filters recommendations.

**Upstream notes.** Pattern matching weakens "only listed accounts" to "correctly formed accounts". That is the right trade-off for center-wide deployments, but it should be called out in CUSTOMIZING.md. The scheduler still enforces membership.

### 4. Best-fit partition recommendation (`mem_gb_per_core`, `cost_weight`, `recommend`)

**Problem.** Roar bills the larger of the requested cores and the memory-equivalent cores, using per-partition ratios: basic 4, standard 8, and himem 20 GB/core. The user guide shows the same job costing about 45% less on `himem` than on `basic`. The owner wanted the skill to choose partitions by best fit, but `SKILL.md` rule 3 forbids inferring a partition.

**Change.**
- New optional partition fields: `mem_gb_per_core` (billing ratio), `cost_weight` (relative cost per billed core), and `recommend: false` (never recommend, for example allocation-only partitions).
- When `partition` is `null`, and the wall time, memory, and CPUs are known, the validator ranks every partition the request fits (by wall time, nodes, QoS, account, and node class) by `nodes × billed cores × cost_weight`.
- The report gets a `recommendation` list, and the partition question says `Recommended: X (billed as N core(s) per node at R GB/core, …)`.
- When the user picks a partition, the validator adds notes when memory is billed as extra cores, or when a cheaper fitting partition exists.
- `SKILL.md` tells the agent to present the recommendation and let the user choose. Rule 3 is unchanged: the skill recommends, and the user confirms.

**Upstream notes.** Partitions without these fields behave as before, with an equal cost per core and ranking by profile order. GPU cost is not modeled yet (see proposal B). CUSTOMIZING.md should point to `scontrol show partition` `TRESBillingWeights` as the source of `cost_weight`.

### 5. Optional QoS (`qos_required`, `qos[].description`)

**Problem.** On Roar the scheduler applies the default QoS by partition. The template either always asks for a QoS or forces one global `default_qos` into `--qos`, which is wrong when defaults differ by partition.

**Change.** `qos_required: false` means the validator doesn't ask for a QoS, and the renderer omits `--qos` unless the user chooses one. A note says the partition default applies. `qos[].description` appears in QoS questions, which matters for Roar's `express` (2× cost) and `preempt` (can be preempted). The default `qos_required: true` keeps the old behavior.

### 6. Disallow untyped GPU requests (`policies.allow_any_gpu_type`)

**Problem.** ICDS warns that `--gres=gpu:1` may be assigned the most expensive GPU. The template always offers `gpu_type: any`.

**Change.** `allow_any_gpu_type: false` rejects `any` and removes it from the GPU-type question. The default is `true`, which keeps the old behavior.

### 7. Cost-estimate and account-check commands (`commands.estimate`, `commands.account_check`)

**Problem.** Roar provides `job_estimate <script>` and `get_balance`. The runbook had nowhere to show them.

**Change.** Both are optional strings (or `null`) in the profile, and `SKILL.md` includes `estimate` in the runbook. `account_check` appears in the pattern-account note.

### 8. Bug: rendered header hardcodes the skill name

**Problem.** `render_slurm.py` wrote `# Generated by the hpc-batch-job skill` even after a unit renamed the skill as CUSTOMIZING.md allows.

**Change.** New `hpc_common.skill_name()` reads `name` from the `SKILL.md` frontmatter, and `skill_version()` shares the same parser.

### 9. A partition that takes no QoS (empty `allowed_qos`)

**Problem.** The template treats `allowed_qos` as a filter: the validator checks membership and the renderer emits whatever the user chose. There was no way to say *this partition takes no `--qos` at all*. Roar's `sla-prio` is exactly that: the scheduler assigns the QoS from the allocation's association, and naming one explicitly risks a rejected job or one billed against the wrong QoS.

Setting `allowed_qos: []` almost worked, but produced the message `qos 'express' is not allowed on partition sla-prio: ` with an empty list after the colon, and, with `qos_required: true`, would have asked "Which QoS should this job use? Options: " with no options.

**Change.** An empty `allowed_qos` now means "this partition takes no explicit QoS". The validator skips the QoS question, adds a note saying the scheduler assigns one, and rejects a request that names any QoS with `partition X takes no QoS; remove the qos field and let the scheduler assign one`. The renderer needs no change, because it only emits `--qos` for a resolved QoS. Sites that list QoS values are unaffected.

---

## Proposed, not implemented

These came up during the Roar customization but need a decision before they are built.

A. **Keep CPU-only jobs off GPU nodes (`node_classes[].gpu_only`).** In a mixed partition, the validator treats a GPU node class as fitting a CPU-only request. *Not needed for Roar:* ICDS confirmed that CPU-only jobs may run on GPU nodes, which matches the current behavior. It is still useful upstream for sites that reserve GPU nodes for GPU work: add `gpu_only: true` so CPU requests match only CPU classes. Possibly also add a class `constraint` that the renderer emits automatically when a request fits only one class family.

B. **GPU cost in recommendations.** `cost_weight` is per partition. GPU types differ greatly in price (the ICDS docs say "more expensive nodes cost more"). A per-class `cost_weight`, or a per-GPU-type weight, would let the skill recommend the cheapest GPU type that meets a stated GPU-memory need.

C. **Allocation-aware validation.** `sla-prio` hardware depends on each allocation's terms. The validator can only check that a request fits *some* node. A later version could map account patterns, or specific accounts, to node classes.

D. **Per-user QoS limits.** Roar's `debug` QoS allows one job per user, and `interactive` has 4-core and 64 GB caps. The template has no fields for `MaxJobsPU` or `MaxTRESPU`. Adding `qos[].max_cpus_per_job` and `qos[].max_mem_gb_per_job` would let the validator catch them.

E. **Unit case suites against more than one profile.** `tests/run_tests.py` hardcodes one fixture for `tests/cases/`. The new fixture is exercised by inline unit tests. A per-directory `profile:` key would let file-based cases use either fixture.

F. **CUSTOMIZING.md rename checklist is incomplete.** Step 2 says to update `README.md` and `adapters/`. Renaming also touches `USING.md`, `references/customization-checklist.md` (its `cd` path), the `LICENSE` placeholder text, and `tests/expected/*.sbatch` headers (after item 8, regenerate them).

G. **`conda_init` needs more than one line on many sites.** The field is a single shell line. Roar needs `module load anaconda` and then `eval "$(conda shell.bash hook)"` in non-interactive shells, which works only when written as one line joined with `;`. Consider allowing a list.

H. **Memory guidance.** CUSTOMIZING.md says to take `RealMemory` and subtract the OS reservation. On Roar the reservation is "< 10 GB" and unspecified. Recommend using the scheduler's allocatable memory (`sinfo %m` minus `MemSpecLimit`) and say so.

I. **Licensing guidance for adopters.** Roar chose Apache-2.0 with a `NOTICE` file, because it requires derived copies to keep attribution and it disclaims liability. If the upstream template is released under Apache-2.0 too, CUSTOMIZING.md step 2 could tell adopters to add their own attribution lines to the template's `NOTICE` instead of replacing it. Adopters should keep the SKILL.md `license:` value short. This repo uses `Apache-2.0 (see LICENSE and NOTICE at the repository root)`, because installed skill directories are copied without the repository root.

---

## Issues found in the Roar user guide (for ICDS, not the template)

Found while reading https://docs.icds.psu.edu. Please confirm the correct values when verifying the profile.

1. **System overview → QoS:** says "Roar has four QoS" and then lists five (normal, debug, express, interactive, preempt).
2. **Compute hardware vs. Hardware requests `sinfo` example disagree:**
   - A40 nodes: 1024 GB in the table, but 500 GB in `sinfo`.
   - Single-V100 nodes: 512 GB in the table, but 256 GB in `sinfo`.
   - The `sinfo` example includes CPU node types missing from the table: `basic` Broadwell with 24 cores and 126 GB, and `standard` Cascade Lake with 48 cores and 380 GB, plus Broadwell and Haswell.
3. **Hardware requests:** says multiple features are "separated by commas". In current Slurm, AND is `&` and OR is `|`.
4. **Resource requests:** the cost example leaves out the Standard partition script. It also shows `![][image1]` (a broken image) where the core calculation should be.
5. **Batch jobs:** the `squeue` example shows `PARTITION open` (the old queue name), and `C = completed` should be `CD`.
6. **Batch jobs:** `sbatch --export=VAR1=arg1, VAR2=arg2`. The space after the comma breaks the command.
7. **Using containers:** the example scripts render `#SBATCH` as `# SBATCH` (a Markdown heading artifact), which Slurm ignores.
8. **Typos:** "prempted" (System overview), "ineractively" and "genertaed" (Paid resources), "only only" (System overview), "specifing" (Using modules), "The can also be used" (Slurm scheduler).
