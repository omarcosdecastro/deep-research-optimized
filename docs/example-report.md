<!-- Author: Marcos de Castro · X/Twitter: @oMarcosdeCastro -->

# How reliable are the citations of deep research agents?

> Example output of the `deep-research` skill, kept short for the README.
> The format is the one in `skills/deep-research/references/report-template.md`.

**Summary.** In one study, frontier models produced working links more than
94% of the time, yet scored 39–77% on the authors' factual accuracy check
[[2]](https://arxiv.org/abs/2605.06635v1). In a separate study, a URL repair
loop reduced broken links to under 1%, a measure of reachability
[[1]](https://arxiv.org/abs/2604.03173v1).

## Findings

### Citations that failed URL checks

- On 53,090 DRBench URLs (10 models and agents) and 168,021 ExpertQA URLs
  (3 models), 3–13% of citation URLs had no live page and no Wayback Machine
  record. Overall, 5–18% of URLs failed to resolve [[1]](https://arxiv.org/abs/2604.03173v1).
- Deep research agents produced more citations per query than search-augmented
  LLMs, and hallucinated URLs at higher rates [[1]](https://arxiv.org/abs/2604.03173v1).
- With the `urlhealth` checker in a self-correction loop, models cut
  non-resolving URLs by 6–79× to under 1%. The gain depended on each model's
  tool-use skill [[1]](https://arxiv.org/abs/2604.03173v1).

### Citations that exist but do not support the claim

- Across 14 models, the strongest frontier models kept link validity above 94%
  and topical relevance above 80%, but reached only 39–77% factual accuracy
  against the cited content [[2]](https://arxiv.org/abs/2605.06635v1).
- When tool calls grew from 2 to 150, fact-check accuracy fell by about 42% on
  average for two frontier models [[2]](https://arxiv.org/abs/2605.06635v1).

### Claims stronger than their sources

- Across 7 systems and 4 datasets, agents "consistently produce stronger claims
  than warranted". The authors call this *smoothing*. The reports flatten
  conflicting evidence into a single confident account [[3]](https://arxiv.org/abs/2610.35793v1).

### Overall report quality

- On 132 tasks with 9,430 expert-derived binary rubrics, the strongest agents
  satisfied fewer than 50% of the rubrics [[4]](https://arxiv.org/abs/2601.08536v3).

## Method

- Original research date: 2026-11-29. Sources rechecked on 2026-12-11.
- Tracks: citation existence, citation support, claim calibration, report benchmarks
- Sources: 4 cited, all arXiv preprints (Tier 2); metadata confirmed through the arXiv API
- Checks: citation integrity passed; 4 of 4 URLs LIVE (`check_citations.py --strict --check-urls`)
- Claim-support self-check on 2026-12-11 covered 5 selected pairs, 5 assessed,
  5 supported and 0 unverified. It covered the URL failure range and repair
  result, frontier-model accuracy, claim smoothing and rubric coverage.
  The source revisions below identify the copies used for this check.

## Unresolved

- Archive coverage is incomplete. A missing snapshot can lead to a
  misclassification [[1]](https://arxiv.org/abs/2604.03173v1).
- Scope: the abstract of [[2]](https://arxiv.org/abs/2605.06635v1) gives 39–77% factual accuracy for frontier
  models. Its full model table spans a wider range because it also covers
  open-source models.
- Single origin: the effect of tool-call count on citation accuracy rests on
  one paper [[2]](https://arxiv.org/abs/2605.06635v1).
- Gap: none of these four papers tests whether query planning or task
  decomposition improves citation accuracy.
- Status: all four sources are preprints without peer review at the research date.

## Sources

[1] Delip Rao, Eric Wong, Chris Callison-Burch — Detecting and Correcting Reference Hallucinations in Commercial LLMs and Deep Research Agents — https://arxiv.org/abs/2604.03173v1 — Published 2026-04-03 — Tier 2 (preprint)
[2] Hailey Onweller et al. — Cited but Not Verified: Parsing and Evaluating Source Attribution in LLM Deep Research Agents — https://arxiv.org/abs/2605.06635v1 — Published 2026-05-07 — Tier 2 (preprint)
[3] Tiasa Singha Roy, Manya Wadhwa, Greg Durrett — Quantifying Claim Smoothing by LLM Research Agents — https://arxiv.org/abs/2610.35793v1 — Published 2026-10-26 — Tier 2 (preprint)
[4] Ruizhe Li et al. — DeepResearch Bench II: Diagnosing Deep Research Agents via Rubrics from Expert Reports — https://arxiv.org/abs/2601.08536v3 — Revised 2026-09-10 — Tier 2 (preprint)
