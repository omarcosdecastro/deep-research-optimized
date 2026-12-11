# Contributing

Thanks for helping improve Deep Research Optimized. Bug reports, failed
research runs, and pull requests are all welcome.

## Report a failed run

The most useful report is a research run that went wrong. Include:

1. The host and model (for example, Claude Code with a given model, or Codex).
2. The prompt you used.
3. What went wrong: an invented citation, a claim stronger than its source, a
   stalled track, a skipped constraint.
4. The report, or the part of it that shows the problem.

## Change the skill

1. Fork the repository and create a branch.
2. Edit the files under [`skills/deep-research/`](skills/deep-research/).
3. Run the checks:

   ```sh
   python3 -m unittest discover -s tests -v
   python3 skills/deep-research/scripts/check_citations.py docs/example-report.md --strict
   ```

4. Add a line to [`CHANGELOG.md`](CHANGELOG.md) under `Unreleased`.
5. Open a pull request that explains the failure the change fixes.

## Rules for skill files

- **Stay host-neutral.** The skill must work in any Agent Skills host. Do not
  add machine paths, private tools, or names of skills that only exist on
  your computer. `tests/test_skill_package.py` checks for machine paths. To
  also block your own private names, set
  `DEEP_RESEARCH_DENYLIST="name-a|name-b"` when you run the tests.
- **Keep `SKILL.md` small.** The spec recommends under 500 lines and about
  5,000 tokens. Put details in `references/`.
- **Back claims with evidence.** A change that claims better results should
  link to the paper, benchmark or test run that shows it. See
  [`docs/EVIDENCE.md`](docs/EVIDENCE.md).
- **Keep the scripts on the standard library.** No new dependencies.
- **Bump versions together.** `SKILL.md`, `agents/openai.yaml` and every
  plugin manifest carry the same version. The tests fail when they differ.

## Optional repository checks

The Python checker and skill work without RepoKeel. To review repository
changes with the pinned [RepoKeel checkout](https://github.com/omarcosdecastro/repokeel/tree/9f6b6f5c40ffb037cdb0184aade189fc445ec250),
run these commands from a trusted Git clone with Node.js 20 or later.

```sh
git submodule update --init -- tools/repokeel
node tools/repokeel/bin/readme-check.mjs --path . --strict
```

For the full audit, use pnpm 10.33.0 to link the workspace packages.

```sh
pnpm --dir tools/repokeel install --frozen-lockfile --offline --ignore-scripts
node tools/repokeel/packages/cli/bin/repokeel.js audit --path . --strict
node tools/repokeel/packages/cli/bin/repokeel.js share check --path . --strict
```

The sharing check compares the committed pin, the staged pin and the
checkout in `tools/repokeel`. It checks the pinned files, staged changes and
working files. A missing checkout or a different commit fails strict mode.

When reviewing a proposed pin, run the check from a separate, trusted
RepoKeel checkout. Review the dependency change before running its code.

## License

By contributing, you agree that your contribution is licensed under the
[Apache License 2.0](LICENSE).
