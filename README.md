<p align="center">
  <img src="docs/assets/banner.svg" width="100%" alt="Deep Research Optimized: a question splits into research tracks, one for counter-evidence, which meet at a citation check before the report is delivered">
</p>

<p align="center">
  <a href="https://github.com/omarcosdecastro/deep-research-optimized/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/omarcosdecastro/deep-research-optimized/actions/workflows/ci.yml/badge.svg"></a>
  <a href="CHANGELOG.md"><img alt="Version 3.0.0" src="https://img.shields.io/badge/version-3.0.0-0f766e"></a>
  <a href="https://agentskills.io/specification"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-1d4ed8"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-475569"></a>
</p>

# Deep Research Optimized

A deep research skill for AI agents. It splits a question into parallel
research tracks, ties every claim to text from a primary source, and checks
each citation before you read the report.

It runs in Claude Code, Codex, Gemini CLI, Antigravity, OpenCode, Cursor and
any other host that reads the [Agent Skills](https://agentskills.io) format,
with any model.

## Quickstart

```sh
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research
```

Then ask your agent:

```text
Deep research: compare SQLite, DuckDB and Postgres for local analytics.
Use papers and benchmarks from the last 18 months.
```

For plugin installs and other hosts, see [Install](#install).

## Why this skill

Research agents fail in ways that 2026 studies measured. Each rule in this
skill answers one of those failures.

| Measured failure | What the skill does |
|---|---|
| 3–13% of citation URLs pointed to pages that likely never existed ([Rao et al.](https://arxiv.org/abs/2604.03173)) | Checks every URL before delivery and replaces or removes dead and invented ones |
| Links worked, but frontier models reached only 39–77% factual accuracy against the cited content ([Onweller et al.](https://arxiv.org/abs/2605.06635)) | Binds each claim to a verbatim excerpt and spot-checks the claims that matter most |
| Fact-check accuracy fell about 42% as tool calls grew from 2 to 150 ([Onweller et al.](https://arxiv.org/abs/2605.06635)) | Gives each track a tool-call budget and stops it once its question is answered |
| Agents wrote "stronger claims than warranted" ([Singha Roy et al.](https://arxiv.org/abs/2610.35793)) | States the conditions of each result and reserves strong verbs for strong evidence |
| Agents ignored user restrictions, and early errors carried into later steps ([Zhan et al.](https://arxiv.org/abs/2601.22984)) | Writes the user's constraints down at the start and checks them at the end |

Every source and the rule it shaped: [docs/EVIDENCE.md](docs/EVIDENCE.md).

## How it works

```mermaid
flowchart LR
    Q([Question]) --> O["1. Orient<br/>constraints, effort"]
    subgraph T["2-3. Parallel tracks: brief, gather, bind evidence"]
        A["Track A"]
        B["Track B"]
        C["Counter-evidence"]
    end
    O --> A & B & C
    A & B & C --> R["4. Reconcile<br/>conflicts, gaps"]
    R --> W["5. Write<br/>calibrated claims"]
    W --> V{"6. Verify<br/>citations"}
    V -- "dead URL or<br/>unsupported claim" --> W
    V -- "passes" --> D([Report with<br/>Unresolved section])
```

1. **Orient.** Restate the question, list the user's constraints, and pick an
   effort level: a narrow lookup gets no subagents, a broad survey gets 3–5
   tracks.
2. **Brief.** Each track gets an objective, boundaries, source routes, a
   recency window and a tool-call budget.
3. **Gather.** Tracks open primary sources (papers, repositories, official
   docs, datasets) and return each finding with a verbatim excerpt and its
   location.
4. **Reconcile.** The lead compares tracks, keeps conflicts and minority
   findings visible, and runs at most one gap-fill pass.
5. **Write.** Each claim states its conditions. Derived numbers are
   recomputed. The constraint list is checked again.
6. **Verify.** A script checks citation integrity and URL status. Failed
   citations go back to step 5. For high-stakes reports, a fresh verifier
   checks the most important claims against their sources.

Without subagent tools, the same tracks run one after another.

## What you get

Each report has a two-sentence summary, cited findings, a method note and an
`Unresolved` section. From [docs/example-report.md](docs/example-report.md):

> **Summary.** In 2026 preprints, 3–13% of the citation URLs from LLMs and
> deep research agents pointed to pages that likely never existed, and even
> working links supported their claims in only 39–77% of cases for the
> strongest frontier models [1][2]. A URL check with a repair loop cut dead
> links to under 1%, but it cannot tell whether a live source supports the
> claim [1].
>
> **Unresolved**
> - Single origin: the effect of tool-call count on citation accuracy rests on one paper [2].
> - Gap: none of these four papers tests whether query planning or task decomposition improves citation accuracy.

## Citation checker

The skill includes [`check_citations.py`](skills/deep-research/scripts/check_citations.py),
a standalone script for any Markdown report. It needs Python 3.11 or later
and nothing else.

```sh
python3 skills/deep-research/scripts/check_citations.py report.md --check-urls --wayback
```

```text
ERROR likely_hallucinated: line 4: [1] https://arxiv.org/abs/2699.99999 (HTTP 404; no archived snapshot)
ERROR likely_hallucinated: line 5: [2] https://this-host-does-not-exist-zz9.example-invalid.org/paper (host does not resolve; no archived snapshot)
3 sources, 3 cited, 2 errors, 0 warnings; URLs: LIKELY_HALLUCINATED 2, LIVE 1
```

| Mode | What it checks |
|---|---|
| Default (offline) | Markers without a source, sources never cited, missing URL or date, the same page listed twice, clickable markers that point somewhere else |
| `--check-urls` | Each URL is `LIVE`, `DEAD`, `BLOCKED` (401, 403, 429) or `UNKNOWN` |
| `--wayback` | A `DEAD` URL becomes `STALE` if the Internet Archive has a copy, or `LIKELY_HALLUCINATED` if it has none |

Other flags: `--json` for machine output and `--strict` to treat warnings as
errors. Exit status is 0 when clean, 1 when errors remain, 2 for bad input.
The script skips loopback and private-network hosts by default.

A live URL does not prove that the source supports the claim. That is why
step 6 also checks claims against their sources.

## Install

The skill lives in [`skills/deep-research/`](skills/deep-research/). Every
method below installs that folder.

<details>
<summary><b>Any host: <code>skills</code> CLI</b></summary>

```sh
# Current project
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research

# All projects, one host (claude-code, codex, cursor, gemini-cli, opencode, antigravity)
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research -g -a claude-code
```

Context7 alternative:

```sh
npx ctx7@0.13.1 skills install /omarcosdecastro/deep-research-optimized deep-research
```

</details>

<details>
<summary><b>Claude Code</b></summary>

```text
/plugin marketplace add omarcosdecastro/deep-research-optimized
/plugin install deep-research-optimized@deep-research-optimized
```

</details>

<details>
<summary><b>OpenAI Codex</b></summary>

```sh
codex plugin marketplace add https://github.com/omarcosdecastro/deep-research-optimized
codex plugin add deep-research-optimized@deep-research-optimized
```

</details>

<details>
<summary><b>Cursor</b></summary>

```text
/add-plugin omarcosdecastro/deep-research-optimized
```

</details>

<details>
<summary><b>Antigravity</b></summary>

```sh
agy plugin install https://github.com/omarcosdecastro/deep-research-optimized
```

</details>

<details>
<summary><b>Gemini CLI</b></summary>

```sh
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research -g -a gemini-cli
```

Or clone the repository and link the folder:

```sh
gemini skills link ./deep-research-optimized/skills/deep-research
```

</details>

<details>
<summary><b>OpenCode</b></summary>

```sh
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research -g -a opencode
```

Or copy `skills/deep-research` to `~/.config/opencode/skills/deep-research`
(all projects) or `.opencode/skills/deep-research` (one project).

</details>

<details>
<summary><b>Any other host</b></summary>

Copy `skills/deep-research` into the folder where your host loads skills.
The skill needs web search and web fetch tools. Subagents are optional.

</details>

## FAQ

**Does it need an API key?** No. The skill uses the search, fetch and
subagent tools your host already has. The citation checker makes plain HTTP
requests.

**How is this different from the deep research mode in a chat app?** This
skill runs inside your own agent, with your tools and your files. You see the
evidence for each claim, and you can rerun the citation check yourself.

**Is there a benchmark for this version?** Not yet. The upstream skill was
evaluated by its authors (see [docs/EVIDENCE.md](docs/EVIDENCE.md)). The rules
added here come from published measurements of failure modes, not from an
A/B test of this skill. A comparison run is a welcome contribution.

## Repository layout

```text
skills/deep-research/
├── SKILL.md                       # workflow, rules, definition of done
├── agents/openai.yaml             # display metadata for Codex-style hosts
├── references/
│   ├── report-template.md         # constraint ledger, track brief, report skeleton
│   ├── source-playbook.md         # how to find and judge each source type
│   └── triangulation-rubric.md    # packet format, tiers, confidence, verdicts
└── scripts/check_citations.py     # citation integrity and URL checks
docs/                              # evidence, changes from upstream, example report
tests/                             # checker and package tests (run in CI)
```

## Contributing

Reports of failed research runs help the most. See
[CONTRIBUTING.md](CONTRIBUTING.md) for how to report one and how to run the
checks. For security issues, see [SECURITY.md](SECURITY.md). Everyone in the
project follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## License and attribution

[Apache License 2.0](LICENSE). Maintained by Marcos de Castro
([@oMarcosdeCastro](https://x.com/oMarcosdeCastro)).

This project started as the `deep-research` skill from
[`google-gemini/demolab`](https://github.com/google-gemini/demolab) (commit
`6a5e364`). [`NOTICE`](NOTICE) and
[docs/DEEP_RESEARCH_CHANGES.md](docs/DEEP_RESEARCH_CHANGES.md) list what
changed. It is an independent project and not an official Google product.
