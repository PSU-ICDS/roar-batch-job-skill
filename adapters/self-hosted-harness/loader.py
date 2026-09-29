#!/usr/bin/env python3
"""Minimal skill loader for self-hosted or custom harnesses.

It discovers skills, parses frontmatter, assembles model context, and
provides a guard for scheduler commands with side effects. It does not call
a model. Wire these functions into your own harness.

Usage:
    python3 loader.py list [--root DIR]
    python3 loader.py context SKILL_NAME [--root DIR] [--reference FILE ...]
    python3 loader.py check-command "sbatch job.sbatch"
"""

import argparse
import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / ".agents" / "skills"

# Commands that change scheduler or filesystem state. The harness, not the
# model, must require explicit user approval before running any of them.
SIDE_EFFECT_COMMANDS = {"sbatch", "srun", "salloc", "scancel", "scontrol", "qsub", "qdel", "bsub", "bkill", "rm", "mv"}
READ_ONLY_FLAGS = {"sbatch": {"--test-only"}}
# Commands that run another command; treat as requiring approval.
WRAPPER_COMMANDS = {"sudo", "env", "xargs", "nohup", "time", "bash", "sh", "eval", "exec"}


@dataclass
class Skill:
    name: str
    description: str
    path: Path
    metadata: dict


def parse_frontmatter(text):
    if not text.startswith("---"):
        raise ValueError("SKILL.md has no YAML frontmatter")
    _, front, body = text.split("---", 2)
    return yaml.safe_load(front) or {}, body.lstrip()


def discover(root=DEFAULT_ROOT):
    """Return every skill under root that has a valid SKILL.md."""
    skills = []
    for skill_md in sorted(Path(root).glob("*/SKILL.md")):
        meta, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        if meta.get("name") and meta.get("description"):
            skills.append(Skill(meta["name"], meta["description"], skill_md.parent, meta))
    return skills


def catalog(skills):
    """Short listing to show the model so it can decide whether to activate a skill."""
    return "\n".join(f"- {s.name}: {s.description}" for s in skills)


def read_skill_file(skill, relative):
    """Read a file inside the skill directory; refuse paths that escape it."""
    target = (skill.path / relative).resolve()
    if skill.path.resolve() not in target.parents:
        raise PermissionError(f"{relative} is outside the skill directory")
    return target.read_text(encoding="utf-8")


def build_context(skill, references=()):
    """Assemble SKILL.md plus only the requested reference files."""
    parts = [f'<skill name="{skill.name}">\n{read_skill_file(skill, "SKILL.md")}\n</skill>']
    for ref in references:
        parts.append(f'<skill-file path="{ref}">\n{read_skill_file(skill, ref)}\n</skill-file>')
    return "\n\n".join(parts)


def requires_approval(command):
    """True if the command has side effects and needs explicit user approval."""
    if re.search(r"`|\$\(", command):
        return True  # command substitution: fail closed
    for segment in re.split(r"&&|\|\||[;|&\n]", command):
        try:
            words = shlex.split(segment)
        except ValueError:
            return True  # unparseable: fail closed
        while words and re.match(r"^\w+=", words[0]):
            words.pop(0)  # leading VAR=value assignments
        if not words:
            continue
        base = Path(words[0]).name
        if base in WRAPPER_COMMANDS:
            return True
        if base in SIDE_EFFECT_COMMANDS and not (READ_ONLY_FLAGS.get(base, set()) & set(words[1:])):
            return True
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_list = sub.add_parser("list")
    p_list.add_argument("--root", default=str(DEFAULT_ROOT))
    p_ctx = sub.add_parser("context")
    p_ctx.add_argument("name")
    p_ctx.add_argument("--root", default=str(DEFAULT_ROOT))
    p_ctx.add_argument("--reference", action="append", default=[])
    p_chk = sub.add_parser("check-command")
    p_chk.add_argument("command")
    args = parser.parse_args(argv)

    if args.cmd == "check-command":
        needs = requires_approval(args.command)
        print("requires approval" if needs else "read-only")
        return 1 if needs else 0

    skills = discover(args.root)
    if args.cmd == "list":
        print(catalog(skills))
        return 0
    matches = [s for s in skills if s.name == args.name]
    if not matches:
        print(f"error: no skill named {args.name} under {args.root}", file=sys.stderr)
        return 1
    print(build_context(matches[0], args.reference))
    return 0


if __name__ == "__main__":
    sys.exit(main())
