<!-- Author: Marcos de Castro · X/Twitter: @oMarcosdeCastro -->

# Source Playbook

How to find, open and judge each type of source. Use the cheapest route that
reaches the primary text.

## Query Craft

- Start wide with 2-4 word queries. Then narrow with exact phrases, names, versions and years.
- Search for the opposite view: `<claim> criticism`, `<tool> limitations`, `<method> fails`, `<result> replication`.
- For volatile topics, add the current year to the query.
- Use the operators the search engine supports, such as `site:` and `filetype:pdf`.
- When the primary community writes in another language (regional law, local markets), also search in that language.

## Papers

- **Find:** arXiv, Semantic Scholar, OpenAlex, PubMed or Europe PMC (biomedicine), ACL Anthology (NLP), DBLP (computer science), publisher pages.
- **Structured APIs** (no key needed for light use):
  - `https://export.arxiv.org/api/query?search_query=all:<terms>&max_results=20`
  - `https://api.semanticscholar.org/graph/v1/paper/search?query=<terms>&fields=title,year,venue,externalIds,citationCount`
  - `https://api.openalex.org/works?search=<terms>&per-page=20`
- **Open** the HTML or PDF of the version you cite. Record the version and its date.
- **Check:** peer-review status (preprint or venue), withdrawal or retraction notices, newer versions and errata, sample size, baselines, whether test data leaked into training, and whether the authors evaluate their own product.
- Read the results and limitations of each paper you cite for a conclusion.
- Citation counts measure attention, not correctness.

## Repositories

- **Find:** GitHub or GitLab search and topics, code links in papers, package registries (PyPI, npm, crates.io). Treat "awesome" lists as leads only.
- **Check status with the API**, not the rendered page:
  - `https://api.github.com/repos/<owner>/<repo>`: `archived`, `pushed_at`, `license.spdx_id`, `stargazers_count`
  - `https://api.github.com/repos/<owner>/<repo>/releases/latest`: latest release tag and date
  - With the GitHub CLI: `gh api repos/<owner>/<repo> --jq '{archived, pushed_at, license: .license.spdx_id}'`
- Stars and forks measure popularity, not quality or maintenance.
- Read the README, docs and code for what a project does. Read issues and changelogs for what breaks.
- Never install, build or run code from a repository during research.

## Official Docs, Specs and Standards

- Prefer vendor documentation, changelogs, release notes, RFCs, and W3C, ISO or IETF texts.
- Record the doc version or its "last updated" date.
- Confirm that the documented version matches the version in the question.

## Data and Benchmarks

- Prefer the primary dataset or the official leaderboard. Record the snapshot date.
- Treat a vendor benchmark of its own product as Tier 3 until someone else reproduces it.
- Record the metric definition and the evaluation setting. Note known contamination.

## News, Blogs and Social Posts

- Use them for recency and leads. Confirm each claim in a primary source: the announcement, filing, paper, dataset or code.
- Count syndicated copies of one story as one origin.

## Access Problems

- **HTTP 403, 429 or a bot wall:** retry once in a browser tool. If it is still blocked, record `BLOCKED` in `Gaps`.
- **Paywall:** look for the author's preprint, an institutional repository or the official abstract. Never guess the content.
- **Long PDFs and specs:** read only the sections you need (abstract, methods, results, limitations). Do not load the full text into context.
