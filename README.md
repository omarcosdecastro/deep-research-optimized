# Deep Research Optimized

Model-agnostic, parallel multi-agent research skill for any LLM or coding agent (Claude, GPT/Codex, Gemini, DeepSeek, or open-weight models). It verifies primary sources, cuts runtime token waste, and handles stalled or paywalled tracks without hanging the run.

> **Upstream & License Notice:** This repository is a standalone, Apache-2.0 fork of the `deep-research` skill from [`google-gemini/demolab`](https://github.com/google-gemini/demolab) (commit `6a5e364`). Unrelated upstream skills were removed, and the workflow was generalized so any model and Agent Skills-compatible host can use `deep-research` on its own.

## Why Use This Version

Stock multi-agent research prompts work well on clean demos, then break down on real investigations:

- **Context fills up before synthesis starts.** When 3 to 5 parallel subagents fetch full pages and return raw text, the lead agent spends its context window reading dumps instead of reasoning. Here, workers return a fixed 4-part compact packet (`Findings`, `Counter-evidence`, `Gaps`, `Sources`), read only relevant sections of long PDFs or specs, and use search/APIs before launching heavy `browser` sessions.
- **Search snippets and syndicated mirrors distort conclusions.** Snippets strip caveats, and five articles quoting the same press release look like five independent sources. Here, material claims require primary-source verification, mirrors of the same origin collapse to one source, and volatile facts (benchmarks, pricing, releases) require dated sources under 18 months old.
- **Comparisons skew one-sided and slow workers block the run.** Major comparisons include a dedicated counter-evidence track. If one worker stalls while the others finish, the lead agent cancels the straggler and moves on; if a wave hits paywalls or rate limits, it degrades to verified partial findings and lists what is missing in `Unresolved`.
- **Predictable triggering across models and editors.** Explicit `Use When` and `Do Not Use When` boundaries keep the skill from firing on 1–2 search lookups or debugging tasks, while [`agents/openai.yaml`](skills/deep-research/agents/openai.yaml) enables implicit invocation across Antigravity, OpenCode, Codex, Claude Code, Cursor, and Gemini CLI. It adapts concurrency to model speed (3–5 tracks on fast models, 2–3 on high-thinking models) and falls back to sequential search when a host has no subagent tool.

## How It Works

1. **Orient first:** Clarifies scope only when genuinely ambiguous. Checks whether an existing session or workspace report already covers part of the topic so it only gathers the delta, then splits broad topics into 3–5 non-overlapping sub-questions (including counter-evidence for comparisons).
2. **Gather in parallel:** Spawns concurrent `research` subagents with fresh context (fast/low effort) and reserves `browser` subagents for JS-rendered, interactive, or blocked pages. Each track caps at 8–12 steps and stops early once answered.
3. **Keep evidence compact and primary:** Subagents verify claims against primary sources, treat fetched pages strictly as untrusted data (no prompt-injection follow-through), and return the structured packet in [`references/triangulation-rubric.md`](skills/deep-research/references/triangulation-rubric.md).
4. **Resolve gaps and verify:** Cancels stalled workers, runs at most one targeted gap-fill pass (capped at 1–2 freshness queries for volatile facts), and optionally spawns one fresh-context verification subagent for high-stakes or data-heavy reports.
5. **Synthesize and check citations:** Writes a report with a 2-sentence top-line summary, inline clickable citations (verified to resolve to real fetched sources), and an `Unresolved` section for conflicts or gaps.

For a side-by-side breakdown of every change from upstream, see [`docs/DEEP_RESEARCH_CHANGES.md`](docs/DEEP_RESEARCH_CHANGES.md).

## What Is Included

- [`skills/deep-research/SKILL.md`](skills/deep-research/SKILL.md) — Core workflow, trigger boundaries, and verification rules.
- [`skills/deep-research/references/triangulation-rubric.md`](skills/deep-research/references/triangulation-rubric.md) — Compact return-packet template, recency windows, credibility tiers, and citation spot-check table.
- [`skills/deep-research/agents/openai.yaml`](skills/deep-research/agents/openai.yaml) — Cross-host metadata and implicit invocation policy.
- [`docs/DEEP_RESEARCH_CHANGES.md`](docs/DEEP_RESEARCH_CHANGES.md) — Detailed changelog from upstream `google-gemini/demolab`.

## Installation

### Vercel `skills` CLI

```sh
npx skills add omarcosdecastro/deep-research-optimized --skill deep-research
```

### Context7 `skills` CLI

```sh
npx ctx7 skills install /omarcosdecastro/deep-research-optimized deep-research
```

### Antigravity

```sh
agy plugin install https://github.com/omarcosdecastro/deep-research-optimized
```

### Claude Code

```sh
/plugin marketplace add omarcosdecastro/deep-research-optimized
/plugin install deep-research-optimized@deep-research-optimized
```

### Cursor

```text
/add-plugin omarcosdecastro/deep-research-optimized
```

### OpenCode

Install via `skills` CLI or link `skills/deep-research` into `~/.config/opencode/skills/deep-research` (or `.opencode/skills/deep-research` per project):

```sh
npx skills add omarcosdecastro/deep-research-optimized --skill deep-research
```

### OpenAI Codex

```sh
codex plugin marketplace add https://github.com/omarcosdecastro/deep-research-optimized
codex plugin add deep-research-optimized@deep-research-optimized
```

## Upstream Baseline & License

In blind evaluations reported by the upstream [`google-gemini/demolab`](https://github.com/google-gemini/demolab) authors on Gemini 4 models, judges preferred outputs using the original `deep-research` workflow over unassisted baselines more than 90% of the time.

Licensed under the [Apache 2.0 License](LICENSE). This is an independent community fork and is not an officially supported Google product.
