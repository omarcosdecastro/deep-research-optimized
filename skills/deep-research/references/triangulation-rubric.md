<!-- Author: Marcos de Castro · X/Twitter: @oMarcosdeCastro -->

# Evidence Rules and Triangulation Rubric

## 1. Compact Track Packet

Each track returns this packet and nothing else. No raw page dumps.

```markdown
### Track: <assigned sub-question>
- **Findings:**
  - <claim, with its scope and conditions> [N]
    - Evidence: "<verbatim excerpt, one or two sentences>" — <section, table or page>
- **Counter-evidence / caveats:** <opposing results, limitations, recency caveats> [N]
- **Gaps / blocked sources:** <unanswered items; paywalled, BLOCKED or UNKNOWN URLs>
- **Sources:**
  [N] <Author or Org> — <Title> — <canonical URL> — Published YYYY-MM-DD (or Accessed YYYY-MM-DD) — Tier 1|2|3 — <paper|preprint|repo|docs|standard|dataset|news|forum>
```

Rules:

- A finding without an evidence excerpt is not reportable. Send it to `Gaps`.
- Quote only what the claim needs. Keep each excerpt to one or two sentences.
- For a preprint, cite the version you read (for example `v2`).
- For a repository, add the last push date and the archived flag to the source line.

### When several results point to one paper

Record the index, query, date range and sort order. Hold the range and order fixed when retrying a query. Log any deliberate change. Two indexes can return the same study.

Use a stable identifier to group views. A matching title alone cannot establish identity. Check the publisher record before joining a preprint to a journal article. Keep corrections visible. Read the relevant passage in each revision before transferring a claim.

The offline checker groups the first URL of each source by arXiv ID across arXiv, alphaXiv and arXiv DOI links. In JSON, `article_groups` maps each recognized ID to source numbers, original URLs, revisions and PDF pages. A missing revision stays unknown. Other links on a source line remain available for link checks.

- If two entries repeat the same ID, revision and page, consolidate the markers under one number. Retain alternate URLs on that source line.
- If v1 reports a result on page 2 and v2 changes it on page 6, keep both entries. Explain the change. Count one origin.
- For an experimental result, record the code revision, data version and missing inputs. Distinguish a metric read from a log from a result you reproduced.

## 2. Recency Rules

- **Volatile facts** (benchmarks, prices, tools, releases, model versions, leaderboards): use sources from the last 18 months, with explicit publication or access dates.
- **Foundational works** (seminal papers, RFCs, standards): valid at any age. Label them as foundational.
- **Intermediate claims:** up to 36 months when no newer primary source exists. State the source age.
- When a newer version of a paper, spec or doc exists, cite the newer one or explain why not.

## 3. Source Credibility Tiers

| Tier | Label | Examples |
|---|---|---|
| 1 | Authoritative | Peer-reviewed papers, official documentation and specs, standards and RFCs, primary datasets, the source code of the system under study |
| 2 | Credible | Preprints (labeled as preprints), engineering blogs of established organizations, conference talks, maintainer statements in issues or changelogs, recognized practitioners with a verifiable record |
| 3 | Supplementary | Personal blogs, forums, vendor marketing, vendor benchmarks of their own product, SEO listicles, AI-generated summaries, undated or anonymous posts |

Tier describes the source, not the claim. A Tier 1 paper can still be wrong,
outdated or off-scope for the question.

## 4. Confidence Labels (High-Stakes Reports)

- `[High]`: 3 or more independent origins agree, and at least one is Tier 1 or Tier 2.
- `[Medium]`: 2 independent origins agree, or 1 Tier 1 source, or 3 or more Tier 3 origins (capped at Medium).
- `[Low]`: 1 inspected non-Tier-1 source or limited direct evidence. Put snippet-only leads in `Gaps`.

A credible source that contradicts the claim caps the label at `[Medium]` and
puts the conflict in `Unresolved`. Mirrors, syndicated copies and articles that
quote the same upstream report count as **one** origin.

## 5. Claim-Support Spot Check

For high-stakes or data-heavy reports, select the 5-10 highest-impact claim-source
pairs, or every pair if there are fewer. Use a fresh-context verifier at the session's
default effort when available. Otherwise, reopen the sources in the current context
and identify it as a self-check in the method note. The verifier fills this table:

| # | Claim (short) | Source | Verdict | Evidence or reason |
|---|---|---|---|---|

Check access to the relevant text before judging what the source says. Apply the first matching row.

| Relevant text inspected? | What the source shows | Verdict | Action |
|---|---|---|---|
| No or unknown | Any apparent result | `UNVERIFIED` | Record why. Use an inspected source that supports the claim, or move the claim to `Unresolved`. |
| Yes | The same claim, scope and values | `SUPPORTED` | Keep the claim and its evidence. |
| Yes | A narrower or weaker claim | `PARTIAL` | Narrow the claim. |
| Yes | A conflicting conclusion or a different number for the same measurement | `CONTRADICTED` | Correct the claim and record the conflict in `Unresolved`. |
| Yes | No evidence that addresses the claim | `UNSUPPORTED` | Find support or remove the claim. |
| Yes | The assessment of the passage is incomplete | `UNVERIFIED` | Record what is missing. Use an inspected source that supports the claim, or move the claim to `Unresolved`. |

For example, if the source page opens but a paywalled supplement contains the
required subgroup results, mark the pair `UNVERIFIED`. Count every selected pair
in the method note. Give the assessed and supported counts. Count `UNVERIFIED`
pairs among those selected, including when no pair could be assessed.

## 6. Claim Error Types

Use these names in verifier notes and in the final adversarial pass.

| Error | What it looks like |
|---|---|
| Fabrication | A source, quote, number or result that does not exist |
| Misattribution | A real claim cited to a source that does not contain it |
| Numeric distortion | A number changed, rounded, or taken from the wrong row, unit or condition |
| Cherry-picked synthesis | Only the supporting results are reported |
| Over-scope leap | A result on one dataset, model, region or period stated as general |
| Claim smoothing | Hedged or conditional findings rewritten as firm conclusions |
| Constraint neglect | A user restriction (time window, region, excluded source) ignored |
| Propagation | A later track or the conclusion built on an earlier error |
| Evidence under-use | Retrieved evidence ignored, often a minority or late-arriving finding |
