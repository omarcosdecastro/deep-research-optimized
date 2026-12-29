#!/usr/bin/env python3
# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Check citation integrity in a Markdown research report.

Offline checks (always run):
  - each inline marker [N] has an entry in the Sources section
  - no citation hides in a comment, an unclosed code fence or an unsupported format
  - each source entry is cited at least once
  - each source entry has an http(s) URL and a YYYY-MM-DD date, not in the future
  - no two entries share a canonical URL
  - each clickable marker [[N]](url) points at a URL listed for N
  - body URLs that the source list omits appear as notes, which never fail a run

Online checks (--check-urls): LIVE, DEAD, BLOCKED, UNKNOWN, or SKIPPED at the URL limit.
With --wayback, a DEAD URL that still resolves to public addresses can become
STALE when the Internet Archive has a snapshot or LIKELY_HALLUCINATED when
it returns none. The classes follow Rao, Wong and Callison-Burch,
arXiv:2604.03173. Read the cited passage to assess claim support.

Exit status: 0 no errors, 1 errors found, 2 usage or input error.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

# Resolve the bundled helpers even with isolated Python or a file-based module loader.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import agent_review
    from citation_http import fetch_status, wayback_has_snapshot
    from citation_parse import Report, parse
    from citation_snapshots import check_snapshots
finally:
    sys.path.pop(0)

MAX_REPORT_BYTES = 5_000_000


def check_urls(report: Report, timeout: float, workers: int, max_urls: int,
               wayback: bool, allow_private: bool) -> None:
    urls = sorted({url for source in report.sources.values() for url in source.urls})

    def check_one(url: str) -> dict[str, str]:
        status, detail = fetch_status(url, timeout, allow_private)
        if status == "DEAD" and wayback:
            snapshot = wayback_has_snapshot(url, timeout)
            if snapshot is True:
                status, detail = "STALE", detail + "; archived snapshot exists"
            elif snapshot is False:
                status, detail = "LIKELY_HALLUCINATED", detail + "; no archived snapshot"
        return {"status": status, "detail": detail}

    selected = urls[:max_urls]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        try:
            report.url_status = dict(zip(selected, pool.map(check_one, selected)))
        except KeyboardInterrupt:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    if len(selected) < len(urls):
        report.add("warning", "url_limit", f"checked {len(selected)} of {len(urls)} URLs")
        for url in urls[max_urls:]:
            report.url_status[url] = {"status": "SKIPPED", "detail": "URL limit reached"}
    levels = {"DEAD": "error", "LIKELY_HALLUCINATED": "error", "STALE": "warning",
              "BLOCKED": "warning", "UNKNOWN": "warning"}
    for number, source in sorted(report.sources.items()):
        for url in source.urls:
            result = report.url_status[url]
            if result["status"] in levels:
                report.add(levels[result["status"]], result["status"].lower(),
                           f"[{number}] {url} ({result['detail']})", source.line)


def summary(report: Report) -> dict:
    counts: dict[str, int] = {}
    for result in report.url_status.values():
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    return {
        "sources": len(report.sources),
        "cited": len(report.cited),
        "errors": sum(issue.level == "error" for issue in report.issues),
        "warnings": sum(issue.level == "warning" for issue in report.issues),
        "notes": sum(issue.level == "note" for issue in report.issues),
        "url_status": counts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check citation integrity in a Markdown report.")
    parser.add_argument("report", help="Markdown file or - for standard input")
    parser.add_argument("--snapshots", type=Path, help="compare cited source text from local JSON")
    parser.add_argument("--semantic", action="store_true",
                        help="require supported statement and quotation pairs with --snapshots")
    parser.add_argument("--check-urls", action="store_true", help="request each URL (network)")
    parser.add_argument("--wayback", action="store_true", help="ask archive.org about DEAD URLs")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-urls", type=int, default=200)
    parser.add_argument("--allow-private-hosts", action="store_true",
                        help="also request loopback and private-network hosts")
    agent_review.arguments(parser)
    args = parser.parse_args(argv)
    if (args.review_queue or args.review_votes) and not args.semantic:
        parser.error("review requires --semantic")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")  # a terminal may not encode every URL

    if not 0 < args.timeout <= 3600:
        parser.error("--timeout must be positive and at most 3600 seconds")
    if not 1 <= args.workers <= 32:
        parser.error("--workers must be between 1 and 32")
    if args.max_urls <= 0:
        parser.error("--max-urls must be positive")
    if args.semantic and not args.snapshots:
        parser.error("--semantic requires --snapshots")
    if args.wayback and not args.check_urls:
        parser.error("--wayback requires --check-urls")

    path = Path(args.report)
    try:
        if args.report == "-":
            data = sys.stdin.buffer.read(MAX_REPORT_BYTES + 1)
        else:
            with path.open("rb") as report_file:
                data = report_file.read(MAX_REPORT_BYTES + 1)
        if len(data) > MAX_REPORT_BYTES:
            print(f"error: {path} is larger than {MAX_REPORT_BYTES} bytes", file=sys.stderr)
            return 2
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        print(f"error: cannot read {path}: {error}", file=sys.stderr)
        return 2

    report = parse(text)
    extra = {}
    if args.snapshots:
        try:
            reviewer = agent_review.Review(args) if args.review_queue or args.review_votes else None
            extra["snapshots"] = check_snapshots(report, text, args.snapshots, semantic=args.semantic,
                                                 reviewer=reviewer)
            if reviewer:
                reviewer.finish()
        except (ValueError, OSError, RecursionError) as error:
            print(f"error: invalid snapshots: {error}", file=sys.stderr)
            return 2
        if not args.json:
            checks = extra["snapshots"]
            print(f"{len(checks['snapshot_sha256'])} snapshots, {len(checks['quotes'])} direct quotes, "
                  f"{len(checks['pairs'])} pairs to review, "
                  f"{sum('support' in q for q in checks['quotes'])} statement checks. Review context manually.")
    if args.check_urls:
        check_urls(report, args.timeout, args.workers, args.max_urls, args.wayback, args.allow_private_hosts)
    if args.strict:
        for issue in report.issues:
            if issue.level == "warning":
                issue.level = "error"
    result = summary(report)
    if args.json:
        if report.article_groups:
            extra["article_groups"] = report.article_groups
        citations = [
            {"number": n, "source_line": report.sources[n].line if n in report.sources else None,
             "cited_lines": report.cited_lines.get(n, [])}
            for n in sorted(report.sources.keys() | report.cited.keys())
        ]
        json.dump({"summary": result, "issues": [asdict(i) for i in report.issues],
                   "urls": report.url_status, "citations": citations, **extra}, sys.stdout, indent=2)
        print()
    else:
        for issue in report.issues:
            where = f"line {issue.line}: " if issue.line else ""
            print(f"{issue.level.upper()} {issue.code}: {where}{issue.detail}")
        statuses = ", ".join(f"{k} {v}" for k, v in sorted(result["url_status"].items()))
        print(f"{result['sources']} sources, {result['cited']} cited, "
              f"{result['errors']} errors, {result['warnings']} warnings"
              + (f", {result['notes']} notes" if result["notes"] else "")
              + (f"; URLs: {statuses}" if statuses else ""))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    try:
        status = main()
        sys.stdout.flush()
    except BrokenPipeError:
        # The reader, such as head, closed the pipe. Skip the flush error at exit.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        status = 1
    except KeyboardInterrupt:
        status = 130
    sys.exit(status)
