# Research radar

[![CI](https://github.com/0xfrench75-rgb/research-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/0xfrench75-rgb/research-radar/actions/workflows/ci.yml)

Follow the researchers, labs and repos you care about. Get one digest when a paper's code ships, with a quick read on whether the release looks real and runnable. Papers still waiting on code are remembered, so you hear about it when the code lands weeks later.

Python 3.11 or newer. No dependencies, no accounts, no keys required.

## Try it in 10 seconds (no network)

```bash
git clone https://github.com/0xfrench75-rgb/research-radar && cd research-radar
python3 -m radar demo
```

The demo runs the whole pipeline on made-up sample data and prints a digest like this:

```
## Code released

- **Sparse Diffusion Policies for Low-Cost Arms** (arXiv 2612.00003; Ada Researcher, Chen Sample, ...; Dec 13)
  Code: ada-lab/sparse-policy. Read: **Looks runnable (8/10)**. Code linked by the authors on Hugging Face.
    + Has source code
    + Install files: pyproject.toml
    + README shows commands to run
    + README cites this paper

## Papers to watch (no code yet)

- **Hierarchical Planners Beat Foundation Policies on Warehouse Tasks** (arXiv 2612.00002; Dec 11)
  Code: example-lab/coming-soon-planner. Read: **Placeholder, no runnable code yet (1/10)**.
    - README says code is coming later
```

## Use it for real

```bash
pip install .                         # optional; gives you the `research-radar` command
research-radar init                   # writes watchlist.toml (or: python3 -m radar init)
# edit watchlist.toml: people, topics, GitHub accounts, repos, Bluesky handles
export GITHUB_TOKEN=...               # optional; raises GitHub's limit from 60 to 5,000 calls an hour
research-radar run                    # prints the digest and saves digests/YYYY-MM-DD.md
```

Each run shows only what's new and remembers the rest in `~/.research-radar/state.db`.

| Command | What it does |
| --- | --- |
| `research-radar run` | Check the watchlist and print what's new. `--all` shows seen items too, `--dry-run` remembers nothing, `--format json` for scripts. |
| `research-radar check 2401.12345` | Find a paper's code and read it. |
| `research-radar check https://github.com/owner/repo` | Read one repo. |
| `research-radar waiting` | Papers you're still waiting on code for. |
| `research-radar demo` | Offline demo on sample data. |

To post each digest to Slack or another chat, set `RADAR_WEBHOOK_URL` to an incoming webhook. To run it every morning: `0 8 * * * cd /path/to/research-radar && research-radar run`.

## Where it looks

| Source | What it gives | Notes |
| --- | --- | --- |
| arXiv | New papers by author, phrase or category | Free. Waits 3 seconds between calls, as arXiv's terms ask. |
| Hugging Face Papers | The GitHub repo authors attach to their paper; models that cite it; Daily Papers by keyword | Free, no key. |
| GitHub | New repos from accounts, new releases, repos that cite a paper | Free; a token raises the rate limit. |
| Bluesky | GitHub and arXiv links in posts from handles you follow | Free, no account. |
| X | Links from posts you paste into `x_inbox.txt` | X charges per post read, so handles aren't fetched. |

For each paper the radar looks for code in this order: a link in the abstract, the link the authors attached on Hugging Face, then a GitHub search for the arXiv id. The digest says which one it used, and flags search results as unconfirmed.

## The read on a release

The radar scores each repo out of 10 from what's in it: source code, install files, run commands in the README, released weights (or Hugging Face models citing the paper), evaluation notes, license, whether the README cites this paper, whether it's archived, and how many issues mention trouble reproducing results. It then says **Looks runnable**, **Partly there**, **Thin release**, or **Placeholder, no runnable code yet**.

This is a quick check of signals, not a reproduction. It can't tell you whether the paper's numbers hold. A paper whose only repo is a "code coming soon" placeholder stays under "Papers to watch" until real code appears.

## Project files

```
radar/
  cli.py               commands: run, check, waiting, demo, init
  pipeline.py          one run: gather, find code, keep what's new, check repos
  claimcheck.py        the read on a repo
  digest.py            Markdown, chat text and JSON output
  store.py             what you've seen, and papers waiting on code (SQLite)
  sources/             arxiv, huggingface, github, bluesky, x
  fixtures.py          offline client for the demo and tests
  demo_data/           made-up sample data
landing/index.html     one-page landing page (static)
PLAN.md                problem, who pays, hard part, next steps
RESEARCH.md            market, competitor and data source notes, with sources
```

## Tests

```bash
python3 -m unittest -v
```

The tests run offline against the sample data. CI runs them on Python 3.11 to 3.13.

## Notes

Research radar is not affiliated with or endorsed by arXiv, GitHub, Hugging Face or Bluesky. It links to arXiv for papers and doesn't store or serve PDFs. MIT licensed.
