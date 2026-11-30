## What this changes

<!-- One or two sentences. -->

## Why

<!-- The failure this fixes: a failed run, an issue, or a source in docs/EVIDENCE.md. -->

Fixes #

## Checks

- [ ] `python3 -m unittest discover -s tests -v` passes
- [ ] `python3 skills/deep-research/scripts/check_citations.py docs/example-report.md --strict` passes
- [ ] `CHANGELOG.md` has an entry under `Unreleased`
- [ ] The skill stays host-neutral (no machine paths or private tool names)
- [ ] New claims or rules link to their evidence
