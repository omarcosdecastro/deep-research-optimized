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

Online checks (--check-urls): each URL becomes LIVE, DEAD, BLOCKED or UNKNOWN.
With --wayback, a DEAD URL that still resolves to public addresses can become
STALE when the Internet Archive has a snapshot or LIKELY_HALLUCINATED when
it returns none. The classes follow Rao, Wong and Callison-Burch,
arXiv:2604.03173. Read the cited passage to assess claim support.

Exit status: 0 no errors, 1 errors found, 2 usage or input error.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import ipaddress
import json
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_REPORT_BYTES = 5_000_000
MAX_RANGE = 50
MAX_CITATION_DIGITS = 18
USER_AGENT = "Mozilla/5.0 (compatible; citation-check/3.1)"
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src"}
SOURCE_NAMES = r"(sources|references|bibliography|works cited|fontes|refer[eê]ncias|referencias)"
SOURCES_HEADING = re.compile(rf"^(#{{1,6}})\s*{SOURCE_NAMES}\b", re.IGNORECASE)
SOURCES_LABEL = re.compile(rf"^\s*(?:\*\*|__)?{SOURCE_NAMES}:?(?:\*\*|__)?:?\s*$", re.IGNORECASE)
HEADING = re.compile(r"^(#{1,6})\s")
ENTRY = re.compile(r"^\s*(?:[-*]\s*)?\[(\d+)\]:?\s*(.*)$")
NUMBERED_ENTRY = re.compile(r"^\s*(\d+)\.\s+(.*)$")
HTTP_URL_PATTERN = r"https?://[^\s<>()\[\]\"']+(?:\([^\s<>()]*\)[^\s<>()\[\]\"']*)*"
URL = re.compile(HTTP_URL_PATTERN)
DATE = re.compile(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b")
CLICKABLE = re.compile(rf"\[\[?(\d+)\]?\]\(({HTTP_URL_PATTERN})\)")
MARKER = re.compile(r"\[(\d+(?:\s*[,–-]\s*\d+)*)\](?![(:])")
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")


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


def canonical_url(url: str) -> str:
    """Return a comparison key: same page, different spelling -> same key."""
    parts = urllib.parse.urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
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


def parse_http_url(url: str) -> urllib.parse.SplitResult | None:
    try:
        parts = urllib.parse.urlsplit(url)
        # Reading .port rejects malformed and out-of-range ports.
        if parts.port == 0:
            return None
    except ValueError:
        return None
    if parts.scheme in {"http", "https"} and parts.hostname and parts.username is None:
        return parts
    return None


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
    return raw.rstrip(".,;:")


def parse(text: str) -> Report:
    report = Report()
    lines = text.splitlines()
    in_fence = False
    sources_level = 0
    body_lines: list[tuple[int, str]] = []
    for number, line in enumerate(lines, start=1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = SOURCES_HEADING.match(line)
        if heading or SOURCES_LABEL.match(line):
            sources_level = len(heading.group(1)) if heading else 6
            continue
        other = HEADING.match(line)
        if other and sources_level and len(other.group(1)) <= sources_level:
            sources_level = 0
        entry = ENTRY.match(line) or (NUMBERED_ENTRY.match(line) if sources_level else None)
        is_definition = bool(re.match(r"^\s*\[\d+\]:\s*https?://", line))
        if entry and (sources_level or is_definition):
            citation = citation_number(entry.group(1))
            if citation is None:
                report.issues.append(Issue("error", "invalid_source_number", "source number is too long", number))
            else:
                add_source(report, citation, entry.group(2), number)
            continue
        if not sources_level:
            body_lines.append((number, line))
    for number, line in body_lines:
        scan = INLINE_CODE.sub("", line)
        for match in CLICKABLE.finditer(scan):
            cited = citation_number(match.group(1))
            if cited is None:
                report.issues.append(Issue("error", "invalid_marker", "citation number is too long", number))
                continue
            report.cited.setdefault(cited, number)
            inline_url = match.group(2)
            if not parse_http_url(inline_url):
                report.issues.append(Issue("error", "invalid_url", f"[{cited}] has an invalid inline URL", number))
                continue
            listed = report.sources.get(cited)
            if listed and listed.url and canonical_url(listed.url) != canonical_url(inline_url):
                report.issues.append(Issue(
                    "error", "link_mismatch",
                    f"[{cited}] links to {inline_url} but Sources lists {listed.url}", number))
        scan = CLICKABLE.sub(" ", scan)
        for match in MARKER.finditer(scan):
            citations = expand(match.group(1))
            if not citations:
                detail = f"use numeric markers and ascending ranges of at most {MAX_RANGE} entries"
                report.issues.append(Issue("error", "invalid_marker", detail, number))
            for cited in citations:
                report.cited.setdefault(cited, number)
    check_consistency(report, has_text=bool(text.strip()))
    return report


def add_source(report: Report, number: int, rest: str, line: int) -> None:
    if number in report.sources:
        report.issues.append(Issue("error", "duplicate_number", f"[{number}] is listed twice", line))
        return
    urls = URL.findall(rest)
    url = clean_url(urls[0]) if urls else ""
    if not url:
        report.issues.append(Issue("error", "no_url", f"[{number}] has no http(s) URL", line))
    elif not parse_http_url(url):
        report.issues.append(Issue("error", "invalid_url", f"[{number}] has an invalid source URL", line))
        url = ""
    report.sources[number] = Source(number, url, line, rest.strip())
    if not DATE.search(rest):
        report.issues.append(Issue("warning", "no_date", f"[{number}] has no YYYY-MM-DD date", line))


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


def is_public_host(host: str) -> bool:
    """True when every address of the host is globally routable.

    Raises socket.gaierror or UnicodeError when the host does not resolve.
    """
    for info in socket.getaddrinfo(host, None):
        address = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not address.is_global:
            return False
    return True


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def __init__(self, allow_private: bool) -> None:
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        target = parse_http_url(newurl)
        if target is None:
            raise urllib.error.URLError("redirect to an invalid HTTP(S) URL")
        if not self.allow_private and not is_public_host(target.hostname or ""):
            raise urllib.error.URLError("redirect to a non-public host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_status(url: str, timeout: float, allow_private: bool) -> tuple[str, str]:
    parts = parse_http_url(url)
    if parts is None:
        return "DEAD", "invalid HTTP(S) URL"
    try:
        if not allow_private and not is_public_host(parts.hostname):
            return "UNKNOWN", "skipped non-public host"
    except (socket.gaierror, UnicodeError):
        return "DEAD", "host does not resolve"
    opener = urllib.request.build_opener(PublicRedirects(allow_private))
    last = ""
    for method in ("HEAD", "GET"):
        headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
        if method == "GET":
            headers["Range"] = "bytes=0-1023"
        request = urllib.request.Request(url, method=method, headers=headers)
        try:
            with opener.open(request, timeout=timeout) as response:
                response.read(1024)
                return "LIVE", f"HTTP {response.status}"
        except urllib.error.HTTPError as error:
            error.close()
            last = f"HTTP {error.code}"
            if method == "HEAD":
                continue
            if error.code in (404, 410):
                return "DEAD", last
            if error.code in (401, 403, 429, 451):
                return "BLOCKED", last
            return "UNKNOWN", last
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", error)
            if isinstance(reason, socket.gaierror):
                return "DEAD", "host does not resolve"
            last = str(reason)[:120]
            if method == "GET":
                return "UNKNOWN", last
        except ValueError:
            return "UNKNOWN", "invalid request or redirect URL"
    return "UNKNOWN", last


def wayback_has_snapshot(url: str, timeout: float) -> bool | None:
    parts = parse_http_url(url)
    if parts is None:
        return None
    try:
        if not is_public_host(parts.hostname):
            return None
    except (socket.gaierror, UnicodeError):
        return None
    query = urllib.parse.urlencode({"url": url})
    request = urllib.request.Request(
        f"https://archive.org/wayback/available?{query}", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read(65536).decode("utf-8", "replace"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    closest = (data.get("archived_snapshots") or {}).get("closest") or {}
    return bool(closest.get("available"))


def check_urls(report: Report, timeout: float, workers: int, max_urls: int,
               wayback: bool, allow_private: bool) -> None:
    urls = sorted({source.url for source in report.sources.values() if source.url})
    if len(urls) > max_urls:
        report.issues.append(Issue("warning", "url_limit", f"checked {max_urls} of {len(urls)} URLs"))
        urls = urls[:max_urls]
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = dict(zip(urls, pool.map(lambda u: fetch_status(u, timeout, allow_private), urls)))
    for url, (status, detail) in results.items():
        if status == "DEAD" and wayback:
            snapshot = wayback_has_snapshot(url, timeout)
            if snapshot is True:
                status, detail = "STALE", detail + "; archived snapshot exists"
            elif snapshot is False:
                status, detail = "LIKELY_HALLUCINATED", detail + "; no archived snapshot"
        report.url_status[url] = {"status": status, "detail": detail}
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
    parser.add_argument("report", help="path to the Markdown report")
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

    path = Path(args.report)
    try:
        with path.open("rb") as report_file:
            data = report_file.read(MAX_REPORT_BYTES + 1)
        if len(data) > MAX_REPORT_BYTES:
            print(f"error: {path} is larger than {MAX_REPORT_BYTES} bytes", file=sys.stderr)
            return 2
        text = data.decode("utf-8")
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
        print(json.dumps({"summary": result, "issues": [asdict(i) for i in report.issues],
                          "urls": report.url_status}, indent=2))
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
