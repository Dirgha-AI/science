"""Science skills: eval sets, and the two harness contracts they install into.

These tests are the gate for SCI-04. A skill that does not pass its own eval
set, or that fails either harness contract, is not shippable.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from skill_evals import run_skill, skill_names  # noqa: E402
from skill_harness import PROFILES, SKILLS, install, parse_frontmatter, validate  # noqa: E402

SCIENCE_SKILLS = [
    "literature-triage",
    "dataset-curation",
    "repro-package",
    "referee-response",
    "figure-integrity",
]


def test_the_five_science_skills_ship_with_eval_sets() -> None:
    assert sorted(skill_names()) == sorted(SCIENCE_SKILLS)


@pytest.mark.parametrize("skill", SCIENCE_SKILLS)
def test_skill_eval_set_passes(skill: str) -> None:
    result = run_skill(skill)
    assert result["cases"], f"{skill} has no cases"
    for case in result["cases"]:
        assert case["ok"], f"{skill}/{case['id']}: " + "; ".join(case["failures"])


@pytest.mark.parametrize("skill", SCIENCE_SKILLS)
@pytest.mark.parametrize("profile", PROFILES)
def test_skill_matches_the_harness_contract(skill: str, profile: str) -> None:
    assert validate(SKILLS / skill, profile) == []


def test_dirgha_profile_rejects_a_bad_skill(tmp_path: Path) -> None:
    skill = tmp_path / "bad-skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: Bad_Name\ndescription: no trigger here\n---\n\n"
        "## When to use\n## Workflow\n## Refusals\n## Eval\n",
        encoding="utf-8",
    )
    errors = validate(skill, "dirgha")
    assert any("lowercase-hyphenated" in error for error in errors)
    assert any("does not match directory" in error for error in errors)
    assert any("must open with 'Use when'" in error for error in errors)


def test_missing_sections_fail_both_profiles(tmp_path: Path) -> None:
    skill = tmp_path / "no-sections"
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: no-sections\ndescription: Use when testing.\n---\n\nNo sections.\n",
        encoding="utf-8",
    )
    for profile in PROFILES:
        errors = validate(skill, profile)
        assert sum("missing section" in error for error in errors) == 4


def test_install_writes_both_harness_layouts(tmp_path: Path) -> None:
    source = SKILLS / "figure-integrity"
    for harness in ("claude", "opencode"):
        dest = install(source, tmp_path / harness)
        assert dest == tmp_path / harness / "figure-integrity"
        assert (dest / "SKILL.md").is_file()
        assert (dest / "eval" / "cases.json").is_file()
        meta, _ = parse_frontmatter((dest / "SKILL.md").read_text(encoding="utf-8"))
        assert meta["name"] == "figure-integrity"
