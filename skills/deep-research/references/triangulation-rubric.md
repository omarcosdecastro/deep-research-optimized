# Research Protocols & High-Stakes Triangulation Rubric

## 1. Compact Subagent Return Packet (Default)

Subagents must return compact, decision-ready findings rather than raw page dumps:

```markdown
### Track: <assigned sub-question>
- **Findings:** 2-4 concise bullets with exact numbers/quotes and inline [N] refs.
- **Counter-evidence / caveats:** Any opposing view, limitation, or recency caveat.
- **Gaps / blocked sources:** Unanswered items or paywalled/blocked URLs.
- **Sources:**
  [N] Author/Org — Title — Canonical URL — Published/Accessed YYYY-MM-DD — Tier 1|2|3
```

## 2. Recency Rules

- **Volatile facts** (benchmarks, pricing, tooling, current releases): require recent sources (<18 months) with explicit publication or access dates.
- **Foundational works** (seminal papers, RFCs, standards): valid regardless of age; mark as foundational.
- **Intermediate claims**: up to 36 months when no newer primary source exists; note source age explicitly.

## 3. Source Credibility Tiers

| Tier | Label | Examples |
|---|---|---|
| 1 | Authoritative | Peer-reviewed papers, official documentation, standards/RFCs, established research labs, primary datasets |
| 2 | Credible | Established company engineering blogs, conference talks, recognized practitioners with verifiable track records |
| 3 | Supplementary | Personal blogs, forums (Reddit/HN), vendor marketing, undated or anonymous posts |

## 4. Confidence Labels (High-Stakes Reports)

- `[High]`: 3+ independent origins agree, including at least one Tier 1 or Tier 2 source.
- `[Medium]`: 2 independent origins agree, or 1 authoritative Tier 1 source, or 3+ Tier 3 origins (capped at Medium).
- `[Low]`: Single non-Tier-1 source, snippet-only fallback, or limited evidence.

Note: Mirrors, syndications, or articles quoting the same upstream report count as **one** origin, not independent corroboration.

## 5. Citation Spot-Check Table (Step 4 Verification Subagent)

For high-stakes or data-heavy reports, send the 5-10 highest-impact claim-source pairs to a fresh-context verification subagent (default/session effort):

| # | Claim (short) | Source | Rating (`SUPPORTED` / `PARTIAL` / `UNSUPPORTED`) | Notes |
|---|---|---|---|---|
