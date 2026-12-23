"""Validate a science skill against a harness contract, and install it.

Two harnesses load the skills in this repo, and they do not agree on every
rule, so both are checked by name:

``dirgha``
    The agent runtime in ``Dirgha-AI/dirgha``. Contract transcribed from
    ``app_server/_upstream/core/skills/catalog.py`` at ``31da0ee``: ``SKILL.md``
    of at most 64 KiB opening with a YAML frontmatter mapping, a ``name`` of at
    most 64 characters matching ``^(?!.*--)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$``,
    a ``description`` of at most 1,000 characters, optional ``allowed-tools``.
    Source: ``MAX_SKILL_BYTES``, ``MAX_DESCRIPTION_CHARS``,
    ``_AGENT_SKILL_NAME_RE``, ``validate_skill_directory``.

``agent-skills``
    The portable Agent Skills layout read by Claude Code
    (``~/.claude/skills/<name>/SKILL.md``) and OpenCode
    (``~/.config/opencode/skills/<name>/SKILL.md`, which also discovers the
    Claude directory as a compatibility source): the directory is named for the
    skill and the description may run to 1,024 characters
    (``MAX_AGENT_SKILL_DESCRIPTION_CHARS``).

A skill that fails either profile is not installed into that harness.

    py tools/skill_harness.py --validate
    py tools/skill_harness.py --install claude,opencode
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

# --- dirgha/app_server/_upstream/core/skills/catalog.py @ 31da0ee -------------
NAME_RE = re.compile(r"^(?!.*--)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")
MAX_SKILL_BYTES = 64 * 1024
MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = {"dirgha": 1_000, "agent-skills": 1_024}
DIRGHA_KEYS = {"name", "description", "allowed-tools", "version", "license", "metadata"}

PROFILES = ("dirgha", "agent-skills")
PROFILE_OF = {"claude": "agent-skills", "opencode": "agent-skills", "dirgha": "dirgha"}
ROOTS = {
    "claude": Path.home() / ".claude" / "skills",
    "opencode": Path.home() / ".config" / "opencode" / "skills",
    "dirgha": Path.home() / ".config" / "dirgha" / "skills",
}

# Sections every science skill in this repo must carry: what it is for, the
# steps, what it refuses, and how it is measured.
REQUIRED_SECTIONS = ("## When to use", "## Workflow", "## Refusals", "## Eval")


class HarnessError(ValueError):
    pass


def parse_frontmatter(text: str, where: str = "SKILL.md") -> tuple[dict[str, str], str]:
    """Frontmatter mapping and body, for the subset of YAML skills use."""
    normalised = text.replace("\r\n", "\n")
    if not normalised.startswith("---\n"):
        raise HarnessError(f"{where}: SKILL.md must open with a YAML frontmatter block")
    end = normalised.find("\n---", 4)
    if end == -1:
        raise HarnessError(f"{where}: frontmatter block is not closed")
    meta: dict[str, str] = {}
    for line in normalised[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise HarnessError(f"{where}: frontmatter line without a key: {line!r}")
        meta[key.strip()] = value.strip().strip("'\"")
    return meta, normalised[end + 4 :]


def validate(skill_dir: Path, profile: str) -> list[str]:
    """Every rule ``profile`` imposes on ``skill_dir``, as error strings."""
    if profile not in PROFILES:
        return [f"unknown profile {profile!r} (have: {', '.join(PROFILES)})"]
    path = skill_dir / "SKILL.md"
    if not path.is_file():
        return [f"{path}: missing SKILL.md"]
    raw = path.read_bytes()
    errors: list[str] = []
    if len(raw) > MAX_SKILL_BYTES:
        errors.append(f"SKILL.md is {len(raw)} bytes, over the {MAX_SKILL_BYTES}-byte cap")
    try:
        meta, body = parse_frontmatter(raw.decode("utf-8"), str(path))
    except (HarnessError, UnicodeDecodeError) as exc:
        return [str(exc)]

    name = meta.get("name", "").strip()
    description = meta.get("description", "").strip()
    if not name:
        errors.append("frontmatter: name is required")
    else:
        if len(name) > MAX_NAME_CHARS:
            errors.append(f"frontmatter: name is {len(name)} characters, over {MAX_NAME_CHARS}")
        if not NAME_RE.fullmatch(name):
            errors.append(f"frontmatter: name {name!r} is not lowercase-hyphenated")
        if name != skill_dir.name:
            errors.append(f"frontmatter name {name!r} does not match directory {skill_dir.name!r}")
    if not description:
        errors.append("frontmatter: description is required")
    else:
        limit = MAX_DESCRIPTION_CHARS[profile]
        if len(description) > limit:
            errors.append(
                f"frontmatter: description is {len(description)} characters, over {limit} for {profile}"
            )
        if not description.lower().startswith("use when"):
            errors.append("frontmatter: description must open with 'Use when' (it is the trigger)")
    if profile == "dirgha":
        extra = sorted(set(meta) - DIRGHA_KEYS)
        if extra:
            errors.append(f"frontmatter: keys {extra} are not in the dirgha contract")
    for section in REQUIRED_SECTIONS:
        if section not in body:
            errors.append(f"body: missing section {section!r}")
    return errors


def install(skill_dir: Path, root: Path) -> Path:
    """Copy a skill into a harness root; returns the directory written."""
    errors = validate(skill_dir, PROFILE_OF.get(root.name, "agent-skills"))
    if errors:
        raise HarnessError(f"{skill_dir.name}: " + "; ".join(errors))
    dest = root / skill_dir.name
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(skill_dir / "SKILL.md", dest / "SKILL.md")
    if (skill_dir / "eval").is_dir():
        shutil.copytree(skill_dir / "eval", dest / "eval", dirs_exist_ok=True)
    return dest


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skill_harness", description=__doc__.splitlines()[0])
    parser.add_argument("--validate", action="store_true", help="check every skill against both profiles")
    parser.add_argument("--skill", default=None, help="one skill (default: every skill with an eval set)")
    parser.add_argument(
        "--all-skills",
        action="store_true",
        help="also check the backend-install skills that predate this contract",
    )
    parser.add_argument("--install", default=None, help="comma-separated harnesses: claude, opencode, dirgha")
    parser.add_argument("--root", default=None, help="install into this root instead of the harness default")
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    args = parser.parse_args(argv)

    if args.skill:
        names = [args.skill]
    else:
        keep = (
            (lambda path: (path / "SKILL.md").is_file())
            if args.all_skills
            else (lambda path: (path / "eval" / "cases.json").is_file())
        )
        names = sorted(path.name for path in SKILLS.iterdir() if keep(path))
    report: dict[str, object] = {"profiles": list(PROFILES), "skills": {}, "installs": []}
    failures = 0
    verdicts: dict[str, dict[str, list[str]]] = {}
    for name in names:
        verdicts[name] = {profile: validate(SKILLS / name, profile) for profile in PROFILES}
        report["skills"][name] = verdicts[name]  # type: ignore[index]
        for profile, errors in verdicts[name].items():
            failures += len(errors)

    if args.install:
        for harness in [item.strip() for item in args.install.split(",") if item.strip()]:
            root = Path(args.root).expanduser() if args.root else ROOTS.get(harness)
            if root is None:
                print(f"unknown harness {harness!r} (have: {', '.join(ROOTS)})", file=sys.stderr)
                return 2
            pattern = "dirgha" if harness == "dirgha" else "agent-skills"
            for name in names:
                errors = validate(SKILLS / name, pattern)
                if errors:
                    print(f"SKIP {harness}/{name}: {'; '.join(errors)}", file=sys.stderr)
                    failures += len(errors)
                    continue
                dest = install(SKILLS / name, root)
                entry = {"harness": harness, "skill": name, "path": str(dest), "sha256": digest(dest / "SKILL.md")}
                report["installs"].append(entry)  # type: ignore[union-attr]
                if not args.json:
                    print(f"INSTALL {harness}/{name} -> {dest}")

    if args.json:
        print(json.dumps(report, indent=2))
    elif not args.install:
        for name, profiles in verdicts.items():
            for profile, errors in profiles.items():
                print(f"{'PASS' if not errors else 'FAIL'} {name} [{profile}]")
                for error in errors:
                    print(f"  {error}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
