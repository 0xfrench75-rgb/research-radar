# Changelog

## 0.2.1

- arXiv links from Hugging Face and alphaXiv pages, old-style ids and versions now count as one paper; repo links are matched without regard to case.
- The read shows a tests folder or CI as a good sign (not scored yet) and notes why stars are never scored.
- RESEARCH.md: evidence behind the read (code completeness checklist, engineering habits, fake stars, agent reproduction rates).

## 0.2.0 (2026-12-15)

- Hugging Face Papers as a code source: uses the GitHub link authors attach to their paper before falling back to GitHub search, and counts Hugging Face models that cite the paper as a sign weights were released.
- Hugging Face Daily Papers: watch keywords with an upvote threshold.
- Bluesky: scan public posts from handles you follow for GitHub and arXiv links (free, no account).
- Papers without code are remembered and re-checked on later runs for up to 60 days, so you hear when code ships even after the paper leaves the lookback window. `research-radar waiting` lists them.
- The read now checks the repo is about this paper (README cites the arXiv id or title) and shows where the code link came from.
- JSON output (`--format json`).
- Packaging (`pip install .` gives a `research-radar` command), MIT license, GitHub Actions CI.
- RESEARCH.md: market, data source and competitor notes.

## 0.1.0 (2026-12-15)

- First prototype: arXiv and GitHub sources, X inbox, repo read, Markdown digest, chat webhook, offline demo.
