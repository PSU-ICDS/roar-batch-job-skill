#!/usr/bin/env python3
"""Validate a structured batch-job request against the site profile.

Usage:
    python3 validate_request.py REQUEST [--profile PROFILE] [--check-paths]

Prints a JSON report whose status is one of:
    ready        the request complies with the profile (exit 0)
    invalid      the request violates the profile or safety rules (exit 1)
    needs_input  required values are missing; ask the listed questions (exit 2)
    config_error the request or profile cannot be used (exit 3)

--check-paths also verifies that the working directory, output directories,
and container image exist. Use it only on a system that mounts those paths.
"""

import argparse
import math
import os
import posixpath
import re
import sys

from hpc_common import (
    DEFAULT_PROFILE,
    EXIT_CONFIG_ERROR,
    EXIT_INVALID,
    EXIT_NEEDS_INPUT,
    EXIT_OK,
    ConfigError,
    emit,
    find_placeholders,
    describe_account,
    is_int,
    is_number,
    load_yaml,
    match_account,
    node_classes,
    parse_walltime,
    partition_gpu_types,
    partition_max,
)
from validate_profile import FEATURE_RE, validate_profile

MODES = {"plan", "generate", "validate", "submit", "monitor", "debug"}
MEMORY_SCOPES = {"per_node", "per_cpu"}
DEPENDENCY_TYPES = {"after", "afterany", "afterok", "afternotok", "aftercorr", "afterburstbuffer", "singleton"}

JOB_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
MODULE_RE = re.compile(r"^[A-Za-z0-9._+/-]+$")
CONDA_ENV_RE = re.compile(r"^[A-Za-z0-9._-]+$|^/[A-Za-z0-9._/-]+$")
PATH_CHARS_RE = re.compile(r"^[A-Za-z0-9._/%@+=-]+$")
ARRAY_TOKEN_RE = re.compile(r"^(\d+)(?:-(\d+)(?::(\d+))?)?$")
DEPENDENCY_RE = re.compile(r"^[a-z]+(?::[0-9_+]+)*$")

# Patterns that are never acceptable in a launch command.
DANGEROUS_PATTERNS = [
    (r"\brm\s+-[^\s]*[rR][^\s]*\s+(/|/\*|~|\$HOME|\*)(\s|$)", "recursive delete of /, ~, $HOME, or *"),
    (r"\b(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z|k|da)?sh\b", "piping a download into a shell"),
    (r"\b(sbatch|salloc|scancel|scontrol)\b", "scheduler commands inside the job (submit follow-up work with a dependency instead)"),
    (r"^\s*srun\b", "srun in the command (the renderer adds srun when ntasks > 1)"),
    (r"\bsudo\b", "sudo"),
    (r"\bchmod\s+(-R\s+)?0?777\b", "world-writable permissions"),
    (r"\bmkfs\b|\bdd\b.*\bof=/dev/|>\s*/dev/sd", "writing to block devices"),
    (r":\(\)\s*\{", "fork bomb"),
    (r"\bnohup\b|\bdisown\b|&\s*$", "backgrounding the main process (the job would end early)"),
    (r"#SBATCH", "#SBATCH directives in the command"),
]

# Patterns that suggest a secret on the command line.
SECRET_PATTERNS = [
    r"(?i)\b(password|passwd|secret|token|api[_-]?key)\s*=\s*\S+",
    r"(?i)--(password|passwd|token|api-key|secret)\b",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
]


def expand_path(path, workdir):
    """Return a normalized absolute path; relative paths resolve against workdir."""
    if not path.startswith("/") and workdir:
        path = posixpath.join(workdir, path)
    return posixpath.normpath(path)


def under_allowed_root(path, roots):
    parts = path.replace("${USER}", "$USER").split("/")
    for root in roots:
        rparts = posixpath.normpath(root.replace("${USER}", "$USER")).split("/")
        if len(parts) >= len(rparts) and all(
            r == p or r == "$USER" for r, p in zip(rparts, parts)
        ):
            return True
    return False


def safe_path_text(path):
    """Request paths must be literal: #SBATCH lines do not expand variables."""
    return bool(PATH_CHARS_RE.match(path))


def count_array_tasks(spec):
    """Return the number of tasks in a Slurm --array spec, or raise ValueError."""
    if not isinstance(spec, str) or not spec:
        raise ValueError("array.spec must be a non-empty string such as '0-99'")
    if "%" in spec:
        raise ValueError("put the concurrency limit in array.max_concurrent, not in array.spec")
    total = 0
    for token in spec.split(","):
        m = ARRAY_TOKEN_RE.match(token.strip())
        if not m:
            raise ValueError(f"array.spec token {token!r} must be N, N-M, or N-M:STEP")
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else start
        step = int(m.group(3)) if m.group(3) else 1
        if end < start or step < 1:
            raise ValueError(f"array.spec token {token!r} is an empty range")
        total += (end - start) // step + 1
    return total


def no_qos_note(part_name):
    """Wording for a partition whose allowed_qos is empty.

    An empty list means the site never sends --qos for that partition; the
    scheduler picks one from the job's association.
    """
    return f"Partition {part_name} takes no --qos; the scheduler assigns one. None will be emitted."


def gpu_matches(node_class, gpus, gpu_type):
    if gpus == 0:
        return True
    if node_class.get("gpus_per_node", 0) < gpus:
        return False
    return gpu_type in (None, "any") or gpu_type in (node_class.get("gpu_types") or [])


def check_fit(partition, facts, allow_any, partitions):
    """Check a request against the partition's node classes.

    Return (errors, questions, fitting_classes). A request fits when at least
    one node class has the requested GPUs, features, CPUs, and memory per node.
    """
    errors, questions = [], []
    name = partition["name"]
    classes = node_classes(partition)
    gpus, gpu_type, features = facts["gpus"], facts["gpu_type"], facts["features"]
    cpus, mem = facts["cpus_on_node"], facts["node_mem"]

    if gpus > 0:
        max_gpus = partition_max(partition, "gpus_per_node")
        types = partition_gpu_types(partition)
        if max_gpus == 0:
            gpu_parts = [n for n, p in partitions.items() if partition_max(p, "gpus_per_node") > 0]
            errors.append(f"partition {name} has no GPUs; GPU partitions: {', '.join(gpu_parts) or 'none'}")
        else:
            if gpus > max_gpus:
                errors.append(f"{gpus} GPUs per node exceeds the {name} limit of {max_gpus}")
            if gpu_type is None:
                options = ", ".join(types + (["any"] if allow_any else []))
                questions.append({"field": "resources.gpu_type", "question": f"Which GPU type is needed? Options: {options}"})
            elif gpu_type != "any" and gpu_type not in types:
                errors.append(f"GPU type {gpu_type!r} is not available on {name}: {', '.join(types) or 'none'}")
        if errors:
            # Still report CPU and memory problems, checked against every node class.
            gpus, gpu_type = 0, None

    if features:
        known = sorted({f for c in classes for f in c.get("features") or []})
        if not partition.get("node_classes"):
            return errors + [f"partition {name} declares no node features, so constraints cannot be checked; "
                             "add node_classes to the site profile"], questions, []
        unknown = [f for f in features if f not in known]
        if unknown:
            return errors + [f"constraint feature {', '.join(map(repr, unknown))} is not available on {name}: {', '.join(known)}"], questions, []

    eligible = [
        c for c in classes
        if gpu_matches(c, gpus, gpu_type) and set(features) <= set(c.get("features") or [])
    ]
    if not eligible and errors:
        return errors, questions, []
    if not eligible:
        want = []
        if gpus:
            want.append(f"{gpus} {gpu_type if gpu_type not in (None, 'any') else ''} GPU(s) per node".replace("  ", " "))
        if features:
            want.append("features " + "&".join(features))
        per_type = ", ".join(
            f"{c['name']}: {c.get('gpus_per_node', 0)}x {'/'.join(c.get('gpu_types') or []) or 'no GPU'}"
            for c in classes if c.get("gpus_per_node")
        )
        return [f"no node in {name} has {' and '.join(want)}" + (f" (GPU nodes: {per_type})" if per_type else "")], questions, []

    scope = "" if len(classes) == 1 else " for the node classes that match this request"
    if cpus is not None:
        max_cpus = max(c["cpus_per_node"] for c in eligible)
        if cpus > max_cpus:
            errors.append(
                f"{cpus} CPUs per node (ceil(ntasks/nodes) x cpus_per_task) exceeds "
                f"the {name} limit of {max_cpus}{scope}"
            )
    if mem is not None:
        max_mem = max(c["mem_gb_per_node"] for c in eligible)
        if mem > max_mem:
            errors.append(f"{mem:g} GB memory per node exceeds the {name} limit of {max_mem:g} GB{scope}")
    if errors:
        return errors, questions, []
    fitting = [
        c for c in eligible
        if (cpus is None or cpus <= c["cpus_per_node"]) and (mem is None or mem <= c["mem_gb_per_node"])
    ]
    if not fitting:
        errors.append(f"no single node class in {name} has both {cpus} CPUs and {mem:g} GB per node")
    return errors, questions, [] if errors else fitting


def billed_cores(partition, facts):
    """Cores charged per node: memory above the partition's GB-per-core ratio is billed as extra cores."""
    cpus = facts["cpus_on_node"] or 1
    ratio = partition.get("mem_gb_per_core")
    if ratio and facts["node_mem"]:
        return max(cpus, math.ceil(facts["node_mem"] / ratio))
    return cpus


def partition_cost(partition, facts):
    return (facts["nodes"] or 1) * billed_cores(partition, facts) * (partition.get("cost_weight") or 1)


def fit_notes(partition, facts, fitting):
    notes = []
    billed, cpus = billed_cores(partition, facts), facts["cpus_on_node"] or 1
    if billed > cpus:
        notes.append(
            f"{facts['node_mem']:g} GB per node exceeds {partition['mem_gb_per_core']:g} GB per core on "
            f"{partition['name']}, so the job is billed as {billed} cores per node although it uses {cpus}."
        )
    if facts["gpus"] == 0 and all(c.get("gpus_per_node") for c in fitting):
        notes.append(
            f"Partition {partition['name']} has GPUs but this job requests none. "
            "Check site policy for CPU-only jobs on GPU partitions."
        )
    return notes


def recommend_partitions(profile, facts, account_partitions=None):
    """Rank the partitions this request fits, cheapest first.

    Cost is nodes x billed cores per node x cost_weight. Partitions with
    recommend: false, or not allowed for the account, are never recommended.
    Returns [] until wall time and memory are known.
    """
    if facts["walltime_s"] is None or facts["node_mem"] is None or facts["cpus_on_node"] is None:
        return []
    ranked = []
    all_parts = {p["name"]: p for p in profile["partitions"]}
    for order, p in enumerate(profile["partitions"]):
        if not p.get("recommend", True):
            continue
        if account_partitions is not None and p["name"] not in account_partitions:
            continue
        if facts["walltime_s"] > parse_walltime(p["max_walltime"]) or (facts["nodes"] or 1) > p["max_nodes"]:
            continue
        if facts["qos"] and facts["qos"] not in p.get("allowed_qos", []):
            continue
        errors, _, fitting = check_fit(p, facts, True, all_parts)
        if errors or not fitting:
            continue
        billed = billed_cores(p, facts)
        reason = f"billed as {billed} core(s) per node"
        if p.get("mem_gb_per_core"):
            reason += f" at {p['mem_gb_per_core']:g} GB/core"
        if p.get("cost_weight"):
            reason += f", relative cost weight {p['cost_weight']:g}"
        ranked.append((partition_cost(p, facts), order, {"partition": p["name"], "reason": reason, "cost": partition_cost(p, facts)}))
    return [r[2] for r in sorted(ranked, key=lambda r: (r[0], r[1]))]


def validate_request(request, profile, check_paths=False):
    errors = []
    questions = []
    notes = []
    prepare = []

    def ask(field, question):
        questions.append({"field": field, "question": question})

    profile_errors = validate_profile(profile)
    if profile_errors:
        return {
            "status": "config_error",
            "errors": ["site profile: " + e for e in profile_errors],
            "questions": [],
            "notes": ["The site profile is missing or incomplete. Reinstall the skill from its repository, or contact the support contact in references/site-policy.md."],
        }

    errors += [f"unresolved placeholder at {p}" for p in find_placeholders(request)]

    if request.get("schema_version") != 1:
        errors.append("schema_version must be 1")

    mode = request.get("mode") or "generate"
    if mode not in MODES:
        errors.append(f"mode must be one of {sorted(MODES)}")
    if mode == "submit" and not profile["policies"]["allow_submission"]:
        notes.append("Submission is disabled by the site profile. Give the user the submission command to run.")

    job_name = request.get("job_name")
    if job_name is None:
        ask("job_name", "What short name should identify this job? (letters, digits, . _ -)")
    elif not isinstance(job_name, str) or not JOB_NAME_RE.match(job_name):
        errors.append("job_name must be 1-64 characters of letters, digits, '.', '_', or '-'")

    # Launch command.
    command = request.get("command")
    if command is None or (isinstance(command, str) and not command.strip()):
        ask("command", "What command should the job run?")
    elif not isinstance(command, str):
        errors.append("command must be a string")
    elif "\n" in command.strip():
        errors.append("command must be a single line; put multi-step work in a script and run that script")
    else:
        for pattern, label in DANGEROUS_PATTERNS:
            if re.search(pattern, command):
                errors.append(f"command contains a prohibited construct: {label}")
        for pattern in SECRET_PATTERNS:
            if re.search(pattern, command):
                errors.append("command appears to contain a secret; read credentials from a protected file or environment instead")
                break

    # Working directory.
    roots = profile["storage"]["allowed_roots"]
    workdir = request.get("workdir")
    if workdir is None:
        ask("workdir", "Which directory should the job run in? It must be under: " + ", ".join(roots))
    elif not isinstance(workdir, str) or not workdir.startswith("/"):
        errors.append("workdir must be an absolute path")
        workdir = None
    elif not safe_path_text(workdir):
        errors.append("workdir may contain only letters, digits, and '._/%@+=-' (write the literal username, not $USER)")
        workdir = None
    else:
        workdir = posixpath.normpath(workdir)
        if not under_allowed_root(workdir, roots):
            errors.append(f"workdir {workdir} is not under an allowed root: {', '.join(roots)}")
        elif check_paths and not os.path.isdir(os.path.expandvars(workdir)):
            errors.append(f"workdir {workdir} does not exist")

    # Account.
    accounts = profile["accounts"]
    account = request.get("account")
    account_entry = None
    if account is None:
        if profile.get("default_account"):
            account = profile["default_account"]
            account_entry = match_account(account, accounts)
            notes.append(f"Using the site default account {account}.")
        else:
            options = "; ".join(describe_account(a) for a in accounts)
            ask("account", "Which account should be charged? Options: " + options)
    else:
        account_entry = match_account(account, accounts)
        if account_entry is None:
            options = "; ".join(describe_account(a) for a in accounts)
            errors.append(f"account {account!r} is not an allowed account: {options}")
        elif account_entry.get("pattern"):
            check_cmd = profile["commands"].get("account_check")
            notes.append(
                f"Account {account} matches: {account_entry['description']}. The validator checks the name format only;"
                + (f" confirm you may charge it with `{check_cmd}`." if check_cmd else " confirm you may charge it.")
            )
    account_partitions = (account_entry or {}).get("allowed_partitions")

    # Resources.
    res = request.get("resources")
    if not isinstance(res, dict):
        errors.append("resources must be a mapping")
        res = {}

    def positive_int(key, default=None):
        value = res.get(key, default)
        if value is None:
            return None
        if not is_int(value) or value < 1:
            errors.append(f"resources.{key} must be an integer >= 1")
            return None
        return value

    nodes = positive_int("nodes", 1)
    ntasks = positive_int("ntasks", 1)
    cpus_per_task = positive_int("cpus_per_task", 1)
    if nodes and ntasks and ntasks < nodes:
        errors.append("resources.ntasks must be at least resources.nodes")
    cpus_on_node = math.ceil(ntasks / nodes) * cpus_per_task if nodes and ntasks and cpus_per_task else None

    walltime = res.get("walltime")
    walltime_s = None
    walltime_question = len(questions)
    if walltime is not None:
        try:
            walltime_s = parse_walltime(walltime)
        except ValueError as exc:
            errors.append(f"resources.walltime: {exc}")

    memory_gb = res.get("memory_gb")
    scope = res.get("memory_scope")
    if memory_gb is None:
        ask("resources.memory_gb", "How much memory does the job need, in GB?")
    elif not is_number(memory_gb) or memory_gb <= 0:
        errors.append("resources.memory_gb must be a number > 0")
        memory_gb = None
    if scope is None:
        ask("resources.memory_scope", "Is the memory amount per node (--mem) or per CPU (--mem-per-cpu)?")
    elif scope not in MEMORY_SCOPES:
        errors.append("resources.memory_scope must be per_node or per_cpu")
        scope = None
    node_mem = None
    if memory_gb is not None and scope is not None:
        node_mem = memory_gb if scope == "per_node" else (memory_gb * cpus_on_node if cpus_on_node else None)

    gpus = res.get("gpus_per_node")
    if gpus is None:
        gpus = 0
    elif not is_int(gpus) or gpus < 0:
        errors.append("resources.gpus_per_node must be an integer >= 0")
        gpus = 0
    gpu_type = res.get("gpu_type")
    if gpus == 0 and gpu_type is not None:
        errors.append("resources.gpu_type is set but resources.gpus_per_node is 0")
    allow_any = profile["policies"].get("allow_any_gpu_type", True)
    if gpu_type == "any" and not allow_any:
        errors.append("resources.gpu_type 'any' is not allowed at this site; name a GPU type (untyped requests may get the most expensive GPU)")

    features = res.get("constraint")
    if features is not None:
        if isinstance(features, str):
            features = [features]
        if not isinstance(features, list) or not features or not all(isinstance(f, str) and FEATURE_RE.match(f) for f in features):
            errors.append("resources.constraint must be a list of node feature names, e.g. [cascadelake]")
            features = None
    features = features or []

    facts = {
        "nodes": nodes, "cpus_on_node": cpus_on_node, "node_mem": node_mem,
        "gpus": gpus, "gpu_type": gpu_type, "features": features,
        "walltime_s": walltime_s, "qos": request.get("qos"),
    }

    # Partition.
    partitions = {p["name"]: p for p in profile["partitions"]}
    part_name = request.get("partition")
    partition = None
    recommendation = []
    if part_name is None:
        recommendation = recommend_partitions(profile, facts, account_partitions)
        choices = [n for n in partitions if account_partitions is None or n in account_partitions]
        options = ", ".join(f"{n} ({partitions[n]['purpose']})" for n in choices)
        hint = ""
        if recommendation:
            hint = f" Recommended: {recommendation[0]['partition']} ({recommendation[0]['reason']})."
        elif any(v is None for v in (walltime_s, node_mem)):
            hint = " A recommendation is possible once wall time and memory are known."
        else:
            hint = " No partition fits this request as described; reduce the resources or ask support."
        questions.insert(walltime_question, {
            "field": "partition",
            "question": f"Which partition should this job use?{hint} Options: {options}",
        })
        walltime_question += 1
    elif part_name not in partitions:
        errors.append(f"partition {part_name!r} is not an allowed partition: {', '.join(partitions)}")
    else:
        partition = partitions[part_name]
        if account_partitions is not None and part_name not in account_partitions:
            errors.append(f"account {account} may only use partitions: {', '.join(account_partitions)}")
    if walltime is None:
        limit = f" The partition limit is {partition['max_walltime']}." if partition else ""
        questions.insert(walltime_question, {
            "field": "resources.walltime",
            "question": f"What is the expected wall time (HH:MM:SS or D-HH:MM:SS)?{limit}",
        })

    # QoS.
    qos_by_name = {q["name"]: q for q in profile["qos"]}
    qos = request.get("qos")
    if qos is None:
        if profile.get("default_qos"):
            qos = profile["default_qos"]
            notes.append(f"Using the site default QoS {qos}.")
        elif qos_by_name and profile.get("qos_required", True):
            names = partition["allowed_qos"] if partition else list(qos_by_name)
            if partition and not names:
                # An empty allowed_qos means the partition takes no explicit
                # QoS at all, so there is nothing to ask about.
                notes.append(no_qos_note(part_name))
            else:
                options = ", ".join(
                    f"{n} ({qos_by_name[n]['description']})" if qos_by_name[n].get("description") else n for n in names
                )
                ask("qos", "Which QoS should this job use? Options: " + options)
        elif qos_by_name:
            if partition and not partition["allowed_qos"]:
                notes.append(no_qos_note(part_name))
            else:
                notes.append("No QoS requested; the scheduler applies the partition's default QoS.")
    if qos is not None:
        if qos not in qos_by_name:
            errors.append(f"qos {qos!r} is not a listed QoS")
            qos = None
        elif partition and not partition["allowed_qos"]:
            errors.append(
                f"partition {part_name} takes no QoS; remove the qos field and let the scheduler assign one"
            )
            qos = None
        elif partition and qos not in partition["allowed_qos"]:
            errors.append(f"qos {qos!r} is not allowed on partition {part_name}: {', '.join(partition['allowed_qos'])}")

    if partition:
        if walltime_s is not None and walltime_s > parse_walltime(partition["max_walltime"]):
            errors.append(f"wall time {walltime} exceeds the {part_name} limit of {partition['max_walltime']}")
        if walltime_s is not None and qos in qos_by_name and qos_by_name[qos].get("max_walltime"):
            if walltime_s > parse_walltime(qos_by_name[qos]["max_walltime"]):
                errors.append(f"wall time {walltime} exceeds the {qos} QoS limit of {qos_by_name[qos]['max_walltime']}")
        if nodes and nodes > partition["max_nodes"]:
            errors.append(f"{nodes} nodes exceeds the {part_name} limit of {partition['max_nodes']}")
        fit_errors, fit_questions, fitting = check_fit(partition, facts, allow_any, partitions)
        errors += fit_errors
        questions += fit_questions
        if fitting:
            notes += fit_notes(partition, facts, fitting)
            if len(node_classes(partition)) > 1:
                notes.append(f"Node classes in {part_name} that fit this job: {', '.join(c['name'] for c in fitting)}.")
            better = [
                r for r in recommend_partitions(profile, facts, account_partitions)
                if r["partition"] != part_name and r["cost"] < partition_cost(partition, facts)
            ]
            if better:
                notes.append(
                    f"{better[0]['partition']} may cost less for this request ({better[0]['reason']}). "
                    "Offer it to the user; do not switch without asking."
                )

    # Job array.
    array = request.get("array")
    if array is not None:
        if not isinstance(array, dict):
            errors.append("array must be a mapping with spec and optional max_concurrent")
        else:
            try:
                n = count_array_tasks(array.get("spec"))
                if n > profile["policies"]["max_array_tasks"]:
                    errors.append(f"array has {n} tasks; the site limit is {profile['policies']['max_array_tasks']}")
            except ValueError as exc:
                errors.append(str(exc))
            mc = array.get("max_concurrent")
            if mc is not None and (not is_int(mc) or mc < 1):
                errors.append("array.max_concurrent must be an integer >= 1")

    # Dependency.
    dependency = request.get("dependency")
    if dependency is not None:
        if not isinstance(dependency, str):
            errors.append("dependency must be a string such as 'afterok:123456'")
        else:
            for part in re.split(r"[,?]", dependency):
                if not DEPENDENCY_RE.match(part) or part.split(":")[0] not in DEPENDENCY_TYPES:
                    errors.append(f"dependency {part!r} is not a recognized Slurm dependency")

    # Output paths.
    output = request.get("output")
    if not isinstance(output, dict):
        output = {}
    token = "%A_%a" if array is not None else "%j"
    for key in ("stdout", "stderr"):
        path = output.get(key)
        suffix = "out" if key == "stdout" else "err"
        if path is None:
            ask(f"output.{key}", f"Where should {key} go? Suggested: logs/%x-{token}.{suffix}")
            continue
        if not isinstance(path, str) or not safe_path_text(path):
            errors.append(f"output.{key} may contain only letters, digits, and '._/%@+=-' (write the literal username, not $USER)")
            continue
        if array is not None and not ("%A" in path and "%a" in path):
            errors.append(f"output.{key} must include %A and %a for job arrays so tasks do not overwrite each other")
        elif array is None and "%j" not in path:
            errors.append(f"output.{key} must include %j so reruns do not overwrite each other")
        if workdir is None and not path.startswith("/"):
            continue
        full = expand_path(path, workdir)
        if not under_allowed_root(full, roots):
            errors.append(f"output.{key} resolves to {full}, which is not under an allowed root")
            continue
        parent = posixpath.dirname(full)
        cmd = f"mkdir -p {parent}"
        if cmd not in prepare:
            prepare.append(cmd)
        if check_paths and not os.path.isdir(os.path.expandvars(parent)):
            errors.append(f"output directory {parent} does not exist; Slurm will not create it")

    # Environment.
    env = request.get("environment") or {}
    penv = profile["environment"]
    modules = env.get("modules") or []
    if not isinstance(modules, list) or not all(isinstance(m, str) and MODULE_RE.match(m) for m in modules):
        errors.append("environment.modules must be a list of module names")
    conda_env = env.get("conda_env")
    if conda_env is not None:
        if penv.get("conda_init") is None:
            errors.append("environment.conda_env is set but the site profile does not configure conda (environment.conda_init)")
        elif not isinstance(conda_env, str) or not CONDA_ENV_RE.match(conda_env):
            errors.append("environment.conda_env must be an environment name or absolute prefix path")
    container = env.get("container")
    if container is not None:
        image = container.get("image") if isinstance(container, dict) else None
        if penv.get("container_runtime") is None:
            errors.append("environment.container is set but the site profile does not allow containers")
        elif not isinstance(image, str) or not image.startswith("/") or not safe_path_text(image):
            errors.append("environment.container.image must be an absolute path to a local image file")
        elif not under_allowed_root(posixpath.normpath(image), roots):
            errors.append(f"container image {image} is not under an allowed root")
        elif check_paths and not os.path.isfile(os.path.expandvars(image)):
            errors.append(f"container image {image} does not exist")

    if prepare:
        notes.append("Slurm does not create output directories. Run the prepare commands before submitting.")

    status = "invalid" if errors else ("needs_input" if questions else "ready")
    return {
        "status": status,
        "errors": errors,
        "questions": questions,
        "notes": notes,
        "prepare": prepare,
        "resolved": {"account": account, "partition": part_name, "qos": qos, "constraint": features, "mode": mode},
        "recommendation": recommendation,
    }


EXIT_BY_STATUS = {
    "ready": EXIT_OK,
    "invalid": EXIT_INVALID,
    "needs_input": EXIT_NEEDS_INPUT,
    "config_error": EXIT_CONFIG_ERROR,
}


def load_and_validate(request_path, profile_path, check_paths=False):
    """Return (request, profile, report). request/profile are None on config errors."""
    try:
        request = load_yaml(request_path)
        profile = load_yaml(profile_path)
    except ConfigError as exc:
        return None, None, {"status": "config_error", "errors": [str(exc)], "questions": [], "notes": []}
    return request, profile, validate_request(request, profile, check_paths)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("request")
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE))
    parser.add_argument("--check-paths", action="store_true")
    args = parser.parse_args(argv)
    _, _, report = load_and_validate(args.request, args.profile, args.check_paths)
    emit(report)
    return EXIT_BY_STATUS[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
