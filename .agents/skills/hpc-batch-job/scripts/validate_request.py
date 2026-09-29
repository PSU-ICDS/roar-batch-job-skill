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
    is_int,
    is_number,
    load_yaml,
    parse_walltime,
)
from validate_profile import validate_profile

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
            "notes": ["The skill is not configured for this site. See references/customization-checklist.md."],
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
    account_names = [a["name"] for a in profile["accounts"]]
    account = request.get("account")
    if account is None:
        if profile.get("default_account"):
            account = profile["default_account"]
            notes.append(f"Using the site default account {account}.")
        else:
            ask("account", "Which account should be charged? Options: " + ", ".join(account_names))
    elif account not in account_names:
        errors.append(f"account {account!r} is not an allowed account: {', '.join(account_names)}")

    # Partition.
    partitions = {p["name"]: p for p in profile["partitions"]}
    part_name = request.get("partition")
    partition = None
    if part_name is None:
        options = ", ".join(f"{n} ({p['purpose']})" for n, p in partitions.items())
        ask("partition", f"Which partition should this job use? Options: {options}")
    elif part_name not in partitions:
        errors.append(f"partition {part_name!r} is not an allowed partition: {', '.join(partitions)}")
    else:
        partition = partitions[part_name]

    # QoS.
    qos_by_name = {q["name"]: q for q in profile["qos"]}
    qos = request.get("qos")
    if qos is None:
        if profile.get("default_qos"):
            qos = profile["default_qos"]
            notes.append(f"Using the site default QoS {qos}.")
        elif qos_by_name:
            options = partition["allowed_qos"] if partition else list(qos_by_name)
            ask("qos", "Which QoS should this job use? Options: " + ", ".join(options))
    if qos is not None:
        if qos not in qos_by_name:
            errors.append(f"qos {qos!r} is not a listed QoS")
            qos = None
        elif partition and qos not in partition["allowed_qos"]:
            errors.append(f"qos {qos!r} is not allowed on partition {part_name}: {', '.join(partition['allowed_qos'])}")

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

    walltime = res.get("walltime")
    walltime_s = None
    if walltime is None:
        limit = f" The partition limit is {partition['max_walltime']}." if partition else ""
        ask("resources.walltime", f"What is the expected wall time (HH:MM:SS or D-HH:MM:SS)?{limit}")
    else:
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

    gpus = res.get("gpus_per_node")
    if gpus is None:
        gpus = 0
    elif not is_int(gpus) or gpus < 0:
        errors.append("resources.gpus_per_node must be an integer >= 0")
        gpus = 0
    gpu_type = res.get("gpu_type")
    if gpus == 0 and gpu_type is not None:
        errors.append("resources.gpu_type is set but resources.gpus_per_node is 0")

    if partition:
        if walltime_s is not None and walltime_s > parse_walltime(partition["max_walltime"]):
            errors.append(f"wall time {walltime} exceeds the {part_name} limit of {partition['max_walltime']}")
        if walltime_s is not None and qos in qos_by_name and qos_by_name[qos].get("max_walltime"):
            if walltime_s > parse_walltime(qos_by_name[qos]["max_walltime"]):
                errors.append(f"wall time {walltime} exceeds the {qos} QoS limit of {qos_by_name[qos]['max_walltime']}")
        if nodes and nodes > partition["max_nodes"]:
            errors.append(f"{nodes} nodes exceeds the {part_name} limit of {partition['max_nodes']}")
        cpus_on_node = None
        if nodes and ntasks and cpus_per_task:
            cpus_on_node = math.ceil(ntasks / nodes) * cpus_per_task
            if cpus_on_node > partition["cpus_per_node"]:
                errors.append(
                    f"{cpus_on_node} CPUs per node (ceil(ntasks/nodes) x cpus_per_task) exceeds "
                    f"the {part_name} limit of {partition['cpus_per_node']}"
                )
        if memory_gb is not None and scope is not None:
            node_mem = memory_gb if scope == "per_node" else (memory_gb * cpus_on_node if cpus_on_node else None)
            if node_mem is not None and node_mem > partition["mem_gb_per_node"]:
                errors.append(
                    f"{node_mem:g} GB memory per node exceeds the {part_name} limit of {partition['mem_gb_per_node']:g} GB"
                )
        if gpus > 0:
            if partition["gpus_per_node"] == 0:
                gpu_parts = [n for n, p in partitions.items() if p["gpus_per_node"] > 0]
                errors.append(f"partition {part_name} has no GPUs; GPU partitions: {', '.join(gpu_parts) or 'none'}")
            elif gpus > partition["gpus_per_node"]:
                errors.append(f"{gpus} GPUs per node exceeds the {part_name} limit of {partition['gpus_per_node']}")
            if gpu_type is None:
                options = ", ".join(partition["gpu_types"] + ["any"])
                ask("resources.gpu_type", f"Which GPU type is needed? Options: {options}")
            elif gpu_type != "any" and gpu_type not in partition["gpu_types"]:
                errors.append(f"GPU type {gpu_type!r} is not available on {part_name}: {', '.join(partition['gpu_types']) or 'none'}")
        elif partition["gpus_per_node"] > 0:
            notes.append(f"Partition {part_name} has GPUs but this job requests none. Check site policy for CPU-only jobs on GPU partitions.")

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
        "resolved": {"account": account, "partition": part_name, "qos": qos, "mode": mode},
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
