#!/usr/bin/env python3
"""Validate a site profile for the hpc-batch-job skill.

Usage:
    python3 validate_profile.py [PROFILE]

PROFILE defaults to assets/site-profile.yaml. Prints a JSON report and exits
0 when the profile is valid, 1 when it is invalid, and 3 when it cannot be read.
Every unresolved REPLACE_WITH_ placeholder is an error.
"""

import argparse
import datetime
import sys

from hpc_common import (
    DEFAULT_PROFILE,
    EXIT_CONFIG_ERROR,
    EXIT_INVALID,
    EXIT_OK,
    ConfigError,
    emit,
    find_placeholders,
    is_int,
    is_number,
    is_placeholder,
    load_yaml,
    parse_walltime,
)

GPU_DIRECTIVES = {"gres", "gpus-per-node"}
CONTAINER_RUNTIMES = {"apptainer", "singularity"}


def validate_profile(profile):
    """Return a list of error strings; an empty list means the profile is valid."""
    errors = [f"unresolved placeholder at {p}" for p in find_placeholders(profile)]

    def check(cond, message, value=None):
        # Skip type checks on placeholders; they are already reported above.
        if not is_placeholder(value) and not cond:
            errors.append(message)

    def section(name):
        value = profile.get(name)
        if not isinstance(value, dict):
            errors.append(f"{name} must be a mapping")
            return {}
        return value

    check(profile.get("schema_version") == 1, "schema_version must be 1")

    unit = section("unit")
    for key in ("name", "owner", "support_contact"):
        v = unit.get(key)
        check(isinstance(v, str) and v.strip(), f"unit.{key} must be a non-empty string", v)
    v = unit.get("policy_last_verified")
    if isinstance(v, str) and not is_placeholder(v):
        try:
            datetime.date.fromisoformat(v)
        except ValueError:
            errors.append("unit.policy_last_verified must be a YYYY-MM-DD date")
    else:
        check(isinstance(v, datetime.date), "unit.policy_last_verified must be a YYYY-MM-DD date", v)

    sched = section("scheduler")
    check(sched.get("type") == "slurm", "scheduler.type must be 'slurm' (the only supported scheduler)")
    for key in ("version", "cluster"):
        v = sched.get(key)
        check(isinstance(v, (str, int, float)) and str(v).strip(), f"scheduler.{key} is required", v)

    accounts = profile.get("accounts")
    account_names = []
    if not isinstance(accounts, list) or not accounts:
        errors.append("accounts must be a non-empty list")
    else:
        for i, acct in enumerate(accounts):
            name = acct.get("name") if isinstance(acct, dict) else None
            check(isinstance(name, str) and name.strip(), f"accounts[{i}].name must be a non-empty string", name)
            account_names.append(name)
    default_account = profile.get("default_account")
    check(
        default_account is None or default_account in account_names,
        "default_account must be null or one of the listed accounts",
        default_account,
    )

    qos_list = profile.get("qos")
    qos_names = []
    if not isinstance(qos_list, list):
        errors.append("qos must be a list (use [] if the site has no QoS)")
    else:
        for i, q in enumerate(qos_list):
            if not isinstance(q, dict):
                errors.append(f"qos[{i}] must be a mapping")
                continue
            name = q.get("name")
            check(isinstance(name, str) and name.strip(), f"qos[{i}].name must be a non-empty string", name)
            qos_names.append(name)
            wt = q.get("max_walltime")
            if wt is not None and not is_placeholder(wt):
                try:
                    parse_walltime(wt)
                except ValueError as exc:
                    errors.append(f"qos[{i}].max_walltime: {exc}")
    default_qos = profile.get("default_qos")
    check(default_qos is None or default_qos in qos_names, "default_qos must be null or a listed qos", default_qos)

    partitions = profile.get("partitions")
    if not isinstance(partitions, list) or not partitions:
        errors.append("partitions must be a non-empty list")
        partitions = []
    seen = set()
    for i, p in enumerate(partitions):
        where = f"partitions[{i}]"
        if not isinstance(p, dict):
            errors.append(f"{where} must be a mapping")
            continue
        name = p.get("name")
        check(isinstance(name, str) and name.strip(), f"{where}.name must be a non-empty string", name)
        check(name not in seen, f"{where}.name {name!r} is duplicated", name)
        seen.add(name)
        wt = p.get("max_walltime")
        if not is_placeholder(wt):
            try:
                parse_walltime(wt)
            except ValueError as exc:
                errors.append(f"{where}.max_walltime: {exc}")
        for key in ("max_nodes", "cpus_per_node"):
            v = p.get(key)
            check(is_int(v) and v >= 1, f"{where}.{key} must be an integer >= 1", v)
        v = p.get("mem_gb_per_node")
        check(is_number(v) and v > 0, f"{where}.mem_gb_per_node must be a number > 0", v)
        v = p.get("gpus_per_node")
        check(is_int(v) and v >= 0, f"{where}.gpus_per_node must be an integer >= 0", v)
        types = p.get("gpu_types")
        check(
            isinstance(types, list) and all(isinstance(t, str) for t in types),
            f"{where}.gpu_types must be a list of strings",
        )
        allowed = p.get("allowed_qos")
        if not isinstance(allowed, list):
            errors.append(f"{where}.allowed_qos must be a list")
        else:
            for q in allowed:
                check(q in qos_names, f"{where}.allowed_qos entry {q!r} is not in qos", q)

    check(profile.get("gpu_directive") in GPU_DIRECTIVES, "gpu_directive must be 'gres' or 'gpus-per-node'")

    storage = section("storage")
    roots = storage.get("allowed_roots")
    if not isinstance(roots, list) or not roots:
        errors.append("storage.allowed_roots must be a non-empty list")
    else:
        for i, root in enumerate(roots):
            check(
                isinstance(root, str) and root.startswith("/"),
                f"storage.allowed_roots[{i}] must be an absolute path",
                root,
            )
    v = storage.get("scratch_root")
    check(v is None or (isinstance(v, str) and v.startswith("/")), "storage.scratch_root must be null or an absolute path", v)

    env = section("environment")
    for key in ("module_init", "conda_init"):
        v = env.get(key)
        check(v is None or isinstance(v, str), f"environment.{key} must be a string or null", v)
    check(isinstance(env.get("module_purge"), bool), "environment.module_purge must be true or false")
    v = env.get("container_runtime")
    check(v is None or v in CONTAINER_RUNTIMES, "environment.container_runtime must be apptainer, singularity, or null", v)

    cmds = section("commands")
    for key in ("submit", "cancel"):
        v = cmds.get(key)
        check(isinstance(v, str) and v.strip(), f"commands.{key} must be a non-empty string", v)
    v = cmds.get("test_only")
    check(v is None or isinstance(v, str), "commands.test_only must be a string or null", v)
    mon = cmds.get("monitor")
    check(
        isinstance(mon, list) and mon and all(isinstance(m, str) for m in mon),
        "commands.monitor must be a non-empty list of strings",
    )

    pol = section("policies")
    v = pol.get("max_array_tasks")
    check(is_int(v) and v >= 1, "policies.max_array_tasks must be an integer >= 1", v)
    check(isinstance(pol.get("allow_submission"), bool), "policies.allow_submission must be true or false")

    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("profile", nargs="?", default=str(DEFAULT_PROFILE))
    args = parser.parse_args(argv)
    try:
        profile = load_yaml(args.profile)
    except ConfigError as exc:
        emit({"status": "config_error", "profile": args.profile, "errors": [str(exc)]})
        return EXIT_CONFIG_ERROR
    errors = validate_profile(profile)
    emit({"status": "invalid" if errors else "valid", "profile": args.profile, "errors": errors})
    return EXIT_INVALID if errors else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
