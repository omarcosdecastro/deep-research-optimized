# Evidence Behind the Design

This page links the workflow to evaluations of research agents, methods for
designing investigations, and the package format.

Research began on 2026-11-29. arXiv entries are preprints. The focused
investigation and evidence-verdict references were reviewed on 2026-12-07.

## Sources and the rules they shaped

| Source | What it measured | Rule in the skill |
|---|---|---|
| Rao, Wong, Callison-Burch, [arXiv:2604.03173](https://arxiv.org/abs/2604.03173) (2026-04) | 3–13% of citation URLs from LLMs and deep research agents were hallucinated; 5–18% did not resolve. A URL checker in a self-correction loop cut non-resolving URLs 6–79× to under 1%. | Step 6 existence check and repair loop. `check_citations.py` uses the same `LIVE` / `DEAD` / stale-vs-hallucinated classes. |
| Onweller et al., [arXiv:2605.06635](https://arxiv.org/abs/2605.06635) (2026-05) | Frontier models kept link validity above 94% but reached only 39–77% factual accuracy. Fact-check accuracy fell about 42% when tool calls grew from 2 to 150. | Step 6 support check. The note that a live link proves nothing about support. Budgets per track and early stopping. |
| Singha Roy, Wadhwa, Durrett, [arXiv:2610.35793](https://arxiv.org/abs/2610.35793) (2026-10) | Agents "consistently produce stronger claims than warranted" across 7 systems and 4 datasets. The paper reports that reading full documents plus calibration instructions reduced this together, not separately.¹ | Step 5 calibration rules. Read results and limitations for conclusion claims. "Claim smoothing" in the error table. |
| Zhan et al., [arXiv:2601.22984](https://arxiv.org/abs/2601.22984) (2026-01) | Hallucination across the full research trajectory: grounding errors, under-used evidence, ignored user restrictions, and errors that propagate.¹ | Constraint ledger. Keep minority findings visible. "Propagation" and "Evidence under-use" checks. |
| Huang et al., [arXiv:2603.05912](https://arxiv.org/abs/2603.05912) (2026-03) | Claim-level verification with three-way verdicts and an error taxonomy that includes numeric distortion, cherry-picked synthesis and over-scope leaps.¹ | `CONTRADICTED` verdict. Claim error table. Recompute derived numbers. |
| Li et al., [arXiv:2601.08536](https://arxiv.org/abs/2601.08536) (2026-01) | On 132 tasks and 9,430 expert rubrics, the strongest agents met fewer than 50% of the rubrics. | Deliverable contract with a method note and an `Unresolved` section, so readers see what is missing. |
| Asthana, Saksena, Sahu, [arXiv:2605.17554](https://arxiv.org/abs/2605.17554) (2026-05) | On expert consulting tasks, no agent reached the 80% verifier pass floor. Failures included fabricated data, unread files and cascading math errors.¹ | Never fill missing data. Recompute numbers and show the calculation. |
| Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (2025-06, engineering blog) | Effort scaling (1 agent with 3–10 tool calls for simple facts; 2–4 subagents with 10–15 calls each for comparisons). Vague briefs made subagents repeat work. "Start wide, then narrow down." Multi-agent runs used about 15× the tokens of chat. | Effort table, track brief template, query craft, and the cost warning in step 1. |
| John R. Platt, [Strong Inference](https://doi.org/10.1126/science.146.3642.347) (1964, *Science*, p. 347) | Proposes comparing alternative hypotheses and choosing a test with possible outcomes that help rule out a hypothesis. This is a methods essay. | The focused brief names a plausible rival and the evidence that could distinguish it. The report records when the available comparison leaves both explanations open. |
| Thorne et al., [FEVER](https://aclanthology.org/N18-1074/) (2018, NAACL, §3.2) | Annotators could mark a claim as having insufficient information when the reference corpus could neither support nor refute it. | Step 6 applies the same principle to access. A claim-source pair stays `UNVERIFIED` when the reviewer cannot inspect the relevant text. The method counts those pairs explicitly. |
| [Agent Skills specification](https://agentskills.io/specification) | `name` up to 64 characters, `description` up to 1,024, `compatibility` up to 500, string-only `metadata`, `SKILL.md` under 500 lines and about 5,000 tokens. | `tests/test_skill_package.py` checks every limit. |

¹ Read through a summarized fetch of the paper body, not only the abstract.
Treat the detail as reported by the paper, and check the paper before you
cite it elsewhere.

## Citation review in 3.2.0

The offline pass checks the report before the agent decides which sites it
can contact. The [security policy](../SECURITY.md) describes the data each
online option sends. Python's [URL parsing guidance](https://docs.python.org/3.11/library/urllib.parse.html#url-parsing-security)
explains why a parsed URL needs additional validation.

The [Wayback availability API](https://archive.org/help/wayback_api.php)
documents an empty snapshot object for a missing or inaccessible capture.
The checker treats a malformed response as inconclusive. A missing snapshot
alone cannot establish whether a page ever existed.

The parser supports a subset of [GitHub footnotes](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#footnotes)
and follows the [CommonMark fence rules](https://spec.commonmark.org/0.31.2/#fenced-code-blocks)
for delimiter type and length. [Regression cases](../tests/test_citation_workflows.py)
cover the supported syntax, date checks, network errors and citation index.

## Hostile input in 3.3.0

This release started from an attack on 3.2.1. Reports with a missing source
passed in several formats, and a local test server received a request that the
public-address check should have blocked. [Regression cases](../tests/test_hostile_input.py)
reproduce both groups. OWASP's [SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
describes the DNS change that the second group uses.

## Upstream baseline

In hundreds of blind evaluations with Gemini 4 models, judges preferred output
made with the original `deep-research` skill more than 90% of the time,
according to the [`google-gemini/demolab`](https://github.com/google-gemini/demolab)
README. That result is for the upstream skill.

**This version has no comparative benchmark.** The sources above informed
the workflow. The project's tests cover the package and citation checker.
A run that compares the upstream skill and this version on the same tasks
would be a welcome contribution.

## What is not covered

- None of the cited papers tests whether query planning or task decomposition
  improves citation accuracy.
- The URL checker cannot detect a real page cited for a claim it does not
  contain. Step 6 handles that with a claim-support spot check.
