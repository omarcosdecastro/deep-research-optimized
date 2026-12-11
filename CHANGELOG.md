# Changelog

All notable changes to this project. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.2.1...HEAD
[3.2.1]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.2.0...v3.2.1
[3.2.0]: https://github.com/omarcosdecastro/deep-research-optimized/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/omarcosdecastro/deep-research-optimized/releases/tag/v3.1.0
[3.0.0]: https://github.com/omarcosdecastro/deep-research-optimized/releases/tag/v3.0.0
