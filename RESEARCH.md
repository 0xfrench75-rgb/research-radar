# Research notes

Desk research done on December 15, 2026, to shape the prototype and the plan. No customer interviews or surveys have been done, so anything about buyers is a hypothesis. Prices are as published by each vendor or a price tracker at that date and may have changed.

## 1. The gap: Papers with Code is gone

- Meta shut down Papers with Code in July 2025. Its links now send people to Hugging Face, the public API at `paperswithcode.com/api/v1` is no longer maintained, and the historical data is archived on GitHub. ([Codesota shutdown record](https://www.codesota.com/papers-with-code/shutdown))
- Papers with Code was the standard place to answer "is there code for this paper?". Hugging Face Papers now covers part of that: authors can attach a GitHub repo to a paper's page, and the page shows its stars.

**What this means for the product:** "Tell me when this paper's code ships, and whether it's any good" no longer has an obvious home. Hugging Face is the best free source of author-confirmed code links, so the radar reads it before falling back to a GitHub search.

## 2. How often papers ship code

| Field (venue) | Papers with open code | Source |
| --- | --- | --- |
| Machine learning (NeurIPS) | 27.6% in 2016, 65.5% in 2021 | Zhou et al. 2023, [arXiv:2308.10008](https://arxiv.org/abs/2308.10008) |
| Robotics (ICRA) | 1.7% in 2016, 4.9% in 2021 | same |
| Control (CDC) | 0.6% in 2016, 2.6% in 2021 | same |
| Five big AI conferences (AAAI, ICLR, ICML, IJCAI, NeurIPS) | 13% in 2014, 69% in 2024 | Coakley et al., "The Shift Toward Open and Reproducible AI Research", [arXiv:2606.16974](https://arxiv.org/abs/2606.16974) (classified with a language model, checked on a 160-paper sample) |

- Zhou et al. also found that the top 1% most-cited NeurIPS papers from 2016 to 2020 all released code, and that GitHub stars track citations.

**What this means for the product:**
- In ML, most papers now ship code, but often days or weeks after the paper, and the quality varies. The value is in the timing and the quality read, not in "does code exist".
- In robotics, code is rare, so an alert that it has shipped is rarer and more valuable. A robotics-focused watchlist is a good test audience.

## 3. Checking claims is becoming feasible

- CORE-Bench (Siegel et al. 2024, [arXiv:2409.11363](https://arxiv.org/abs/2409.11363)) tests whether agents can reproduce published results from a paper's code and data.
- A 2026 follow-up ([Life After Benchmark Saturation](https://huggingface.co/papers/2606.26158)) reports that the best agents now score close to 100% on CORE-Bench v1.1, and that this holds on a set of tasks from other disciplines.

**What this means for the product:** running a paper's code and checking its headline numbers (idea 2 in the original list) is technically within reach. The radar's quick read is the cheap first step, and its alerts are the queue for a deeper check. Real-world repos are messier than benchmark tasks, so cost and failure rates are the open question.

## 3b. What makes a code release usable (basis for the read)

- **The ML Code Completeness Checklist** asks for five things: dependencies, training code, evaluation code, pretrained models, and results with a way to reproduce them. In its NeurIPS 2019 sample, only 9% of repos ticked all five, and median stars rose with each item ticked. ([Stojnic, 2020](https://medium.com/paperswithcode/ml-code-completeness-checklist-e9127b168501)) The read's install, run-command, weights and evaluation signals follow this list.
- **Engineering habits are rare.** About a quarter of ML conference repos (2018 to 2025) have a test folder, and under half of ICML 2024 repos have a requirements or environment file. ([Wolter et al., arXiv:2502.00902](https://arxiv.org/abs/2502.00902)) The read now shows a tests folder or CI as a good sign, without scoring it yet.
- **Unpinned dependencies break reproduction.** CORE-Bench found them a common reason agents fail to reproduce papers. ([Siegel et al., arXiv:2409.11363](https://arxiv.org/abs/2409.11363))
- **Stars can be bought.** About 6 million suspected fake GitHub stars were found from 2019 to 2024, with AI repos a notable share. ([He et al., arXiv:2412.13459](https://arxiv.org/abs/2412.13459)) So the read shows stars but never scores them.
- **Reproduction by agents is still hard.** PaperBench's best agent scored about 21 to 24% on 20 ICML 2024 papers, below a human baseline. ([Starace et al., arXiv:2504.01848](https://arxiv.org/abs/2504.01848)) That's why actually running code stays in PLAN.md's "Later".
- **Watch alphaXiv.** It has said it plans to run paper code in containers and rank by how easy it is to implement (reported January 2026). If it ships, the radar's read is less distinctive, and its "alerts on people you follow" angle matters more. Hugging Face also relaunched Papers with Code at paperswithcode.co in May 2026, with leaderboards rather than alerts.

These notes come from a parallel research pass; its full write-up, with 18 sources, is on the `research-round-1` branch as `docs/RESEARCH.md`.

## 4. Similar products

| Product | What it does | Price | Overlap with the radar |
| --- | --- | --- | --- |
| Hugging Face Papers | Daily trending papers, author-linked code, upvotes | Free | Strong on code links and trending; we didn't find alerts when a specific paper's code ships |
| Scholar Inbox (University of Tübingen) | Personalized paper recommendations from arXiv and bioRxiv; about 23k registered users, 8k active monthly ([arXiv:2504.08385](https://arxiv.org/abs/2504.08385)) | Described as open access | Strong on "which papers"; nothing on code |
| alphaXiv | Reading and discussion on top of arXiv; has a Pro plan | Pro price not confirmed | Reading and discussion, not code tracking |
| Litmaps | Citation maps, daily alerts on Pro | Free; Pro about $10 to $13 a month ([costbench](https://www.costbench.com/compare/litmaps-vs-research-rabbit/)) | Alerts, but on citations and topics |
| ResearchRabbit | Citation-network discovery | Free; RR+ about $10 to $13 a month (same source) | Discovery, not code |
| Zeta Alpha | AI search over research and internal knowledge for teams | Free tier; Team from €20 per user ([pricing](https://zeta-alpha.com/pricing)) | Enterprise research search |
| Apify "GitHub and Hugging Face research monitor" | Scraper that tracks repos, models and papers by topic | About $1 per 1,000 signals, plus platform fees; 2 users listed ([listing](https://apify.com/ghostgrid/github-huggingface-research-monitor)) | Closest in data, but no per-paper tracking or quality read, and almost no users |

**What this means for the product:** discovery ("which papers matter") is crowded and partly free. Code release tracking with a quality read is not covered by anyone we found. Keep the radar narrow: people, labs and papers you already care about, and their code.

## 5. Data sources, limits and terms

| Source | Cost | Limits and terms that matter |
| --- | --- | --- |
| arXiv API | Free, no key | No more than one request every 3 seconds, one connection at a time, across all your machines. Metadata is CC0. Don't present a project as endorsed by arXiv. Link to arXiv for PDFs rather than serving them. ([terms](https://info.arxiv.org/help/api/tou.html)) |
| GitHub REST API | Free | 60 requests an hour without a token, 5,000 with one; search has tighter limits. ([docs](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)) |
| Hugging Face Papers API | Free, no key for reads | `/api/papers/{id}` and `/api/daily_papers` return `githubRepo`, `githubStars` and `upvotes`; `/api/models?filter=arxiv:{id}` lists models that cite a paper. Field names from Hugging Face's published OpenAPI spec. |
| X API | Paid | Pay per use: $0.005 per post read, capped at 3 million reads a month before Enterprise. ([pricing](https://docs.x.com/x-api/getting-started/pricing.md)) |
| Bluesky public API | Free, no account | `app.bsky.feed.getAuthorFeed` on the public AppView. Not tested live from the build environment. |
| Semantic Scholar API | Free | Unauthenticated calls share one pool; keys start at 1 request a second. ([overview](https://semanticscholar.org/product/api)) Not used yet. |

**What this means for the product:**
- Following 50 accounts on X that post 20 times a day is about 30,000 reads a month, or about $150 a month at $0.005 a read. That's more than any single-user price in the table above. So the radar uses Bluesky (free) and a paste-in inbox for X, and a hosted version would need X costs shared across users (a post read once serves everyone who follows that account).
- arXiv's one-request-every-3-seconds rule means a hosted version must share queries across users and cache results, not query per user.

## 6. Open questions to test with people

1. Would AI engineers pay about $10 a month (in line with Litmaps and ResearchRabbit) for code release alerts with a quality read?
2. Do investors care enough about "does this lab's code hold up" to pay a team price (Zeta Alpha's €20 a seat is one anchor)?
3. Which field to start in: ML (lots of code, quality varies) or robotics (little code, each release matters more)?
