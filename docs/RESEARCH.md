# Research notes: landscape and the evidence behind the read

Checked mid-December 2026. Every source below was opened while writing this; the URL is in the references. Claims about the market are hypotheses, not findings.

## 1. Landscape

| What exists | What it does | Gap the radar aims at |
| --- | --- | --- |
| Semantic Scholar alerts [1] | Author, paper (new citations), topic and research-feed alerts | Alerts on papers, not on code; no read on whether code runs |
| Scholar Inbox [2] | Personal daily paper ranking from your up/down votes; about 23k users, 3M papers (as of its June 2025 preprint) | Recommends what to read; does not track code releases |
| PaperFlow [3] | Research system for daily, adaptive paper recommendation; reports beating Scholar Inbox on its own simulated-user benchmark | Same: reading, not code |
| Hugging Face Papers [4][5] | Paper pages with linked models, datasets, Spaces, and (when someone adds it) a GitHub repo, exposed by a free JSON API | The data source the radar now uses; no alerts on "code landed" for people you follow, no runnability read |
| Papers with Code | Meta retired the original site in July 2025 [6]; Hugging Face relaunched it at paperswithcode.co in May 2026 with leaderboards and AI-enriched repo links [7] | Leaderboards, not alerts on people or labs |
| alphaXiv [8] | Discussion on arXiv papers, ranked by social signals; plans (as of Jan 2026) to run paper code in containers and rank by "implementation ease" | Closest to the radar's "does it run" idea; watch this |
| NewReleases [9] | Free release alerts for GitHub, PyPI, npm, Docker Hub and more, to email, Slack, webhooks | Tracks releases of known repos; no paper link, no read |
| OpenAlex [10] | Open scholarly graph; basic queries need no key, with a free daily budget since 2026 | Possible author-matching source (see open questions) |

**How the radar differs (hypothesis):** it joins three things none of the above join: people and labs you follow, the moment their code appears, and a short evidence-based read on whether that code is usable. The read is the part that has to earn money (PLAN.md, "Hard part").

## 2. Research the design rests on

**What makes a code release usable.** The ML Code Completeness Checklist [11] has five items: dependencies, training code, evaluation code, pretrained models, and results with a way to reproduce them. In its NeurIPS 2019 sample (about 221 repos scored by hand, 884 plus 8,926 scored automatically), median stars rose with each item ticked; only 9% of repos ticked all five. A README-section classifier built on the same template [12] correlated moderately with human reproducibility ratings (about 0.57 to 0.66). This is why the read now reports the checklist explicitly.

**Engineering habits are rare and matter.** A survey of repos from NeurIPS, ICML, ICLR and others, 2018 to 2025 [13], found about a quarter have a test folder, under half of ICML 2024 repos have a requirements or environment file, and lock files are very rare. Its checklist asks for documented and pinned dependencies, automatic tests and a single command to re-run experiments. CORE-Bench [14] found unpinned dependency versions a common reason agents failed to reproduce papers (best agent 21% on the hard set). A case study [15] found an unusable dependency manifest and missing training details blocked reproduction even when weights reproduced. So the read now scores pinned dependencies and tests or CI.

**Reproduction is still hard, even for strong agents.** PaperBench [16]: best agent replication score about 21 to 24% on 20 ICML 2024 papers, below a human baseline. ReproBridge [17]: refining a repo into a "reproducible artifact" (environment, launchers, guide) raised agent success from 76% to 93% on its benchmark. Together these support PLAN.md's "Later" step, and warn that it is expensive.

**Stars are not a quality signal.** StarScout [18] found about 6 million suspected fake GitHub stars (2019 to 2024), with AI/LLM repos a notable share of flagged repos, and advises against using stars alone. The read does not score stars. It shows two cautions instead, without scoring them: a high fork-to-star ratio, and a repo with no pushes after its first day ("one code drop"). The owner's December 2026 notes flagged both patterns in new AI repos. The thresholds (forks over half of stars, at 100+ stars; repo older than 14 days) are guesses to tune, not published values.

**Where code links live now.** With Papers with Code retired [6], the Hugging Face paper page is the main open place where a repo is attached to an arXiv paper [4]. Its API returned `githubRepo`, `githubStars`, `projectPage` and linked-model counts for a December 2026 paper we checked [5]. The repo may be added by any user (the record says who added it), so the radar trusts a link in the paper itself first, then Hugging Face, then a GitHub search.

## 3. What changed in the code because of this

1. **Hugging Face Papers as a source** (`radar/sources/hf_papers.py`): finds code for papers whose abstract has no link, before falling back to GitHub search, and counts models on the Hub that cite the paper as evidence of released weights. Optional (`hf_papers = false`), keyless, and tested offline.
2. **Checklist-based read** (`radar/claimcheck.py`): the five checklist items, plus pinned dependencies and tests or CI; cautions for inflated popularity and one-shot code drops shown but not scored; stars never scored.
3. **De-duplication**: arXiv links from Hugging Face, alphaXiv and arXiv HTML pages, old-style arXiv ids and versions map to one paper; an X post about a paper or repo already in the digest is folded into it ("Also in your X inbox"); a renamed repo is checked once.

## 4. Open questions

- **Weights of the score.** The points are equal and hand-set. Next: label 50 to 100 real releases by hand ("ran / didn't") and fit the weights.
- **Hugging Face coverage.** How many papers from a typical watchlist have a `githubRepo` on Hugging Face, and how often is it wrong? Not measured; this sandbox could not reach huggingface.co or arXiv directly.
- **Author matching.** OpenAlex [10] or Semantic Scholar could disambiguate authors, but OpenAlex now meters free use by a daily budget; check cost before relying on it.
- **Competition.** If alphaXiv ships "run the paper's code" [8], the radar's read is less distinctive. Its alert-on-people angle may still hold. Untested.
- **Unverified notes.** The owner's notes cite a December 2026 benchmark (ReproBoundary) reporting low agent reproduction rates. It was not opened here, so it is not used above.

## References

1. Semantic Scholar, alert types. https://webflow.semanticscholar.org/faq/alert-types
2. Flicke et al., "Scholar Inbox: Personalized Paper Recommendations for Scientists", arXiv:2504.08385. https://arxiv.org/html/2504.08385v2
3. Wang et al., "PaperFlow: Profiling, Recommending, and Adapting Across Daily Paper Streams", arXiv:2606.07454. https://arxiv.org/pdf/2606.07454
4. Hugging Face Hub docs, Paper Pages. https://huggingface.co/docs/hub/paper-pages
5. Hugging Face Papers API, example record (arXiv 2612.11533), read Dec 15, 2026. https://huggingface.co/api/papers/2612.11533
6. CodeSOTA, "Papers with Code shutdown record". https://www.codesota.com/papers-with-code/shutdown
7. Hugging Face blog, "Relaunching PapersWithCode with new features" (May 2026). https://huggingface.co/blog/nielsr/paperswithcode-launch
8. StartupHub.ai, "Papers are Obsolete: AlphaXiv is Building the Tool Layer for Applied AI Research" (Jan 2026). https://www.startuphub.ai/ai-news/ai-video/2026/papers-are-obsolete-alphaxiv-is-building-the-tool-layer-for-applied-ai-research
9. NewReleases, pricing and sources. https://newreleases.io/pricing
10. OpenAlex, API authentication and limits. https://help.openalex.org/api/authentication/
11. Stojnic, "ML Code Completeness Checklist", Papers with Code (2020). https://medium.com/paperswithcode/ml-code-completeness-checklist-e9127b168501
12. Akdeniz, Tekir, Al Hinnawi, "An End-to-End System for Reproducibility Assessment of Source Code Repositories via Their Readmes", arXiv:2310.09634. https://arxiv.org/pdf/2310.09634
13. Wolter, Veeramacheneni, Hoyt, "More Rigorous Software Engineering Would Improve Reproducibility in Machine Learning Research", arXiv:2502.00902. https://arxiv.org/pdf/2502.00902
14. Siegel et al., "CORE-Bench: Fostering the Credibility of Published Research Through a Computational Reproducibility Agent Benchmark", arXiv:2409.11363. https://arxiv.org/pdf/2409.11363
15. Ravi, Goel, Davis, Thiruvathukal, "Improving the Reproducibility of Deep Learning Software: An Initial Investigation through a Case Study Analysis", arXiv:2505.03165. https://arxiv.org/pdf/2505.03165
16. Starace et al., "PaperBench: Evaluating AI's Ability to Replicate AI Research", arXiv:2504.01848. https://arxiv.org/html/2504.01848v3
17. Wang et al., "ReproBridge: Building Reproducibility into ML Research Artifacts", arXiv:2611.08452. https://arxiv.org/pdf/2611.08452
18. He et al., "Six Million (Suspected) Fake Stars on GitHub", ICSE 2026, arXiv:2412.13459. https://arxiv.org/html/2412.13459v2
