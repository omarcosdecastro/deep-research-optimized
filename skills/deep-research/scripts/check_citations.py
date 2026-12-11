#!/usr/bin/env python3
# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Check citation integrity in a Markdown research report.

Offline checks (always run):
  - each inline marker [N] has an entry in the Sources section
  - each source entry is cited at least once
  - each source entry has an http(s) URL and a YYYY-MM-DD date
  - no two entries share a canonical URL
  - each clickable marker [[N]](url) points at the URL listed for N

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
import re
import sys
import urllib.parse
from dataclasses import asdict, dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

# Resolve the bundled helper even with isolated Python or a file-based module loader.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from citation_http import fetch_status, is_public_host, parse_http_url, wayback_has_snapshot
finally:
    sys.path.pop(0)

MAX_REPORT_BYTES = 5_000_000
MAX_RANGE = 50
MAX_CITATION_DIGITS = 18
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src"}
SOURCE_NAMES = r"(sources|references|bibliography|works cited|fontes|refer[eê]ncias|referencias)"
SOURCES_HEADING = re.compile(rf"^(#{{1,6}})\s*{SOURCE_NAMES}(?:\s+\(\d+\))?\s*+:?\s*+#*\s*+$", re.IGNORECASE)
SOURCES_LABEL = re.compile(rf"^\s*(?:\*\*|__)?{SOURCE_NAMES}:?(?:\*\*|__)?:?\s*$", re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s")
ENTRY = re.compile(r"^\s*(?:[-*]\s*)?\[\^?(\d+)\]:?\s*(.*)$")
NUMBERED_ENTRY = re.compile(r"^\s*(\d+)\.\s+(.*)$")
URL = re.compile(r"""https?://[^\s<>"']+""", re.IGNORECASE)
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Balanced parentheses in Markdown destinations, including nested page titles.
PARENS = r"\((?:[^()\s]++|\([^()\s]*\))*\)"
CLICKABLE = re.compile(
    r"(?<![!\\])\[(?P<double>\[)?(?P<number>\d+)(?(double)\])\]\("
    rf'(?P<url>(?:[^()\s]++|{PARENS})*)(?:\s+"[^"]*")?\)'
)
MARKER = re.compile(r"(?<![!\\])\[\^?(\d+(?:\s*[,–-]\s*\d+)*)\]")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)")
DEFINITION = re.compile(r"^\s*\[(?:\^\d+\]:|\d+\]:\s*https?://)", re.IGNORECASE)


@dataclass
class Issue:
    level: str  # "error" or "warning"
    code: str
    detail: str
    line: int = 0


@dataclass
class Source:
    number: int
    url: str
    line: int
    text: str


@dataclass
class Report:
    sources: dict[int, Source] = field(default_factory=dict)
    cited: dict[int, int] = field(default_factory=dict)  # number -> first line
    issues: list[Issue] = field(default_factory=list)
    url_status: dict[str, dict] = field(default_factory=dict)
    cited_lines: dict[int, list[int]] = field(default_factory=dict)

    def cite(self, number: int, line: int) -> None:
        self.cited.setdefault(number, line)
        locations = self.cited_lines.setdefault(number, [])
        if not locations or locations[-1] != line:
            locations.append(line)


def canonical_url(url: str) -> str:
    """Return a comparison key: same page, different spelling -> same key."""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if ":" in host:
        host = f"[{host}]"
    if parts.port and (parts.scheme, parts.port) not in {("http", 80), ("https", 443)}:
        host += f":{parts.port}"
    path = parts.path or "/"
    if host == "arxiv.org":
        match = re.match(r"^/(?:abs|pdf|html)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?$", path)
        if match:
            return f"arxiv.org/abs/{match.group(1)}"
    if len(path) > 1:
        path = path.rstrip("/")
    query = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMS
    ]
    query_text = urllib.parse.urlencode(sorted(query))
    return f"{host}{path}" + (f"?{query_text}" if query_text else "")


def citation_number(value: str) -> int | None:
    digits = value.lstrip("0") or "0"
    if len(digits) <= MAX_CITATION_DIGITS:
        return int(digits)
    return None


def expand(group: str) -> list[int]:
    numbers: list[int] = []
    for piece in re.split(r"\s*,\s*", group):
        bounds = re.split(r"\s*[–-]\s*", piece.strip())
        low = citation_number(bounds[0]) if bounds[0].isdecimal() else None
        if low is None:
            return []
        if len(bounds) == 1:
            numbers.append(low)
            continue
        if len(bounds) != 2 or not bounds[1].isdecimal():
            return []
        high = citation_number(bounds[1])
        if high is None or not 0 <= high - low < MAX_RANGE:
            return []
        numbers.extend(range(low, high + 1))
    return numbers


def clean_url(raw: str) -> str:
    url = raw.rstrip(".,;")
    # Drop Markdown delimiters around a URL while preserving IPv6 and path segments.
    for left, right in (("(", ")"), ("[", "]")):
        excess = url.count(right) - url.count(left)
        if excess > 0 and url.endswith(right * excess):
            url = url[:-excess]
    return url


def parse(text: str) -> Report:
    report = Report()
    lines = text.splitlines()
    fence = ""
    sources_level = 0
    body_lines: list[tuple[int, str]] = []
    for number, line in enumerate(lines, start=1):
        delimiter = FENCE.match(line)
        if fence:
            if delimiter and delimiter[1].startswith(fence) and not line[delimiter.end():].strip():
                fence = ""
            continue
        if delimiter:
            fence = delimiter[1]
            continue
        heading = SOURCES_HEADING.match(line)
        if heading or SOURCES_LABEL.match(line):
            sources_level = len(heading.group(1)) if heading else 6
            continue
        other = HEADING.match(line)
        if other and sources_level and len(other.group(1)) <= sources_level:
            sources_level = 0
        entry = ENTRY.match(line) or (NUMBERED_ENTRY.match(line) if sources_level else None)
        is_definition = DEFINITION.match(line)
        if entry and (sources_level or is_definition):
            citation = citation_number(entry.group(1))
            if citation is None:
                report.issues.append(Issue("error", "invalid_source_number", "source number is too long", number))
            else:
                add_source(report, citation, entry.group(2), number)
            continue
        if not sources_level:
            body_lines.append((number, line))
    # Keep only a per-report cache. Repeated citations often target the same long URL.
    comparison_key = lru_cache(maxsize=256)(canonical_url)
    for number, line in body_lines:
        scan = INLINE_CODE.sub(" ", line)
        for match in CLICKABLE.finditer(scan):
            cited = citation_number(match["number"])
            if cited is None:
                report.issues.append(Issue("error", "invalid_marker", "citation number is too long", number))
                continue
            report.cite(cited, number)
            inline_url = match["url"].removeprefix("<").removesuffix(">")
            if not parse_http_url(inline_url):
                report.issues.append(Issue("error", "invalid_url", f"[{cited}] has an invalid inline URL", number))
                continue
            listed = report.sources.get(cited)
            if listed and listed.url and comparison_key(listed.url) != comparison_key(inline_url):
                report.issues.append(Issue(
                    "error", "link_mismatch",
                    f"[{cited}] destination differs from the URL on line {listed.line}", number))
        scan = CLICKABLE.sub(" ", scan)
        for match in MARKER.finditer(scan):
            citations = expand(match.group(1))
            if scan.startswith("(", match.end()):
                report.issues.append(Issue("error", "invalid_url", "malformed inline destination", number))
            if not citations:
                detail = f"use numeric markers and ascending ranges of at most {MAX_RANGE} entries"
                report.issues.append(Issue("error", "invalid_marker", detail, number))
            for cited in citations:
                report.cite(cited, number)
    check_consistency(report, has_text=bool(text.strip()))
    return report


def add_source(report: Report, number: int, rest: str, line: int) -> None:
    if number in report.sources:
        report.issues.append(Issue("error", "duplicate_number", f"[{number}] is listed twice", line))
        return
    match = URL.search(rest)
    url = clean_url(match[0]) if match else ""
    if not url:
        report.issues.append(Issue("error", "no_url", f"[{number}] has no http(s) URL", line))
    elif not parse_http_url(url):
        report.issues.append(Issue("error", "invalid_url", f"[{number}] has an invalid source URL", line))
        url = ""
    report.sources[number] = Source(number, url, line, rest.strip())
    dates = DATE.findall(URL.sub(" ", rest))
    if not dates:
        report.issues.append(Issue("warning", "no_date", f"[{number}] has no YYYY-MM-DD date", line))
    for value in dates:
        try:
            date.fromisoformat(value)
        except ValueError:
            report.issues.append(Issue("error", "invalid_date", f"[{number}] invalid date {value}", line))


def check_consistency(report: Report, has_text: bool) -> None:
    if not has_text:
        report.issues.append(Issue("error", "empty_report", "the report is empty"))
        return
    if not report.cited and not report.sources and not report.issues:
        report.issues.append(Issue("error", "no_citations", "the report contains no numbered citations"))
    if report.cited and not report.sources:
        report.issues.append(Issue("error", "no_sources", "markers found but no Sources section"))
    for cited, line in sorted(report.cited.items()):
        if report.sources and cited not in report.sources:
            report.issues.append(Issue("error", "missing_source", f"[{cited}] is cited but not listed", line))
    for number, source in sorted(report.sources.items()):
        if number not in report.cited:
            report.issues.append(Issue("warning", "uncited_source", f"[{number}] is listed but never cited", source.line))
    seen: dict[str, int] = {}
    for number, source in sorted(report.sources.items()):
        if not source.url:
            continue
        key = canonical_url(source.url)
        if key in seen:
            report.issues.append(Issue(
                "error", "duplicate_source", f"[{number}] and [{seen[key]}] are the same page", source.line))
        else:
            seen[key] = number


def check_urls(report: Report, timeout: float, workers: int, max_urls: int,
               wayback: bool, allow_private: bool) -> None:
    urls = sorted({source.url for source in report.sources.values() if source.url})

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
        report.url_status = dict(zip(selected, pool.map(check_one, selected)))
    if len(selected) < len(urls):
        report.issues.append(Issue("warning", "url_limit", f"checked {len(selected)} of {len(urls)} URLs"))
        for url in urls[max_urls:]:
            report.url_status[url] = {"status": "SKIPPED", "detail": "URL limit reached"}
    for number, source in sorted(report.sources.items()):
        result = report.url_status.get(source.url)
        if not result:
            continue
        level = {"DEAD": "error", "LIKELY_HALLUCINATED": "error", "STALE": "warning",
                 "BLOCKED": "warning", "UNKNOWN": "warning"}.get(result["status"])
        if level:
            report.issues.append(Issue(
                level, result["status"].lower(), f"[{number}] {source.url} ({result['detail']})", source.line))


def summary(report: Report) -> dict:
    counts: dict[str, int] = {}
    for result in report.url_status.values():
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    return {
        "sources": len(report.sources),
        "cited": len(report.cited),
        "errors": sum(issue.level == "error" for issue in report.issues),
        "warnings": sum(issue.level == "warning" for issue in report.issues),
        "url_status": counts,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check citation integrity in a Markdown report.")
    parser.add_argument("report", help="Markdown file or - for standard input")
    parser.add_argument("--check-urls", action="store_true", help="request each URL (network)")
    parser.add_argument("--wayback", action="store_true", help="ask archive.org about DEAD URLs")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-urls", type=int, default=200)
    parser.add_argument("--allow-private-hosts", action="store_true",
                        help="also request loopback and private-network hosts")
    args = parser.parse_args(argv)

    if not 0 < args.timeout <= 3600:
        parser.error("--timeout must be positive and at most 3600 seconds")
    if not 1 <= args.workers <= 32:
        parser.error("--workers must be between 1 and 32")
    if args.max_urls <= 0:
        parser.error("--max-urls must be positive")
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
    if args.check_urls:
        check_urls(report, args.timeout, args.workers, args.max_urls, args.wayback, args.allow_private_hosts)
    if args.strict:
        for issue in report.issues:
            issue.level = "error"
    result = summary(report)
    if args.json:
        citations = [
            {"number": n, "source_line": report.sources[n].line if n in report.sources else None,
             "cited_lines": report.cited_lines.get(n, [])}
            for n in sorted(report.sources.keys() | report.cited.keys())
        ]
        json.dump({"summary": result, "issues": [asdict(i) for i in report.issues],
                   "urls": report.url_status, "citations": citations}, sys.stdout, indent=2)
        print()
    else:
        for issue in report.issues:
            where = f"line {issue.line}: " if issue.line else ""
            print(f"{issue.level.upper()} {issue.code}: {where}{issue.detail}")
        statuses = ", ".join(f"{k} {v}" for k, v in sorted(result["url_status"].items()))
        print(f"{result['sources']} sources, {result['cited']} cited, "
              f"{result['errors']} errors, {result['warnings']} warnings"
              + (f"; URLs: {statuses}" if statuses else ""))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
