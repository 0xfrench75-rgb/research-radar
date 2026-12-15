# Research radar: plan

Status: working prototype, one user (Gin). No market research has been done yet, so every claim about buyers and pricing below is a hypothesis to test.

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

Free digests and paper feeds already exist. The paid value has to be the judgement: is this code real, does it run, do the numbers hold. Today the read is a signal check on the repo, which is useful but easy to copy. The defensible version actually runs the code (see "Later").

## What's built (v0.1)

- arXiv by author, phrase and category; GitHub new repos, releases, and search for repos that cite a paper
- X through a paste-in inbox (X's API needs a paid plan)
- A repo read: code, install files, run commands, weights, evaluation, license, archived, reproduction complaints
- Only-new alerts, Markdown digest, optional chat webhook
- Offline demo and 13 tests

## Next steps

1. **Use it daily for two weeks** on a real watchlist and note every false alarm and every miss.
2. **Better author matching**: arXiv author search is fuzzy; link people to their GitHub accounts and Semantic Scholar profiles.
3. **Smarter read**: have a language model read the README and abstract and write two sentences on whether the release matches the paper's claims. Keep the signal score as the fallback.
4. **X**: decide whether a paid X API plan is worth it, or keep the paste-in inbox.
5. **Hosted version**: a small web app with sign-in, saved watchlists and email digests. Only after steps 1 to 3 show people want it.
6. **Talk to 10 possible buyers** (engineers, investors) before building the hosted version. Ask what they track today and what they'd pay to stop doing it by hand.

## Later: grow into claim verification

The radar already knows when code ships and whether it looks runnable. The next product clones the repo, runs it in a sandbox, and reports whether the headline numbers reproduce. That is idea 2 in the original list, and the radar is its lead source.

## Out of scope for the prototype

Company registration, banking, payments and finding customers stay with Gin. Nothing is deployed publicly.
