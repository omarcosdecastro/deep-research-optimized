# Install and use Deep Research

## Install the skill

Use a host that reads [Agent Skills](https://agentskills.io/specification)
and can search the web and read sources. The optional checker uses Python 3.11+
with the standard library.

### Install by folder

Clone the repository or download a [release](https://github.com/omarcosdecastro/deep-research-optimized/releases).
Copy the whole `skills/deep-research` directory to a skill folder that your
host scans. Keep `SKILL.md`, `references/` and `scripts/` together.

| Host | Project skill folder |
| --- | --- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/` |
| [Codex](https://developers.openai.com/codex/skills) | `.agents/skills/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.gemini/skills/` |
| [OpenCode](https://opencode.ai/docs/skills/) | `.opencode/skills/` |
| [Cursor](https://cursor.com/docs/skills) | `.cursor/skills/` |

For Antigravity or another compatible host, follow its documented skill
folder. Open a fresh chat in the project and ask the agent to use the
`deep-research` skill.

### Install with the skills CLI

With Node.js 22.20+ and npm, inspect the available skill before installing it.

```sh
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --list
npx skills@1.9.1 add omarcosdecastro/deep-research-optimized --skill deep-research
```

The installer prompts for the host when needed. Use `-g -a <host>` for a
user-level install on one host. The repository name in these commands tracks
its default branch. To control the source version, use a release archive
and the folder method.

### Plugin installation

Use your host's plugin UI or command if you already manage skills as plugins.

<details>
<summary>Claude Code and Codex commands</summary>

In Claude Code, run these commands inside the chat.

```text
/plugin marketplace add omarcosdecastro/deep-research-optimized
/plugin install deep-research-optimized@deep-research-optimized
```

In a terminal with a Codex CLI that supports plugins, run these commands.

```sh
codex plugin marketplace add https://github.com/omarcosdecastro/deep-research-optimized
codex plugin add deep-research-optimized@deep-research-optimized
```

</details>

## Check a Markdown report

Use this command from the repository root.

```sh
python3 skills/deep-research/scripts/check_citations.py report.md --strict
```

The [template](../skills/deep-research/references/report-template.md)
uses numeric markers such as `[1]` or `[[1]](https://example.org/paper)`.
Give each entry under `## Sources` an HTTP(S) URL and a date in `YYYY-MM-DD`
format outside the URL. The checker accepts Markdown reference definitions,
numeric footnotes such as `[^1]` with a single-line `[^1]:` definition, and
ascending ranges of up to 50 citations. A marker can carry a locator, as in
`[1, p. 5]`. Use one numbering sequence across formats. Keep links and inline
code on one line, and lines under 20,000 characters.

The checker reads `[2024]` or `[0, 1]` in prose as citations. Put bracketed
numbers that are not citations in inline code. HTML comments and fenced code
are not checked.

A URL in the body that the source list omits appears as an `unlisted_url`
note. Notes never change the exit status, even with `--strict`. URL checks
cover the source list only.

### Trace a source back to the report

Pass `-` to read from standard input. This example needs no network connection.

```sh
python3 skills/deep-research/scripts/check_citations.py - --json <<'REPORT'
The first finding [^1].
A second finding cites the same source [^1].

[^1]: Example — https://example.org/paper — 2026-01-01
REPORT
```

The `citations` array in the output links source 1 on line 4 to both findings.

```json
{"number": 1, "source_line": 4, "cited_lines": [1, 2]}
```

A missing entry has a null `source_line`. An unused entry has an empty
`cited_lines` list. Line numbers start at 1. A citation repeated on one line
appears once for that line.

### Checker options

| Option | What it does |
| --- | --- |
| `--strict` | Treat warnings as errors. |
| `--json` | Print the summary, issues, citation index and URL results as JSON. |
| `--check-urls` | Make HTTP requests. Report `LIVE`, `DEAD`, `BLOCKED`, or `UNKNOWN`. |
| `--max-urls N` | Check the first N distinct URLs in sorted order. The default is 200. The remaining URLs appear as `SKIPPED` with a coverage warning. |
| `--workers N` | Run 1 to 32 concurrent URL checks. The default is 8. |
| `--timeout N` | Set a socket timeout in seconds, greater than 0 and at most 3600. The default is 10. One URL can use up to three times this value. DNS lookups can add time. |
| `--wayback` | With URL checks enabled, send dead URLs that still resolve to public addresses to the Internet Archive. Report `STALE` when a snapshot exists or `LIKELY_HALLUCINATED` when the service returns no snapshot. |

The checker exits with status 0 for a clean result, 1 for errors, and 2 for
invalid input. It reads up to 5,000,000 bytes of UTF-8 from a file or pipe.
Keep the three files in `scripts/` together if you copy them.
`UNKNOWN` covers server errors, DNS outages and deep links that redirect to
the site root. The URL result describes reachability. Assess claim support against the source text.
See the [security policy](../SECURITY.md) before checking URLs in a report
from an untrusted source.
