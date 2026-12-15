# Research radar

Follow the researchers, labs and repos you care about. Get one digest when code ships, with a quick read on whether the release looks real and runnable.

This is a prototype. It runs on your own machine and needs only Python 3.11 or newer: no third-party packages at run time.

## Install

```bash
python3 -m pip install -e .          # adds the `radar` command
```

Or skip installing and use `python3 -m radar` in place of `radar` below.

## Try it in 10 seconds (no network)

```bash
radar demo
```

This runs the whole pipeline on made-up sample data in `radar/demo_data/` and prints a digest.

## Use it for real

```bash
radar init                 # writes watchlist.toml from the example
# edit watchlist.toml: add people, topics, GitHub accounts and repos
export GITHUB_TOKEN=...    # optional, raises GitHub's limit from 60 to 5,000 calls/hour
radar run                  # prints the digest and saves digests/YYYY-MM-DD.md
```

Run it again later and it only shows what's new; it remembers what you've seen in `~/.research-radar/state.db`. Use `--all` to see everything in the lookback window, or `--dry-run` to look without marking anything as seen.

Check one thing on demand:

```bash
radar check 2401.12345                               # an arXiv paper: finds its code and reads it
radar check https://huggingface.co/papers/2401.12345 # same, from a Hugging Face or alphaXiv link
radar check https://github.com/owner/repo            # a repo
```

To get the digest in Slack or similar, set `RADAR_WEBHOOK_URL` to an incoming webhook URL. To run it every morning, add a cron line such as `0 8 * * * cd /path/to/research-radar && python3 -m radar run`.

The example watchlist is `radar/watchlist.example.toml`.

## What it watches

| Source | How | Notes |
| --- | --- | --- |
| arXiv | Public API, by author, phrase or category | No key. Waits 3 seconds between calls, as arXiv asks. |
| Hugging Face Papers | Public API: the GitHub repo attached to a paper's page, and models on the Hub that cite it | No key. Used before GitHub search; turn off with `hf_papers = false`. |
| GitHub | Public REST API: new repos from accounts, releases from repos, search for repos that cite a paper | No key needed; a token raises the rate limit. |
| X | Not fetched. Paste posts into `x_inbox.txt` and their GitHub and arXiv links become leads. | X's API needs a paid plan. |

## The "read" on a release

For each repo it finds, the radar looks at the repo itself and scores it out of 10, one point each for: source code, an install or dependency file, pinned dependency versions, run commands in the README, training code, evaluation code, released weights (in the README or models on Hugging Face that cite the paper), a results table, a license, and tests or CI. An archived repo or many issues about reproducing results take points off. It then says one of: **Looks runnable**, **Partly there**, **Thin release**, or **Placeholder, no runnable code yet**, and shows the five items of the ML Code Completeness Checklist (dependencies, training, evaluation, weights, results) that the repo has.

Stars are not scored, because they can be bought. Two cautions are shown but not scored: a repo with no pushes after its first day, and one with unusually many forks for its stars. Why these signals: `docs/RESEARCH.md`.

This is a quick check of signals, not a reproduction. It can't tell you whether the paper's numbers hold. Running the code and checking the numbers is the planned next product (see `PLAN.md`).

A paper whose only repo is a "code coming soon" placeholder stays under "Papers to watch", and you get a new alert when real code lands.

## Layout

```
radar/
  cli.py            commands: run, check, demo, init
  pipeline.py       one run: gather, keep what's new, check repos
  claimcheck.py     the read on a repo
  digest.py         Markdown digest and short chat text
  store.py          remembers what you've seen (SQLite)
  sources/          arxiv.py, github.py, hf_papers.py, x.py
  fixtures.py       offline client for demo and tests
  demo_data/        made-up sample data
  watchlist.example.toml
landing/index.html  one-page landing page (static, not deployed)
docs/RESEARCH.md    competitors, the research behind the read, open questions
PLAN.md             problem, who pays, hard part, next steps
tests/              offline tests
```

## Development

```bash
python3 -m pip install -e ".[dev]"   # ruff and pytest
ruff check .                         # lint
ruff format .                        # format
python3 -m unittest discover -v      # tests (pytest works too)
```

The tests run offline against the sample data and small stubs; nothing touches the network. CI (`.github/workflows/ci.yml`) runs the same lint, format check and tests on Python 3.11 to 3.13.
