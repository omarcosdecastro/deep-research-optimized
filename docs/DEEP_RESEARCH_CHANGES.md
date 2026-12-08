# What Changed from Upstream

This page compares `skills/deep-research` with the upstream skill in
[`google-gemini/demolab`](https://github.com/google-gemini/demolab) at commit
`6a5e364`. This project publishes only the `deep-research` skill.

For the evidence behind each change, see [EVIDENCE.md](EVIDENCE.md). For the
release history, see [CHANGELOG.md](../CHANGELOG.md).

## Side by side

| Stage | Pinned upstream | This project |
|---|---|---|
| Scope | Clarify only if ambiguous; 3–5 sub-questions | Same, plus a constraint ledger that step 5 checks again |
| Effort | Narrow lookups use at most 2 subagents | Effort table by question type, with tool-call budgets and a token-cost warning |
| Focused investigations | General research angles | One hypothesis, a plausible alternative, and evidence that can distinguish them |
| Briefs | Angle, time frame, source scope, budget | Full brief: objective, boundaries, constraints, source routes, recency, budget, return format |
| Sources | "Verify against primary sources" | Source playbook for papers, repos, docs, datasets and news, with structured API routes |
| Evidence | Exact quotes for key numbers | Evidence binding for every finding: excerpt, locator, date. Derived numbers recomputed |
| Return format | Partial findings plus gaps | Compact track packet with counter-evidence, gaps and tiered sources |
| Comparisons | General sub-questions | Major comparisons add a counter-evidence track. Minority findings stay visible. |
| Duplicates | Not specified | Mirrors and syndicated copies count as one origin |
| Writing | Simplified Technical English, citations, summary, `Unresolved` | Same, plus calibration rules against overstated claims |
| Verification | Optional verifier for high-stakes reports | Step 6: integrity, URL existence with a repair loop, and a claim-support spot check that records when a pair cannot be assessed |
| Tooling | None | `scripts/check_citations.py`, tests and CI |
| Safety | Not stated | Fetched content is data; no code from researched repos is run |

## Design principles

1. **Keep upstream speed.** A clear prompt still runs without a clarification pause.
2. **Progressive disclosure.** `SKILL.md` holds the workflow. Templates, the
   rubric and the source playbook load only when a step links to them.
3. **Host-neutral.** The skill uses subagents when the host has them and runs
   the same tracks in sequence when it does not.
4. **Explain the basis.** Link each rule to the evaluation or method that
   informed it.
