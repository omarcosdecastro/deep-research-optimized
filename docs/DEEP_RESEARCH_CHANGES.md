# What Changed in `deep-research` (Fork Enhancements)

This document explains **what** was changed in `skills/deep-research` compared to upstream [`google-gemini/demolab`](https://github.com/google-gemini/demolab) (commit `6a5e364`), **why** each change was made, and **how** it works in practice. Unrelated skills from the upstream repository were removed so this fork stays focused on `deep-research`.

## Summary of Improvements

| Area | What Changed | Why It Matters | How It Works |
|---|---|---|---|
| **Token Economy** | Added compact return packets, cheapest-route escalation, delta-first reuse, early stopping, and bounded document reads | Parallel multi-agent research can burn tens of thousands of tokens if workers dump raw pages or duplicate work | Subagents return a 4-part structured packet (`Findings`, `Counter-evidence`, `Gaps`, `Sources`), prefer search/API over full `browser` sessions, and stop once their sub-question is answered |
| **Evidence & Recency** | Added tiered recency rules, counter-evidence requirements, and canonical-origin deduplication | Prevents stale benchmarks, one-sided comparisons, and counting syndicated mirrors as independent sources | Volatile facts require `<18 month` dated sources; major comparisons include a critical/counter-evidence track; mirrors collapse to one origin |
| **High-Stakes Verification** | Added optional [`references/triangulation-rubric.md`](../skills/deep-research/references/triangulation-rubric.md) + post-write citation check | Keeps the main `SKILL.md` lean for everyday runs while giving high-stakes reports a rigorous verification standard | Step 4 spawns one fresh-context verification subagent only for high-stakes or data-heavy reports; Step 5 verifies all inline citations resolve |
| **Resilience & Security** | Added graceful degradation on wave/paywall failures and untrusted-web-data boundaries | External web pages can contain prompt injections, paywalls, or rate limits that stall or derail naive runs | Fetched content is treated strictly as untrusted data; if a wave fails or hits paywalls, the agent degrades gracefully to verified partial findings or reports the block |
| **Cross-Host Triggers** | Added `Use When` / `Do Not Use When` boundaries and `agents/openai.yaml` (`allow_implicit_invocation: true`) | Ensures the skill triggers reliably across Codex, Claude Code, Cursor, Gemini CLI, and Antigravity without hijacking simple lookups | Explicit positive/negative boundaries prevent activation on 1-2 search lookups, debugging, or codebase-only questions |

## Design Principles

1. **Preserve upstream speed:** Clear prompts still execute without a forced clarification pause.
2. **Progressive disclosure:** `SKILL.md` stays concise (~100 lines); the detailed triangulation rubric lives in `references/triangulation-rubric.md` and loads only when needed.
3. **Host-agnostic:** Works with `research` and `browser` subagents when available, and degrades cleanly to sequential direct search when subagent tools are absent.
