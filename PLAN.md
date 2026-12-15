# Research radar: plan

Status: working prototype, one user (Gin). A first desk review of competitors and research is in `docs/RESEARCH.md`; no buyer has been interviewed yet, so every claim about buyers and pricing below is still a hypothesis to test.

## Problem

People who follow AI research can't keep up with it. Papers land daily on arXiv, code lands on GitHub days or weeks later (or never), and announcements happen on X. Finding out that a paper's code is finally out, and whether it is real code or a "coming soon" README, takes manual checking across three places.

## What the product does

1. You list the people, labs, topics and repos you care about.
2. The radar checks arXiv, GitHub and (later) X on a schedule.
3. You get one digest: new code releases first, papers still waiting on code next, then new repos and releases.
4. Every release comes with a short read on whether it looks runnable.

## Who pays (hypotheses)

- **AI engineers and research teams** who need to know when a method they care about becomes usable. Hypothesis: individuals pay a small monthly fee; teams pay per seat.
- **Investors doing diligence** on AI startups and labs. Hypothesis: they pay more, for alerts on specific companies and for the "does the claim hold up" read.
- **Lab and company teams** tracking competitors. Hypothesis: same as investors.

None of these has been tested. The first test is whether Gin keeps using it daily, then whether five people outside the project would pay.

## Hard part

Free digests and paper feeds already exist (Semantic Scholar alerts, Scholar Inbox, Hugging Face Papers, release trackers such as NewReleases; see `docs/RESEARCH.md`). None of them, as far as the desk review found, alerts on code releases from people you follow with a read on whether the code is usable. The paid value has to be that judgement: is this code real, does it run, do the numbers hold. Today the read is a signal check on the repo, which is useful but easy to copy. The defensible version actually runs the code (see "Later").

Hypothesis to watch: alphaXiv has said it plans to run papers' code in containers and rank by "implementation ease". If it ships, the radar's edge narrows to "alerts on the people and labs you follow".

## What's built (v0.1, plus research-backed changes)

- arXiv by author, phrase and category; GitHub new repos, releases, and search for repos that cite a paper
- Hugging Face Papers: the repo attached to a paper's page, and models on the Hub that cite it (free, no key)
- X through a paste-in inbox (X's API needs a paid plan)
- A repo read built on the ML Code Completeness Checklist (dependencies, training, evaluation, weights, results) plus pinned dependencies, tests or CI, license, archived, reproduction complaints; caution flags for one-shot code drops and inflated popularity; stars never scored
- De-duplication across arXiv, Hugging Face, alphaXiv and X links, and renamed repos
- Only-new alerts, Markdown digest, optional chat webhook
- Offline demo, 36 offline tests, CI on Python 3.11 to 3.13

## Next steps

1. **Use it daily for two weeks** on a real watchlist and note every false alarm and every miss.
2. **Calibrate the read**: hand-label 50 to 100 real releases ("ran / didn't run") and fit the score's weights, which are equal and hand-set today. Measure how often Hugging Face's repo link is missing or wrong.
3. **Better author matching**: arXiv author search is fuzzy; link people to their GitHub accounts and to an open author ID (OpenAlex or Semantic Scholar). OpenAlex basic queries need no key but now meter free use by a daily budget, so check cost first.
4. **Smarter read**: have a language model read the README and abstract and write two sentences on whether the release matches the paper's claims. Keep the checklist score as the fallback and show both.
5. **X**: decide whether a paid X API plan is worth it, or keep the paste-in inbox.
6. **Hosted version**: a small web app with sign-in, saved watchlists and email digests. Only after steps 1 to 4 show people want it.
7. **Talk to 10 possible buyers** (engineers, investors) before building the hosted version. Ask what they track today and what they'd pay to stop doing it by hand.

## Later: grow into claim verification

The radar already knows when code ships and whether it looks runnable. The next product clones the repo, runs it in a sandbox, and reports whether the headline numbers reproduce. That is idea 2 in the original list, and the radar is its lead source.

The research says this is hard and costly: the best agents score only about 21 to 24% on published reproduction benchmarks (PaperBench, and the hard set of CORE-Bench), while first turning a repo into a clean, documented artifact lifts agent success a lot (ReproBridge). A plausible first version is "can it install and run its own example command", not "do the numbers match". Details and sources in `docs/RESEARCH.md`.

## Out of scope for the prototype

Company registration, banking, payments and finding customers stay with Gin. Nothing is deployed publicly.
