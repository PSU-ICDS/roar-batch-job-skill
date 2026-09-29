"""Shared helpers for the hpc-batch-job skill scripts.

These scripts make no network calls and never submit, cancel, or delete jobs.
"""

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - depends on the environment
    print(
        "error: PyYAML is required. Install it with `python3 -m pip install pyyaml`.",
        file=sys.stderr,
    )
    sys.exit(3)

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PROFILE = SKILL_DIR / "assets" / "site-profile.yaml"
PLACEHOLDER = "REPLACE_WITH_"

# Exit codes shared by all scripts.
EXIT_OK = 0
EXIT_INVALID = 1
EXIT_NEEDS_INPUT = 2
EXIT_CONFIG_ERROR = 3

_WALLTIME_RE = re.compile(r"^(?:(\d+)-)?(\d{1,2}):(\d{2}):(\d{2})$")


class ConfigError(Exception):
    """A file could not be read or parsed."""


def load_yaml(path):
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"file not found: {path}")
    try:
        with path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise ConfigError(f"could not parse YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a YAML mapping at the top level")
    return data


def is_placeholder(value):
    return isinstance(value, str) and PLACEHOLDER in value


def find_placeholders(obj, prefix=""):
    """Return the dotted key paths of every unresolved placeholder in obj."""
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            found += find_placeholders(value, f"{prefix}.{key}" if prefix else str(key))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            found += find_placeholders(value, f"{prefix}[{i}]")
    elif is_placeholder(obj):
        found.append(prefix)
    return found


def parse_walltime(value):
    """Parse HH:MM:SS or D-HH:MM:SS into seconds. Raise ValueError otherwise."""
    if not isinstance(value, str):
        raise ValueError(f"wall time must be a quoted string, got {value!r}")
    m = _WALLTIME_RE.match(value.strip())
    if not m:
        raise ValueError(f"wall time {value!r} must use HH:MM:SS or D-HH:MM:SS")
    days, hours, minutes, seconds = (int(g) if g else 0 for g in m.groups())
    if minutes > 59 or seconds > 59:
        raise ValueError(f"wall time {value!r} has minutes or seconds above 59")
    if days == 0 and hours == 0 and minutes == 0 and seconds == 0:
        raise ValueError("wall time must be greater than zero")
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def skill_version():
    """Read metadata.skill_version from SKILL.md frontmatter."""
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "unknown"
    meta = yaml.safe_load(parts[1]) or {}
    return str((meta.get("metadata") or {}).get("skill_version", "unknown"))


def emit(report):
    print(json.dumps(report, indent=2, default=str))
