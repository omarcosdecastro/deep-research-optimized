# Changelog

All notable changes to this project. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [3.10.0] - 2026-12-29

- Test on macOS and Windows in CI, as well as Linux.
- Group arXiv, alphaXiv and arXiv DOI views in JSON. Keep distinct revisions and pages, and flag repeated locators.
- Check clickable citations for conflicting revisions and pages. Preserve page fragments on other documents.
- Record search filters and missing experiment inputs when reviewing research.

## [3.9.0] - 2026-12-24

- Prioritize critical decisions, bound calls and resume within one trusted batch. File replay cannot approve evidence.

## [3.8.0] - 2026-12-22

- Route intact outside-grammar cases to two host reviewers. Keep screening, votes and unresolved cases.

## [3.7.0] - 2026-12-22

- Check directional paraphrases in English and Brazilian Portuguese. Preserve
  the literal quote gate and report the reason `paraphrase` for inferred support.

## [3.6.0] - 2026-12-22

- Extend offline evidence parsing for bilingual technical noun phrases, year-first
  comparisons, percentage words, version ranges and named members of lists.
  Do not treat a missing list member as an explicit denial.

## [3.5.0] - 2026-12-22

- Check simple English and Brazilian Portuguese statements against the cited passage
  with [semantic review](skills/deep-research/references/snapshot-review.md#statement-review).
  Recognized disagreements can now fail strict snapshot checks. Reports without
  snapshots keep their previous behavior.

## [3.4.0] - 2026-12-19

- Check quotations and flag possible republications offline with the optional
  [snapshot file](skills/deep-research/references/snapshot-review.md). Existing invocations retain their output.

## [3.3.0] - 2026-12-16

Reports that passed 3.2.1 can fail this version, because the checker now sees
citations it used to skip.

### Security

- Connect only to the address that passed the public-address check. A DNS answer that changed between the check and the connection could reach a private host.
- Treat IPv6 addresses that wrap a private IPv4 address, such as NAT64, as private.
- Stop a URL check after three times `--timeout`. A server that sent headers slowly could hold a worker far longer.
- Close redirect responses without reading their bodies.
- Bound line length, URL length and total citations, so a hostile report cannot stall the checker.
- Reject invisible and control characters in URLs.

### Fixed

- Report a missing source cited as `[1; 9]`, `[9, p. 5]` or a link with escaped brackets, or cited after the source list.
- Ignore source lists and markers inside HTML comments. Warn when a comment or code fence never closes.
- Report citation tokens left by assistant tools, and named footnotes.
- Read `[1]–[3]` as a range.
- Read wrapped source entries, `1)` lists, numbered or combined headings, and source headings in more languages.
- Check every URL in a source entry. Strip Markdown and CJK punctuation around it.
- Compare percent-encoded and internationalized URLs correctly. Keep `?ref=` values and `#/` routes distinct.
- Report `UNKNOWN` when DNS is unavailable. An offline machine used to mark every source `DEAD`.
- Report `UNKNOWN` when a deep link redirects to the site root.
- Exit without a traceback when the reader closes the pipe or the terminal cannot encode a URL.

### Added

- A `future_date` warning, and an `unlisted_url` note for body URLs that the source list omits. Notes never fail a run.
- Skill rules for private data in queries, instructions inside track packets, and moved pages.
- `scripts/citation_parse.py`. Copy the whole `scripts/` directory when you update.

## [3.2.1] - 2026-12-11

- Check more home path formats in the package tests without triggering a false alarm in the test source.
- Pin RepoKeel 0.8.0 to check the initialized submodule during `share check --strict`.

## [3.2.0] - 2026-12-11

- Review Markdown from standard input with `-`. JSON now includes each citation's source line and the lines that cite it.
- Check numeric GitHub footnotes, calendar dates and links on nonstandard ports. Ignore inline code, images and fenced examples in the documented formats.
- Report invalid network options, inconclusive DNS failures, malformed archive replies and skipped URL checks. Keep network requests optional.
- Try a reproducible SQLite investigation and a report template that passes the offline checker.
- Keep the entire `scripts/` directory when updating. The checker now loads `citation_http.py` from that folder.
- Contributors can initialize the pinned RepoKeel 0.7.0 submodule for repository checks. See [Contributing](CONTRIBUTING.md#optional-repository-checks).

## [3.1.0] - 2026-12-07

### Added

- A focused investigation route for testing a hypothesis against a plausible alternative. The brief names the available comparison and the report records inconclusive results.
- An `UNVERIFIED` outcome for claim-source pairs whose relevant text cannot be inspected. The method records how many checks reached that outcome.
- A usage guide for installation and citation checker options.
- `AGENTS.md` with the real test commands and repository rules, and a Copilot pointer to it.
- `CODE_OF_CONDUCT.md`, issue forms (failed research run, checker bug, feature request) and a pull request template.
- `.github/dependabot.yml` to keep the SHA-pinned actions current.
- `llms.txt` with a map of the repository for language models.

### Changed

- The README opens with a worked report and a runnable checker example. The README banner and social preview use the same visual identity.
- The usage guide pins the optional installer to `skills@1.9.1`.
- The link test reads tracked files through `git ls-files`, so ignored local folders never affect it.

### Fixed

- Report errors for missing citations, invalid numeric markers, malformed URLs, and invalid UTF-8. Read at most the report size limit plus one byte.
- Match clickable citation URLs that contain parentheses. Confirm failed `HEAD` requests with `GET` before reporting an HTTP status.
- Limit Internet Archive lookups to URLs that still resolve to public addresses.

## [3.0.0] - 2026-11-29

Each change below answers a failure measured in 2026 evaluations of deep
research agents. [`docs/EVIDENCE.md`](docs/EVIDENCE.md) maps each change to
its source.

### Added

- `scripts/check_citations.py`: offline citation integrity checks and optional
  URL checks (`LIVE`, `DEAD`, `BLOCKED`, `UNKNOWN`, `STALE`,
  `LIKELY_HALLUCINATED`). Standard library only.
- Step 6 of the workflow: integrity, existence and support checks, with a
  repair loop for dead or invented URLs.
- Constraint ledger: the agent writes down the user's restrictions in step 1
  and checks them in step 5.
- Effort table: number of tracks and tool-call budget per question type.
- Evidence binding: each finding carries a verbatim excerpt and a locator.
- Claim calibration rules against overstated conclusions.
- Rule to recompute derived numbers and show the calculation.
- `references/source-playbook.md`: how to find and judge papers,
  repositories, docs, datasets and news, with structured API routes.
- `references/report-template.md`: constraint ledger, track brief and report
  skeleton.
- `CONTRADICTED` verdict and a claim error table in the triangulation rubric.
- Tests for the checker and the package, a CI workflow, `NOTICE`,
  `SECURITY.md` and an example report.

### Changed

- One version for the skill and every plugin manifest. Plugin manifests jump
  from 1.2.0 to 3.0.0 to match the skill.
- Author metadata now names the maintainer. Upstream attribution moved to
  `metadata.upstream` and `NOTICE`.
- `CONTRIBUTING.md` and `CODEOWNERS` now describe this project instead of the
  upstream repository.
- Preprints are Tier 2, labeled as preprints. Vendor benchmarks of their own
  product are Tier 3.

## [2.0.0] - 2026-11-28

### Added

- Compact track packet, recency windows, counter-evidence track, mirror
  deduplication, graceful degradation, and the triangulation rubric.
- `Use When` and `Do Not Use When` boundaries and `agents/openai.yaml`.

## [1.0.0] - 2026-11-27

- Upstream `deep-research` skill from
  [`google-gemini/demolab`](https://github.com/google-gemini/demolab) at
  commit `6a5e364`.

[Unreleased]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.9.0...HEAD
[3.9.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.8.0...v3.9.0
[3.8.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.7.0...v3.8.0
[3.7.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.4.0...v3.5.0
[3.4.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.2.1...v3.3.0
[3.2.1]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.2.0...v3.2.1
[3.2.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/omarcosdecastro/deep-research-optimized/releases/tag/v3.1.0
[3.0.0]: https://github.com/omarcosdecastro/deep-research-optimized/releases/tag/v3.0.0
