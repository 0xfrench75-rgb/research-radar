# Research radar: plan

Status: working prototype (v0.2), one user. Desk research is in [RESEARCH.md](RESEARCH.md). No customer interviews have been done, so everything about buyers and pricing below is a hypothesis to test.

## Problem

People who follow AI research can't keep up with it. Papers land daily on arXiv, code lands on GitHub days or weeks later (or never), and announcements happen on X and Bluesky. Finding out that a paper's code is finally out, and whether it is real code or a "coming soon" README, means checking several places by hand. Papers with Code used to be the place to look, and it shut down in July 2025.

## What the product does

1. You list the people, labs, topics, repos and accounts you care about.
2. The radar checks arXiv, Hugging Face Papers, GitHub and Bluesky on a schedule.
3. You get one digest: new code releases first, papers still waiting on code next, then new repos, releases and links from posts.
4. Every release comes with a short read on whether it looks runnable and whether it's really the paper's code.
5. Papers without code stay on a waiting list and are re-checked for 60 days.

## Who pays (hypotheses)

| Buyer | Why they'd pay | Price anchor (from RESEARCH.md) |
| --- | --- | --- |
| AI engineers and researchers | Know the day a method they need becomes usable | Litmaps Pro and ResearchRabbit+ are about $10 to $13 a month |
| Research teams in companies | Track competing labs without a daily trawl | Zeta Alpha Team starts at €20 a user |
| Investors doing diligence | Alerts on specific labs and founders, plus "does the release hold up" | Unknown; likely higher, and the claim check (idea 2) is what they'd pay for |

## Hard part

- **Discovery is crowded and partly free** (Hugging Face Papers, Scholar Inbox). The radar has to stay narrow: code for papers you already care about, and a judgement on it.
- **The read is easy to copy.** It's a signal check on the repo. The defensible version runs the code (see "Later"), and agents are now close to solving the CORE-Bench reproduction benchmark, so that's within reach.
- **X is expensive to read** (about $150 a month to follow 50 busy accounts at $0.005 a post). A hosted version has to share reads across users or skip X.
- **arXiv allows one request every 3 seconds.** A hosted version has to share and cache queries across users.

## What's built (v0.2)

- arXiv by author, phrase and category
- Code finding in order of trust: link in the abstract, author link on Hugging Face, GitHub search (flagged as unconfirmed)
- Hugging Face Daily Papers by keyword, GitHub new repos and releases, Bluesky posts, X paste-in inbox
- The read: code, install files, run commands, weights, Hugging Face models, evaluation, license, does the README cite this paper, archived, reproduction complaints
- Waiting list for papers without code, re-checked for 60 days
- Markdown, JSON and chat webhook output; `pip install`; 22 offline tests; CI

## Next steps

1. **Use it daily for two weeks** on a real watchlist. Note every false alarm and every miss.
2. **Talk to 10 possible buyers** (5 engineers, 5 investors or lab staff). Ask what they track today, how, and what they'd pay to stop doing it by hand.
3. **Pick a field to start in.** ML has lots of code of mixed quality; robotics has little code, so each release matters more (about 5% of ICRA papers had code in 2021, against about 65% at NeurIPS).
4. **Smarter read.** Have a language model read the README and abstract and write two sentences on whether the release matches the paper's claims. Keep the signal score as the fallback.
5. **Better people matching.** Link arXiv names to GitHub, Hugging Face and Bluesky accounts so "follow this person" covers all four.
6. **Hosted version** only after steps 1 to 3 show people want it: sign-in, saved watchlists, email digests, shared and cached source queries.

## Later: grow into claim verification

The radar knows when code ships and whether it looks runnable. The next product clones the repo, runs it in a sandbox, and reports whether the headline numbers reproduce. That is idea 2 in the original list, and the radar is its lead source.

## Out of scope for now

Company registration, banking, payments and finding customers are for the founder. Nothing is deployed publicly yet.
