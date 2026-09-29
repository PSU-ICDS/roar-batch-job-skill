#!/bin/bash
# Collect the Roar scheduler facts needed to finish assets/site-profile.yaml.
#
# Run from a Roar submit node (ssh <userid>@submit.hpc.psu.edu) inside a clone
# of this repository:
#
#   bash tools/roar-facts.sh                       # read-only queries
#   bash tools/roar-facts.sh --probe-job ACCOUNT   # also submit a 2-minute probe job
#
# Output goes to the terminal and to roar-facts.txt (git-ignored). Review it
# before sharing it. It reports account type codes and counts, never
# account names.
#
# Read-only unless --probe-job is given. The probe job runs `hostname`-style
# checks for about a minute on the basic partition with the debug QoS and is
# charged to ACCOUNT (use `open` for free READ credits).

set -u

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL="$(dirname "$(ls "$REPO"/.agents/skills/*/SKILL.md | head -1)")"
OUT="$REPO/roar-facts.txt"
PARTITIONS="basic standard himem sla-prio interactive"
PROBE_ACCOUNT=""

usage() { sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
while [ $# -gt 0 ]; do
  case "$1" in
    --probe-job) PROBE_ACCOUNT="${2:-}"; [ -n "$PROBE_ACCOUNT" ] || usage 1; shift 2 ;;
    -h|--help) usage ;;
    *) echo "unknown argument: $1" >&2; usage 1 ;;
  esac
done

section() { printf '\n==== %s ====\n' "$*"; }
# Run a command with a time limit, echoing it first; never abort the script.
run() {
  printf '$ %s\n' "$*"
  timeout 120 bash -c "$*" 2>&1 || printf '(exit %s)\n' "$?"
}

collect() {
  section "Context"
  run "date -Is; hostname; git -C '$REPO' rev-parse --abbrev-ref HEAD; git -C '$REPO' rev-parse --short HEAD"

  section "Scheduler (scheduler.version, scheduler.cluster, policies.max_array_tasks)"
  run 'sbatch --version'
  run "scontrol show config | grep -E '^(ClusterName|MaxArraySize|MaxJobCount|EnforcePartLimits|SelectTypeParameters|PreemptType|PreemptMode|PriorityFlags) '"

  section "Partitions (max_walltime, max_nodes, allowed_qos, cost_weight)"
  run "sinfo -h -o '%P' | sort -u | tr '\n' ' '; echo"
  for p in $PARTITIONS; do
    run "scontrol show partition $p | tr ' ' '\n' | grep -E '^(PartitionName|State|MaxNodes|MaxTime|DefaultTime|AllowQos|AllowAccounts|DenyAccounts|QoS|DefMemPerCPU|MaxMemPerCPU|MaxMemPerNode|MaxCPUsPerNode|OverSubscribe|PreemptMode|TRESBillingWeights|TotalNodes)='"
  done

  section "QoS (qos[].max_walltime, per-user limits)"
  run "sacctmgr -nP show qos format=Name,MaxWall,MaxTRES,MaxTRESPU,MaxJobsPU,MaxSubmitPU,UsageFactor,Preempt,Flags"

  section "Node classes (node_classes: features, cpus, memory, GPUs)"
  echo "Format: features | cpus | RealMemory MB | gres | node count | nodes"
  for p in basic standard himem sla-prio; do
    run "sinfo -h -p $p -o '%f|%c|%m|%G|%D|%N' | sort"
  done

  section "One node per class (RealMemory, MemSpecLimit = OS reservation)"
  for p in basic standard himem; do
    sinfo -h -p "$p" -o '%f|%c|%m|%G|%N' 2>/dev/null | sort -u -t'|' -k1,4 | while IFS='|' read -r feat cpus mem gres nodes; do
      node="$(scontrol show hostnames "$nodes" 2>/dev/null | head -1)"
      [ -n "$node" ] || continue
      printf -- '-- %s [%s]\n' "$p" "$feat"
      scontrol show node "$node" 2>&1 | tr ' ' '\n' \
        | grep -E '^(NodeName|CPUTot|RealMemory|MemSpecLimit|Gres|AvailableFeatures|CfgTRES)='
    done
  done

  section "Account naming (accounts[].pattern; type codes and counts only)"
  echo "Parts per name (split on _):"
  run "sacctmgr -nP show account format=Account | awk -F_ '{print NF}' | sort -n | uniq -c"
  echo "Middle type codes for 3-part names:"
  run "sacctmgr -nP show account format=Account | awk -F_ 'NF==3{print \$2}' | sort | uniq -c | sort -rn"
  echo "Names with characters outside [a-z0-9_] (count):"
  run "sacctmgr -nP show account format=Account | grep -c '[^a-z0-9_]' || true"
  echo "Accounts allowed on sla-prio are listed under AllowAccounts above, if restricted."

  section "Your associations (verify only; do not paste account names publicly)"
  run "sacctmgr -nP show assoc user=\$USER format=Partition,QOS | sort -u"

  section "Environment (environment.module_init, conda_init, container_runtime)"
  run "bash -c 'type module' | head -1"
  run "env -i HOME=\$HOME PATH=/usr/bin:/bin bash --noprofile --norc -c 'type module' | head -1"
  run "bash -c 'module -t avail anaconda python 2>&1' | head -20"
  run "bash -c 'module load anaconda >/dev/null 2>&1 && eval \"\$(conda shell.bash hook)\" && type conda | head -1 && conda --version'"
  run 'command -v apptainer singularity job_estimate get_balance credit_estimate seff quota_check'
  run 'apptainer --version'

  section "Python for the skill's validators"
  run 'python3 --version; python3 -c "import yaml; print(\"PyYAML\", yaml.__version__)"'

  section "Skill checks"
  run "python3 '$SKILL/scripts/validate_profile.py' | head -60"
  run "cd '$REPO' && python3 tests/run_tests.py 2>&1 | tail -3"
}

probe() {
  section "Probe job (batch-shell environment)"
  # Compute nodes cannot see the submit node's /tmp; use scratch.
  local dir="/scratch/$USER/roar-facts-probe.$$"
  mkdir -p "$dir"
  cat > "$dir/probe.sbatch" <<EOF
#!/bin/bash
#SBATCH --job-name=roar-facts-probe
#SBATCH --account=$PROBE_ACCOUNT
#SBATCH --partition=basic
#SBATCH --qos=debug
#SBATCH --time=00:02:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=1G
#SBATCH --output=$dir/probe-%j.out
echo "node: \$(hostname)"
echo "BASH_ENV=\${BASH_ENV:-unset}"
type module 2>&1 | head -1
module purge 2>&1 && echo "module purge ok"
( module load anaconda >/dev/null 2>&1 && eval "\$(conda shell.bash hook)" && type conda | head -1 ) 2>&1
apptainer --version 2>&1
EOF
  run "cat '$dir/probe.sbatch'"
  run "job_estimate '$dir/probe.sbatch'"
  run "sbatch --test-only '$dir/probe.sbatch'"
  local jobid
  jobid="$(sbatch --parsable "$dir/probe.sbatch" 2>&1)" || { echo "submit failed: $jobid"; return; }
  echo "submitted probe job $jobid; waiting up to 10 minutes"
  for _ in $(seq 60); do
    squeue -h -j "$jobid" 2>/dev/null | grep -q . || break
    sleep 10
  done
  run "sacct -j $jobid --format=JobID,Partition,QOS,State,Elapsed,ExitCode -X"
  run "cat '$dir'/probe-$jobid.out"
}

{
  collect
  [ -n "$PROBE_ACCOUNT" ] && probe
  section "Done"
  echo "Review this output, then share roar-facts.txt with the skill maintainer."
} 2>&1 | tee "$OUT"
