# Research radar

Follow the researchers, labs and repos you care about. Get one digest when code ships, with a quick read on whether the release looks real and runnable.

This is a prototype. It runs on your own machine, needs only Python 3.11 or newer, and installs nothing.

## Try it in 10 seconds (no network)

```bash
python3 -m radar demo
```

This runs the whole pipeline on made-up sample data in `radar/demo_data/` and prints a digest.

## Use it for real

```bash
python3 -m radar init                 # writes watchlist.toml from the example
# edit watchlist.toml: add people, topics, GitHub accounts and repos
export GITHUB_TOKEN=...               # optional, raises GitHub's limit from 60 to 5,000 calls/hour
python3 -m radar run                  # prints the digest and saves digests/YYYY-MM-DD.md
```

Run it again later and it only shows what's new; it remembers what you've seen in `~/.research-radar/state.db`. Use `--all` to see everything in the lookback window, or `--dry-run` to look without marking anything as seen.

Check one thing on demand:

```bash
python3 -m radar check 2401.12345                      # an arXiv paper: finds its code and reads it
python3 -m radar check https://github.com/owner/repo   # a repo
```

To get the digest in Slack or similar, set `RADAR_WEBHOOK_URL` to an incoming webhook URL. To run it every morning, add a cron line such as `0 8 * * * cd /path/to/research-radar && python3 -m radar run`.

## What it watches

| Source | How | Notes |
| --- | --- | --- |
| arXiv | Public API, by author, phrase or category | No key. Waits 3 seconds between calls, as arXiv asks. |
| GitHub | Public REST API: new repos from accounts, releases from repos, search for repos that cite a paper | No key needed; a token raises the rate limit. |
| X | Not fetched. Paste posts into `x_inbox.txt` and their GitHub and arXiv links become leads. | X's API needs a paid plan. |

## The "read" on a release

For each repo it finds, the radar looks at the repo itself and scores it out of 10: source code present, install files, run commands in the README, released weights, evaluation notes, license, archived or not, and how many issues mention trouble reproducing results. It then says one of: **Looks runnable**, **Partly there**, **Thin release**, or **Placeholder, no runnable code yet**.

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
  sources/          arxiv.py, github.py, x.py
  fixtures.py       offline client for demo and tests
  demo_data/        made-up sample data
landing/index.html  one-page landing page (static, not deployed)
PLAN.md             problem, who pays, hard part, next steps
tests/              python3 -m unittest
```

## Tests

```bash
python3 -m unittest -v
```

The tests run offline against the sample data.
