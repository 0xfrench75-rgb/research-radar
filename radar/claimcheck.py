"""A quick read on whether a paper's code release looks real and runnable.

This is a heuristic from repo signals, not a reproduction. Running the code
and checking the numbers is the next product (see PLAN.md, "Later").

The score is built on published work (see docs/RESEARCH.md):

- The five items of the ML Code Completeness Checklist (Papers with Code, 2020):
  dependencies, training code, evaluation code, pretrained models, and results.
  In its NeurIPS 2019 sample, repos that ticked more items had more stars.
- Engineering signals that ML repos often lack and that reproduction studies
  point to: pinned dependency versions, tests and CI (Wolter et al., 2025;
  CORE-Bench, 2024, found unpinned dependencies a common reason agents fail).
- Caution flags that are shown but not scored, because they are weak evidence on
  their own: a one-shot code drop, and a fork-to-star ratio typical of inflated
  popularity. Stars are not scored at all, since they can be bought
  (He et al., ICSE 2026).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from radar.sources.github import RepoSnapshot

CODE_EXT = (
    ".py",
    ".ipynb",
    ".cpp",
    ".cc",
    ".cu",
    ".rs",
    ".go",
    ".js",
    ".ts",
    ".jl",
    ".java",
    ".c",
    ".h",
)
CODE_DIRS = {"src", "lib", "scripts", "models", "model", "train", "configs", "tools"}
INSTALL_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "environment.yml",
    "environment.yaml",
    "dockerfile",
    "package.json",
    "cargo.toml",
    "go.mod",
    "makefile",
    "uv.lock",
    "poetry.lock",
    "pixi.lock",
    "pipfile",
    "pipfile.lock",
    "pylock.toml",
}
# Files that pin exact versions of every dependency.
LOCK_FILES = {
    "uv.lock",
    "poetry.lock",
    "pixi.lock",
    "pipfile.lock",
    "pylock.toml",
    "conda-lock.yml",
    "dockerfile",
}
TEST_DIRS = {"tests", "test"}
PLACEHOLDER = re.compile(
    r"(code (?:will be|is) (?:released|available|coming)|coming soon|to be released|stay tuned|under construction)",
    re.IGNORECASE,
)
CODE_BLOCK = re.compile(r"```[\s\S]*?```")
RUN_CMD = re.compile(r"(python|bash|torchrun|accelerate|sh |pip install|make |uv run)", re.I)
TRAIN_FILE = re.compile(r"^(train|training|finetune|fine_tune|pretrain)([_.-]|$)", re.I)
EVAL_FILE = re.compile(r"^(eval|evaluate|evaluation|benchmark|bench)([_.-]|$)", re.I)
TRAIN_CMD = re.compile(r"\b(train|finetune|fine_tune|pretrain)\w*(\.py|\.sh)?\b", re.I)
EVAL_CMD = re.compile(r"\b(eval|evaluate|benchmark|reproduce)\w*(\.py|\.sh)?\b", re.I)
WEIGHTS = re.compile(
    r"(checkpoint|pretrained|weights|huggingface\.co|\.ckpt|\.pt\b|\.safetensors)", re.IGNORECASE
)
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
PINNED_LINE = re.compile(r"^[A-Za-z0-9_.\[\],-]+\s*===?\s*[\w.*+!-]+")

CHECKLIST = ("dependencies", "training", "evaluation", "pretrained models", "results")


@dataclass(slots=True)
class Signal:
    label: str
    good: bool | None  # True good, False bad, None neutral


@dataclass(slots=True)
class Assessment:
    repo: str
    url: str
    score: int
    verdict: str
    signals: list[Signal] = field(default_factory=list)
    checklist: dict[str, bool] = field(default_factory=dict)

    @property
    def headline(self) -> str:
        return f"{self.verdict} ({self.score}/10)"

    @property
    def checklist_summary(self) -> str:
        """For example 'ML code checklist 3/5: no training, no results'."""
        if not self.checklist:
            return ""
        missing = [item for item in CHECKLIST if not self.checklist.get(item)]
        done = len(CHECKLIST) - len(missing)
        tail = f": no {', no '.join(missing)}" if missing else ""
        return f"ML code checklist {done}/{len(CHECKLIST)}{tail}"


def pinned_share(requirements: str) -> float | None:
    """Share of requirement lines pinned with == (None if there are no requirement lines)."""
    lines = [
        line.split("#", 1)[0].strip()
        for line in requirements.splitlines()
        if line.strip() and not line.lstrip().startswith(("#", "-"))
    ]
    lines = [line for line in lines if line]
    if not lines:
        return None
    return sum(bool(PINNED_LINE.match(line)) for line in lines) / len(lines)


def has_results_table(readme: str) -> bool:
    """True if the README has a Markdown table with a number in its body, the usual results format."""
    lines = readme.splitlines()
    for i, line in enumerate(lines):
        if not TABLE_RULE.match(line):
            continue
        for row in lines[i + 1 :]:
            if "|" not in row:
                break
            if re.search(r"\d", row):
                return True
    return False


def _code_blocks(readme: str) -> str:
    return "\n".join(CODE_BLOCK.findall(readme))


def assess(snap: RepoSnapshot, now: datetime | None = None) -> Assessment:
    now = now or datetime.now(UTC)
    if snap.missing:
        return Assessment(
            snap.repo,
            snap.url,
            0,
            "Link is dead or the repo is private",
            [Signal("GitHub returned not found", False)],
        )

    names = [n.lower() for n in snap.top_level]
    readme = snap.readme or ""
    blocks = _code_blocks(readme)
    signals: list[Signal] = []
    score = 0

    has_code = any(n.endswith(CODE_EXT) for n in names) or any(n in CODE_DIRS for n in names)
    install = sorted(n for n in names if n in INSTALL_FILES)
    placeholder = bool(PLACEHOLDER.search(readme)) and not has_code
    share = pinned_share(snap.requirements) if snap.requirements else None
    locks = sorted(n for n in names if n in LOCK_FILES)
    pinned = bool(locks) or (share is not None and share >= 0.8)
    training = any(TRAIN_FILE.match(n) for n in names) or bool(TRAIN_CMD.search(blocks))
    evaluation = any(EVAL_FILE.match(n) for n in names) or bool(EVAL_CMD.search(blocks))
    weights = bool(WEIGHTS.search(readme)) or snap.hf_linked_models > 0
    results = has_results_table(readme)
    has_tests = any(n in TEST_DIRS for n in names)
    checklist = {
        "dependencies": bool(install),
        "training": has_code and training,
        "evaluation": has_code and evaluation,
        "pretrained models": weights,
        "results": results,
    }

    if has_code:
        score += 1
        signals.append(Signal("Has source code", True))
    else:
        signals.append(Signal("No source code at the top level", False))
    if install:
        score += 1
        signals.append(Signal(f"Install files: {', '.join(install)}", True))
    else:
        signals.append(Signal("No install or dependency file", False))
    if pinned:
        score += 1
        why = ", ".join(locks) if locks else "requirements.txt pins exact versions"
        signals.append(Signal(f"Dependency versions pinned ({why})", True))
    elif share is not None:
        signals.append(Signal(f"Only {share:.0%} of requirements.txt pins a version", None))
    if RUN_CMD.search(blocks):
        score += 1
        signals.append(Signal("README shows commands to run", True))
    if checklist["training"]:
        score += 1
        signals.append(Signal("Training code or command", True))
    if checklist["evaluation"]:
        score += 1
        signals.append(Signal("Evaluation code or command", True))
    if weights:
        score += 1
        where = []
        if WEIGHTS.search(readme):
            where.append("mentioned in README")
        if snap.hf_linked_models:
            n = snap.hf_linked_models
            where.append(
                f"{n} model{'s' if n != 1 else ''} on Hugging Face cite{'' if n != 1 else 's'} the paper"
            )
        signals.append(Signal(f"Released weights or checkpoints ({'; '.join(where)})", True))
    if results:
        score += 1
        signals.append(Signal("README has a results table", True))
    if snap.license:
        score += 1
        signals.append(Signal(f"License: {snap.license}", True))
    else:
        signals.append(Signal("No license", None))
    if has_tests or snap.ci_workflows:
        score += 1
        parts = (["tests folder"] if has_tests else []) + (
            [f"CI ({len(snap.ci_workflows)} workflow{'s' if len(snap.ci_workflows) != 1 else ''})"]
            if snap.ci_workflows
            else []
        )
        signals.append(Signal(f"Has {' and '.join(parts)}", True))
    if placeholder:
        signals.append(Signal("README says code is coming later", False))
    if snap.archived:
        score -= 2
        signals.append(Signal("Repo is archived", False))
    if snap.repro_issue_count >= 3:
        score -= 1
        signals.append(
            Signal(f"{snap.repro_issue_count} issues mention reproducing results", False)
        )
    elif snap.repro_issue_count:
        signals.append(
            Signal(f"{snap.repro_issue_count} issue(s) mention reproducing results", None)
        )
    signals += caution_signals(snap, now)

    score = max(0, min(10, score))
    if placeholder or (not has_code and score <= 2):
        verdict = "Placeholder, no runnable code yet"
    elif score >= 8:
        verdict = "Looks runnable"
    elif score >= 5:
        verdict = "Partly there"
    else:
        verdict = "Thin release"
    return Assessment(snap.repo, snap.url, score, verdict, signals, checklist)


def caution_signals(snap: RepoSnapshot, now: datetime) -> list[Signal]:
    """Flags worth a second look. Shown as neutral and not scored: each is weak evidence alone."""
    out: list[Signal] = []
    if snap.pushed_at and (now - snap.pushed_at).days > 180:
        out.append(Signal(f"No pushes for {(now - snap.pushed_at).days} days", None))
    if (
        snap.created_at
        and snap.pushed_at
        and now - snap.created_at > timedelta(days=14)
        and snap.pushed_at - snap.created_at < timedelta(days=1)
    ):
        out.append(Signal("One code drop: no pushes after its first day", None))
    if snap.stars >= 100 and snap.forks > snap.stars / 2:
        out.append(
            Signal(
                f"Unusually many forks for its stars ({snap.forks} on {snap.stars}); "
                "popularity may be inflated",
                None,
            )
        )
    return out
