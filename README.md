# Gemini DemoLab (Enhanced Fork)

> **Community Fork Notice:** This is an enhanced fork of [`google-gemini/demolab`](https://github.com/google-gemini/demolab) (Apache-2.0) focused on hardening the `deep-research` skill for universal cross-host use, lower runtime token waste, and stricter source verification. See [`docs/DEEP_RESEARCH_CHANGES.md`](docs/DEEP_RESEARCH_CHANGES.md) for the full breakdown.

A library of creative, frontend, and experimental agent skills originally built by the Gemini team.

## About

[Skills](https://agentskills.io/) are a lightweight, open technique for giving your coding agent reusable craft, design direction, and workflow guidance right when a task needs them — without bloating every prompt.

## Skills in this repo

| Skill | Description |
| :--- | :--- |
| [`deep-research`](skills/deep-research) | Conduct deep, multi-agent research on complex topics by spawning parallel subagents that independently search, verify primary sources, and synthesize cited reports with low token waste. |
| [`gemini-frontend-design`](skills/gemini-frontend-design) | Design and build polished websites and web apps tailored to the brief. Covers opening screen format, layout, color, typography, custom imagery, copy, and motion when creating or redesigning web interfaces. |

### What's New in `deep-research` (What / Why / How)

| Improvement | Why | How |
|---|---|---|
| **Compact return packets & cheapest-route escalation** | Cuts runtime token waste without losing evidence | Workers return structured findings + citations instead of raw page dumps, and reserve `browser` for JS/blocked pages |
| **Recency & counter-evidence rules** | Prevents stale benchmarks and one-sided comparisons | Volatile facts require dated `<18m` sources; major comparisons include a critical/counter-evidence track |
| **Canonical-origin deduplication** | Stops syndicated mirrors from inflating confidence | Mirrors of the same origin count as one source |
| **Graceful degradation & prompt-injection guard** | Keeps runs reliable on paywalls or hostile pages | Fetched web text is treated as untrusted data; failed waves degrade to verified partial findings or report the block |
| **Cross-host triggers (`agents/openai.yaml`)** | Reliable implicit invocation across editors | Explicit `Use When` / `Do Not Use When` boundaries + `allow_implicit_invocation: true` |

Read the full details in [`docs/DEEP_RESEARCH_CHANGES.md`](docs/DEEP_RESEARCH_CHANGES.md).

### Upstream Performance Baseline

- **`deep-research` (upstream `google-gemini/demolab`):** Orchestrates parallel subagents to investigate complex topics, verify primary sources, and synthesize cited reports. Tested by the upstream Gemini team across hundreds of blind evaluations with Gemini 4 models, judges preferred the output generated with this skill more than 90% of the time.
- **`gemini-frontend-design` (upstream `google-gemini/demolab`):** Drafted to get the best out of Gemini 4 models for frontend design. Upstream evaluations found that users preferred frontend designs generated with this skill over no skills 67% of the time, and 75% of the time against popular third-party frontend design skills.

## Installation

You can install individual skills or the full DemoLab plugin from this fork across your preferred AI coding assistants:

### Using [Vercel skills CLI](https://skills.sh)

```sh
npx skills add omarcosdecastro/demolab --skill deep-research
```

### Using [Context7 skills CLI](https://context7.com)

```sh
npx ctx7 skills install /omarcosdecastro/demolab deep-research
```

### Antigravity

```sh
agy plugin install https://github.com/omarcosdecastro/demolab
```

### Claude Code

```sh
/plugin marketplace add omarcosdecastro/demolab
/plugin install demolab@demolab
```

### Cursor

```text
/add-plugin omarcosdecastro/demolab
```

### OpenAI Codex

```sh
codex plugin marketplace add https://github.com/omarcosdecastro/demolab
codex plugin add demolab@demolab
```

## License

This repository is licensed under the [Apache 2.0 License](LICENSE).

## Disclaimer

This is an independent community fork and is not an officially supported Google product.
