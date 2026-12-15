"""A quick read on whether a paper's code release looks real and runnable.

This is a heuristic from repo signals, not a reproduction. Running the code
and checking the numbers is the next product (see PLAN.md, "Later").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from radar.sources.github import RepoSnapshot

CODE_EXT = (".py", ".ipynb", ".cpp", ".cc", ".cu", ".rs", ".go", ".js", ".ts", ".jl", ".java", ".c", ".h")
CODE_DIRS = {"src", "lib", "scripts", "models", "model", "train", "configs", "tools"}
INSTALL_FILES = {
    "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg", "environment.yml", "environment.yaml",
    "dockerfile", "package.json", "cargo.toml", "go.mod", "makefile", "uv.lock", "poetry.lock",
}
PLACEHOLDER = re.compile(
    r"(code (?:will be|is) (?:released|available|coming)|coming soon|to be released|stay tuned|under construction)",
    re.IGNORECASE,
)
RUN_CMD = re.compile(r"```[\s\S]*?(python|bash|torchrun|accelerate|sh |pip install|make )[\s\S]*?```", re.IGNORECASE)
WEIGHTS = re.compile(r"(checkpoint|pretrained|weights|huggingface\.co|\.ckpt|\.pt\b|\.safetensors)", re.IGNORECASE)
EVAL = re.compile(r"(evaluat|reproduc|benchmark|results)", re.IGNORECASE)


@dataclass
class Signal:
    label: str
    good: bool | None  # True good, False bad, None neutral


@dataclass
class Assessment:
    repo: str
    url: str
    score: int
    verdict: str
    signals: list[Signal] = field(default_factory=list)

    @property
    def headline(self) -> str:
        return f"{self.verdict} ({self.score}/10)"


def _cites(readme: str, arxiv_id: str, title: str) -> bool:
    text = " ".join(readme.lower().split())
    short_title = " ".join(title.lower().split())[:40]
    return arxiv_id in text or (len(short_title) >= 20 and short_title in text)


def assess(snap: RepoSnapshot, now: datetime | None = None, arxiv_id: str | None = None, title: str = "",
           linked_models: int = 0) -> Assessment:
    """Score a repo. Pass the paper's arXiv id and title to check the repo is about that paper,
    and the number of Hugging Face models that cite the paper as a sign weights were released."""
    now = now or datetime.now(timezone.utc)
    if snap.missing:
        return Assessment(snap.repo, snap.url, 0, "Link is dead or the repo is private",
                          [Signal("GitHub returned not found", False)])

    names = [n.lower() for n in snap.top_level]
    readme = snap.readme or ""
    signals: list[Signal] = []
    score = 0

    has_code = any(n.endswith(CODE_EXT) for n in names) or any(n in CODE_DIRS for n in names)
    has_install = sorted(n for n in names if n in INSTALL_FILES)
    placeholder = bool(PLACEHOLDER.search(readme)) and not has_code

    if has_code:
        score += 3
        signals.append(Signal("Has source code", True))
    else:
        signals.append(Signal("No source code at the top level", False))
    if has_install:
        score += 2
        signals.append(Signal(f"Install files: {', '.join(has_install)}", True))
    else:
        signals.append(Signal("No install or dependency file", False))
    if RUN_CMD.search(readme):
        score += 2
        signals.append(Signal("README shows commands to run", True))
    if WEIGHTS.search(readme):
        score += 1
        signals.append(Signal("Mentions released weights or checkpoints", True))
    elif linked_models:
        score += 1
    if linked_models:
        signals.append(Signal(f"{linked_models} Hugging Face model(s) cite this paper", True))
    if EVAL.search(readme):
        score += 1
        signals.append(Signal("README covers evaluation or results", True))
    checks = [n for n in names if n in {"tests", "test"}] + ([".github (CI)"] if ".github" in names else [])
    if checks:
        # Not scored yet: a sign of care that reproductions often lack (Wolter et al., 2025).
        signals.append(Signal(f"Has tests or CI: {', '.join(checks)}", True))
    if snap.license:
        score += 1
        signals.append(Signal(f"License: {snap.license}", True))
    else:
        signals.append(Signal("No license", None))
    if placeholder:
        signals.append(Signal("README says code is coming later", False))
    if arxiv_id:
        if _cites(readme, arxiv_id, title):
            score += 1
            signals.append(Signal("README cites this paper", True))
        else:
            signals.append(Signal("README doesn't mention this paper", False))
    if snap.stars:
        # Shown, never scored: stars can be bought (He et al., ICSE 2026).
        signals.append(Signal(f"{snap.stars:,} stars", None))
    if snap.archived:
        score -= 2
        signals.append(Signal("Repo is archived", False))
    if snap.repro_issue_count >= 3:
        score -= 1
        signals.append(Signal(f"{snap.repro_issue_count} issues mention reproducing results", False))
    elif snap.repro_issue_count:
        signals.append(Signal(f"{snap.repro_issue_count} issue(s) mention reproducing results", None))
    if snap.pushed_at and (now - snap.pushed_at).days > 180:
        signals.append(Signal(f"No pushes for {(now - snap.pushed_at).days} days", None))

    score = max(0, min(10, score))
    if placeholder or (not has_code and score <= 2):
        verdict = "Placeholder, no runnable code yet"
    elif score >= 8:
        verdict = "Looks runnable"
    elif score >= 5:
        verdict = "Partly there"
    else:
        verdict = "Thin release"
    return Assessment(snap.repo, snap.url, score, verdict, signals)
