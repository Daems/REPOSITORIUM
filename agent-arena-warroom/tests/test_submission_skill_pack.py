"""Validate the okf_skill_lift submission candidate and its linter scripts."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "submissions" / "okf_skill_lift"
OKF_LINT = PACK / "okf-knowledge-packaging" / "scripts" / "okf_lint.py"
LEDGER_CHECK = PACK / "evidence-ledger-and-safety-gates" / "scripts" / "claim_ledger_check.py"

EXPECTED_SKILLS = {
    "okf-knowledge-packaging",
    "anti-flattening-creative-context",
    "evidence-ledger-and-safety-gates",
    "workflow-verification-loop",
}

FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n", re.S)


def skill_files() -> list[Path]:
    return sorted(PACK.glob("*/SKILL.md"))


def test_pack_exists():
    assert PACK.is_dir(), "submission pack missing"
    assert (PACK / "MANIFEST.yaml").is_file()


def test_manifest_lists_present_skills():
    manifest = yaml.safe_load((PACK / "MANIFEST.yaml").read_text())
    listed = set(manifest["skills"])
    assert listed == EXPECTED_SKILLS
    for name in listed:
        assert (PACK / name / "SKILL.md").is_file(), f"missing SKILL.md for {name}"


@pytest.mark.parametrize("path", skill_files(), ids=lambda p: p.parent.name)
def test_submission_skills_have_frontmatter(path: Path):
    text = path.read_text()
    m = FRONTMATTER.match(text)
    assert m, f"{path} missing YAML frontmatter"
    meta = yaml.safe_load(m.group(1))
    assert meta.get("name"), f"{path} frontmatter missing name"
    assert meta.get("description"), f"{path} frontmatter missing description"
    assert meta["name"] == path.parent.name


def test_okf_lint_runs(tmp_path: Path):
    """The shipped okf_lint.py must parse and run (it had a regex syntax bug)."""
    bundle = tmp_path / "okf"
    bundle.mkdir()
    (bundle / "a.md").write_text("---\ntype: concept\n---\n# A\n[b](b.md)\n")
    (bundle / "b.md").write_text("---\ntype: concept\n---\n# B\n")
    ok = subprocess.run([sys.executable, str(OKF_LINT), str(bundle)],
                        capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr

    (bundle / "c.md").write_text("# no frontmatter\n[x](missing.md)\n")
    bad = subprocess.run([sys.executable, str(OKF_LINT), str(bundle)],
                         capture_output=True, text=True)
    assert bad.returncode == 1
    assert "missing YAML frontmatter" in bad.stdout


def test_claim_ledger_check_runs(tmp_path: Path):
    good = tmp_path / "ok.md"
    good.write_text(
        "| Claim | Source/Derivation | Confidence | Verification |\n"
        "|---|---|---|---|\n"
        "| x | y | high | ran tests |\n"
    )
    ok = subprocess.run([sys.executable, str(LEDGER_CHECK), str(good)],
                        capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr

    bad = tmp_path / "bad.md"
    bad.write_text(
        "| Claim | Source/Derivation | Confidence | Verification |\n"
        "|---|---|---|---|\n"
        "| x |  | vague | |\n"
    )
    res = subprocess.run([sys.executable, str(LEDGER_CHECK), str(bad)],
                         capture_output=True, text=True)
    assert res.returncode == 1
    assert "weak confidence" in res.stdout
