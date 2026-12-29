# Deep Research Optimized

**Follow the claim to the source.** This Agent Skill gives research agents a
workflow for testing a hypothesis, comparing options, or reviewing a field.
Each material finding records the source passage, where it appears, and what
it supports.

[Read the example report](docs/example-report.md) · [Try the checker](#quick-start) · [Install the skill](#install-the-skill)

![A cited claim leads to a marked source passage and a note about the limits of the evidence.](docs/assets/banner.svg)

[![CI workflow status](https://github.com/omarcosdecastro/deep-research-optimized/actions/workflows/ci.yml/badge.svg)](https://github.com/omarcosdecastro/deep-research-optimized/actions/workflows/ci.yml)

## How it works

The [example report on citation reliability](docs/example-report.md) records
a study's headline result and the limits of its evidence. You can
read the claim, follow its reference, and see where the evidence stops.

| Check | What you can inspect |
| --- | --- |
| Citation integrity | The marker points to a listed source. The checker flags missing and duplicate entries. It groups arXiv and alphaXiv views of one paper while keeping distinct revisions and pages. |
| URL status | The checker can request each cited URL and report whether it responds or blocks access. |
| Claim support | The agent compares the claim with the cited passage and records the limits of the evidence. |

The workflow counts mirrors as one source and preserves disagreements, blocked
sources, and unanswered questions under **Unresolved**.

<a name="try-the-checker"></a>

## Quick start

With Git and Python 3.11+, check the included report from a fresh clone.

```sh
git clone --depth 1 https://github.com/omarcosdecastro/deep-research-optimized.git
cd deep-research-optimized
python3 skills/deep-research/scripts/check_citations.py docs/example-report.md --strict
```

```text
4 sources, 4 cited, 0 errors, 0 warnings
```

This check runs offline. To trace a citation back to every line that uses it,
pipe a Markdown report into the checker and inspect the JSON citation index.

```sh
python3 skills/deep-research/scripts/check_citations.py - --json < docs/focused-investigation.md
```

The [SQLite investigation](docs/focused-investigation.md) shows what happens
when two connections try to write to one database. You can repeat the check
with Python. See the [usage guide](docs/USAGE.md#check-a-markdown-report)
for URL checks and supported Markdown formats.

## Install the skill

Install the entire [`deep-research` folder](skills/deep-research/) in an Agent
Skills host with web search and source access. The [installation guide](docs/USAGE.md#install-the-skill)
covers manual setup and package commands. Subagents are optional. The workflow
runs tracks in sequence on hosts without them.

Try one of these prompts after setup.

**Investigate one hypothesis**

```text
Investigate whether filesystem cache explains the speedup in published SQLite
benchmarks of repeated reads. Find comparisons between cold and warm runs.
Say what the comparisons can distinguish and what remains open.
```

**Compare several options**

```text
Compare SQLite, DuckDB and PostgreSQL for local analytics. Use primary sources,
state the workload behind each result, and look for evidence that could change
the recommendation.
```

<details>
<summary>How the two research routes work</summary>

A focused investigation follows one question and tests an alternative
explanation. A broad review divides the work into separate tracks. Both
routes reconcile the evidence and record unresolved findings.

```mermaid
flowchart TD
    Q[Research question] --> F[Focused investigation]
    Q --> W[Broad review]
    F --> C[Compare plausible explanations]
    W --> T[Gather evidence across tracks]
    C --> R[Reconcile evidence and check citations]
    T --> R
    R --> D[Report findings and unresolved questions]
```

</details>

## Limitations

The checker can confirm that a link responds. To check whether a source
supports a claim, the agent must read the cited passage. When the passage
is unavailable, the agent records the pair as `UNVERIFIED`.

The studies in the [design notes](docs/EVIDENCE.md) informed the workflow.
This version has no comparative benchmark.

## Project notes

- [Read the skill](skills/deep-research/SKILL.md) and its [report template](skills/deep-research/references/report-template.md).
- [See what changed from the upstream skill](docs/DEEP_RESEARCH_CHANGES.md).
- [Read the changelog](CHANGELOG.md), [report a failed run](CONTRIBUTING.md), or [report a vulnerability privately](SECURITY.md).

[Apache License 2.0](LICENSE). Maintained by Marcos de Castro
([@oMarcosdeCastro](https://x.com/oMarcosdeCastro)). The project started from
Google's [`demolab` skill](https://github.com/google-gemini/demolab/tree/6a5e364114af46a31afd64f833a41e3d83271da6/skills/deep-research).
See [NOTICE](NOTICE) for attribution.
