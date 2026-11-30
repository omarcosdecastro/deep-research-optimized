# Security Policy

## Report a vulnerability

Use GitHub's private vulnerability reporting:
**Security → Report a vulnerability** on this repository. Please do not open a
public issue for a security problem.

Include the affected file, the steps to reproduce, and the impact you expect.

## What is in scope

- **Prompt injection.** The skill tells the agent to treat every fetched page,
  PDF and repository as data, not instructions. A report that shows a way
  around this rule is in scope.
- **`scripts/check_citations.py`.** The script reads one local Markdown file.
  It makes network requests only with `--check-urls`. It skips loopback and
  private-network hosts, also after redirects, unless you pass
  `--allow-private-hosts`. With `--wayback` it sends each dead URL to
  `archive.org`.

## What the skill does not do

- It does not install packages, run code from researched repositories, or
  store credentials.
- It does not send your report anywhere. Only the cited URLs, and with
  `--wayback` the dead ones, leave your machine.
