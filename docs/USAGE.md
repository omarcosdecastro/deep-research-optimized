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
format. The checker accepts Markdown reference definitions and ranges of up
to 50 citations per marker.

| Option | What it does |
| --- | --- |
| `--strict` | Treat warnings as errors. |
| `--json` | Print counts, issues with line numbers, and any URL results as JSON. |
| `--check-urls` | Make HTTP requests. Report `LIVE`, `DEAD`, `BLOCKED`, or `UNKNOWN`. |
| `--wayback` | With URL checks enabled, send dead URLs that still resolve to public addresses to the Internet Archive. Report `STALE` when a snapshot exists or `LIKELY_HALLUCINATED` when the service returns no snapshot. |

The checker exits with status 0 for a clean result, 1 for errors, and 2 for
invalid input. It reads UTF-8 files up to 5,000,000 bytes. The URL result
describes reachability. Assess claim support against the source text.
See the [security policy](../SECURITY.md) before checking URLs in a report
from an untrusted source.
