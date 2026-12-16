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
- **`scripts/check_citations.py`.** The script reads a local Markdown file or standard input.
  Use offline checks for untrusted reports. With `--check-urls`, the checker
  connects only to public addresses by default, including after redirects.
  It checks the same address it connects to. With a proxy configured, the
  proxy resolves the name, so that guarantee does not apply.
  Run untrusted URL checks in an environment with network isolation.
  `--allow-private-hosts` opts into requests to private addresses.

## What the skill does not do

- It does not install packages, run code from researched repositories, or
  store credentials.
- The offline checker processes the report locally. An online check sends HTTP
  requests to the cited sites. When a host does not resolve, the checker
  looks up `example.com` to tell a missing host from a DNS outage. With `--wayback`, it also sends dead URLs that
  still resolve to public addresses to `archive.org`. Review the URLs for
  sensitive data before using either option.
