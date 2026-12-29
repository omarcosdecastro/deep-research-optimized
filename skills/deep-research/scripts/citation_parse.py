# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Read numbered citations and their source list from a Markdown report."""
from __future__ import annotations

import re
import urllib.parse
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from citation_http import parse_http_url, request_url
from paper_identity import Paper, article_key, compatible

MAX_RANGE = 50
MAX_CITATION_DIGITS = 18
# Bounds on hostile input. Several patterns below cost quadratic time per line.
MAX_LINE_CHARS = 20_000
MAX_CITATIONS = 100_000
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref_src"}

SOURCE_NAME = (
    r"(?:sources|references|bibliography|works cited|fontes|refer[eê]ncias|bibliografia|fuentes"
    r"|bibliograf[ií]a|r[eé]f[eé]rences|bibliographie|quellen|literaturverzeichnis|fonti|riferimenti"
    r"|参考文献|参考资料|來源|来源|出典|참고문헌|источники)"
)
SOURCE_TITLE = rf"{SOURCE_NAME}(?:\s+(?:and|&|e|y|et|und)\s+{SOURCE_NAME})?"
SOURCES_HEADING = re.compile(
    rf"^ {{0,3}}(#{{1,6}})\s*+(?:\d+(?:\.\d+)*\.?\s+)?(?:\*\*|__)?{SOURCE_TITLE}"
    r"(?:\s+\(\d+\))?\s*+:?(?:\*\*|__)?:?\s*+#*\s*+$", re.IGNORECASE)
SOURCES_LABEL = re.compile(rf"^\s*(?:\*\*|__)?{SOURCE_TITLE}:?(?:\*\*|__)?:?\s*$", re.IGNORECASE)
HEADING = re.compile(r"^ {0,3}(#{1,6})\s")
UNDERLINE = re.compile(r"^ {0,3}(?:(=+)|-{2,})\s*$")
ENTRY = re.compile(r"^\s*(?:[-*+]\s*)*(?:\\?\[)?\\?\[\^?(\d+)\\?\](?:\\?\])?(?:\*\*)?[:.]?\s*(.*)$")
NUMBERED_ENTRY = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
DEFINITION = re.compile(r"^\s*\[(?:\^\d+\]:|\d+\]:\s*<?https?://)", re.IGNORECASE)
URL = re.compile(r"""https?://[^\s<>"'`“”«»。，、；！？（）「」『』【】《》]+""", re.IGNORECASE)
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# Balanced parentheses in Markdown destinations, including nested page titles.
PARENS = r"\((?:[^()\s]++|\([^()\s]*\))*\)"
DESTINATION = rf'\((?P<url>(?:[^()\s]++|{PARENS})*)(?:\s+"[^"]*")?\)'
# Accepts [1](url), [[1]](url) and the escaped form [\[1\]](url).
CLICKABLE = re.compile(
    rf"(?<![!\\])\[(?P<inner>\\?\[)?(?P<number>\d+)(?(inner)\\?\])\]{DESTINATION}")
LOCATOR = (r"(?:pp?\.|§|sec(?:tions?|s?\.)|ch(?:apters?|\.)|tables?\b|fig(?:ures?|s?\.)|v\d"
           r"|app(?:endix|\.)|eq(?:uation|s?\.)|lines?\b|par(?:agraph|a\.))[^\[\]]{0,80}")
MARKER = re.compile(
    rf"(?<![!\\])\[\^?(\d+(?:\s*[,;–—-]\s*\d+)*)(?:\s*[,;:]?\s+{LOCATOR})?\]", re.IGNORECASE)
SPLIT_RANGE = re.compile(r"(?<![!\\])\[(\d{1,9})\][–—-]\[(\d{1,9})\](?!\()")
NAMED_FOOTNOTE = re.compile(r"(?<![!\\])\[\^[^\]\s]+\]")
# Citation tokens that assistants sometimes leave in exported text.
TOOL_MARKER = re.compile(
    r"【\d+(?::\d+)?†[^】]{0,80}】|(?:\b|cite)turn\d+(?:search|view|news|fetch|file|academia)\d+"
    r"|\[cite(?:_start|:\s*[\d,\s]+)\]|contentReference\[oaicite:")
FENCE = re.compile(r"^\s*(`{3,}(?=[^`]*$)|~{3,})")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)")


@dataclass
class Issue:
    level: str  # "error", "warning" or "note"; --strict leaves notes alone
    code: str
    detail: str
    line: int = 0


@dataclass
class Source:
    number: int
    urls: list[str]
    line: int
    text: str

    @property
    def url(self) -> str:
        return self.urls[0] if self.urls else ""


@dataclass
class Report:
    sources: dict[int, Source] = field(default_factory=dict)
    cited: dict[int, int] = field(default_factory=dict)  # number -> first line
    issues: list[Issue] = field(default_factory=list)
    url_status: dict[str, dict] = field(default_factory=dict)
    cited_lines: dict[int, list[int]] = field(default_factory=dict)
    # Markers inside the source list. They need an entry but do not count as use.
    mentioned: dict[int, int] = field(default_factory=dict)
    article_groups: dict[str, list[dict]] = field(default_factory=dict)

    def add(self, level: str, code: str, detail: str, line: int = 0) -> None:
        self.issues.append(Issue(level, code, detail, line))

    def cite(self, number: int, line: int) -> None:
        self.cited.setdefault(number, line)
        locations = self.cited_lines.setdefault(number, [])
        if not locations or locations[-1] != line:
            locations.append(line)


def _normalize_escape(match: re.Match) -> str:
    character = chr(int(match[1], 16))
    unreserved = character.isascii() and (character.isalnum() or character in "-._~")
    return character if unreserved else match[0].upper()


def canonical_url(url: str) -> str:
    """Return a comparison key: same page, different spelling -> same key."""
    raw = urllib.parse.urlsplit(url.strip())
    parts = urllib.parse.urlsplit(re.sub(r"%([0-9a-fA-F]{2})", _normalize_escape, request_url(raw)))
    host = (parts.hostname or "").rstrip(".")
    host = host.removeprefix("www.")
    if host == "dx.doi.org":
        host = "doi.org"
    if ":" in host:
        host = f"[{host}]"
    if parts.port and (parts.scheme, parts.port) not in {("http", 80), ("https", 443)}:
        host += f":{parts.port}"
    path = parts.path or "/"
    if host == "doi.org":
        path = path.lower()
    if host == "arxiv.org":
        match = re.match(
            r"^/(?:abs|pdf|html)/(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?(?:\.pdf)?/?$", path)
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
    # "#/page" and "#!page" select a page in single-page sites. Other fragments do not.
    route = f"#{raw.fragment}" if raw.fragment.startswith(("/", "!")) else ""
    return f"{host}{path}" + (f"?{query_text}" if query_text else "") + route


def citation_number(value: str) -> int | None:
    digits = value.lstrip("0") or "0"
    if len(digits) <= MAX_CITATION_DIGITS:
        return int(digits)
    return None


def expand(group: str) -> list[int]:
    numbers: list[int] = []
    for piece in re.split(r"\s*[,;]\s*", group):
        bounds = re.split(r"\s*[–—-]\s*", piece.strip())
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
    """Drop Markdown and sentence punctuation after a URL. Keep IPv6 and path brackets."""
    url = raw
    while True:
        before = url
        url = url.rstrip(".,;:!?*|’")
        for left, right in (("(", ")"), ("[", "]")):
            excess = url.count(right) - url.count(left)
            trailing = len(url) - len(url.rstrip(right))
            if min(excess, trailing) > 0:
                url = url[:-min(excess, trailing)]
        if url == before:
            return url


def visible_lines(text: str, report: Report) -> Iterator[tuple[int, str]]:
    """Yield the lines a reader can see. Skip fenced code and HTML comments."""
    fence = ""
    opened = 0
    in_comment = False
    # str.splitlines also breaks on form feeds and U+2028, which shifts line numbers.
    for number, line in enumerate(re.split(r"\r\n|\r|\n", text), start=1):
        if len(line) > MAX_LINE_CHARS:
            report.add("error", "long_line", f"line not checked: over {MAX_LINE_CHARS} characters", number)
            continue
        if not in_comment:
            delimiter = FENCE.match(line)
            if fence:
                if delimiter and delimiter[1].startswith(fence) and not line[delimiter.end():].strip():
                    fence = ""
                continue
            if delimiter:
                fence, opened = delimiter[1], number
                continue
        if not in_comment and "<!--" not in line:
            yield number, line
            continue
        masked = INLINE_CODE.sub(lambda code: " " * len(code[0]), line)
        kept, position = [], 0
        while True:
            if in_comment:
                end = line.find("-->", position)
                if end < 0:
                    break
                position, in_comment = end + 3, False
            start = masked.find("<!--", position)
            if start < 0:
                kept.append(line[position:])
                break
            kept.append(line[position:start])
            position, in_comment, opened = start + 4, True, number
        yield number, "".join(kept)
    if fence:
        report.add("warning", "unclosed_fence", "code fence never closes; the text after it was not checked", opened)
    if in_comment:
        report.add("warning", "unclosed_comment", "HTML comment never closes; the text after it was not checked", opened)


def parse(text: str) -> Report:
    report = Report()
    sources_level = 0
    body: list[tuple[int, str, bool]] = []  # line number, text, inside the source list
    entries: list[tuple[int | None, int, list[str]]] = []
    open_entry: list[str] | None = None
    previous = ""
    for number, line in visible_lines(text, report):
        underline = UNDERLINE.match(line)
        if underline and sources_level and previous and open_entry is None:
            # Setext heading: the previous line is the title.
            level = 1 if underline[1] else 2
            sources_level = level if SOURCES_LABEL.match(previous) else 0
            previous = ""
            continue
        previous = line.strip()
        heading = SOURCES_HEADING.match(line)
        if heading or SOURCES_LABEL.match(line):
            sources_level = len(heading.group(1)) if heading else 6
            open_entry = None
            continue
        other = HEADING.match(line)
        if other:
            open_entry = None
            if sources_level and len(other.group(1)) <= sources_level:
                sources_level = 0
        entry = ENTRY.match(line) or (NUMBERED_ENTRY.match(line) if sources_level else None)
        if entry and (sources_level or DEFINITION.match(line)):
            open_entry = [entry.group(2)]
            entries.append((citation_number(entry.group(1)), number, open_entry))
            continue
        if not previous:
            open_entry = None
        elif open_entry is not None and (sources_level or line[0].isspace()):
            open_entry.append(previous)  # wrapped entry
        else:
            open_entry = None
        body.append((number, line, bool(sources_level)))
    for citation, number, pieces in entries:
        if citation is None:
            report.add("error", "invalid_source_number", "source number is too long", number)
        else:
            add_source(report, citation, " ".join(pieces), number)
    scan_body(report, body)
    check_consistency(report, has_text=bool(text.strip()))
    return report


def source_key(url: str) -> Paper | str:
    article = article_key(url)
    if article is not None:
        return article
    key = canonical_url(url)
    fragment = urllib.parse.urlsplit(url).fragment
    if fragment.startswith("page="):
        return f"{key}#{fragment}"
    return key


def scan_body(report: Report, body: list[tuple[int, str, bool]]) -> None:
    # Keep only a per-report cache. Repeated citations often target the same long URL.
    comparison_key = lru_cache(maxsize=256)(source_key)
    listed_keys = {comparison_key(url) for source in report.sources.values() for url in source.urls}
    unlisted: set[Paper | str] = set()
    total = 0

    def cite(cited: int, number: int, in_sources: bool) -> None:
        nonlocal total
        total += 1
        if in_sources:
            report.mentioned.setdefault(cited, number)
        else:
            report.cite(cited, number)

    for number, line, in_sources in body:
        if total > MAX_CITATIONS:
            report.add("error", "too_many_citations", f"stopped after {MAX_CITATIONS} citations", number)
            break
        scan = INLINE_CODE.sub(" ", line)
        for match in CLICKABLE.finditer(scan):
            cited = citation_number(match["number"])
            if cited is None:
                report.add("error", "invalid_marker", "citation number is too long", number)
                continue
            cite(cited, number, in_sources)
            inline_url = match["url"].removeprefix("<").removesuffix(">")
            if not parse_http_url(inline_url):
                report.add("error", "invalid_url", f"[{cited}] has an invalid inline URL", number)
                continue
            listed = report.sources.get(cited)
            if listed and listed.urls and not any(
                    compatible(comparison_key(inline_url), comparison_key(url)) for url in listed.urls):
                report.add("error", "link_mismatch",
                           f"[{cited}] destination differs from the URL on line {listed.line}", number)
        scan = CLICKABLE.sub(" ", scan)
        scan = SPLIT_RANGE.sub(
            lambda m: f"[{m[1]}-{m[2]}]" if int(m[1]) < int(m[2]) else m[0], scan)
        for match in MARKER.finditer(scan):
            citations = expand(match.group(1))
            if scan.startswith("(", match.end()):
                report.add("error", "invalid_url", "malformed inline destination", number)
            if not citations:
                report.add("error", "invalid_marker",
                           f"use numeric markers and ascending ranges of at most {MAX_RANGE} entries", number)
            for cited in citations:
                cite(cited, number, in_sources)
        scan = MARKER.sub(" ", scan)
        for match in TOOL_MARKER.finditer(scan):
            report.add("error", "unresolved_marker", "unresolved citation token from an assistant tool", number)
        for match in NAMED_FOOTNOTE.finditer(scan):
            report.add("warning", "named_footnote", "only numeric footnotes are checked", number)
        if in_sources:
            continue
        for match in URL.finditer(scan):
            url = clean_url(match[0])
            if not parse_http_url(url):
                continue
            key = comparison_key(url)
            if key not in listed_keys and key not in unlisted:
                unlisted.add(key)
                report.add("note", "unlisted_url", f"{url} is not in the source list", number)


def add_source(report: Report, number: int, rest: str, line: int) -> None:
    if number in report.sources:
        report.add("error", "duplicate_number", f"[{number}] is listed twice", line)
        return
    found = [url for url in (clean_url(raw) for raw in URL.findall(rest)) if url]
    urls = list(dict.fromkeys(url for url in found if parse_http_url(url)))
    if not found:
        report.add("error", "no_url", f"[{number}] has no http(s) URL", line)
    elif not all(map(parse_http_url, found)):
        report.add("error", "invalid_url", f"[{number}] has an invalid source URL", line)
    report.sources[number] = Source(number, urls, line, rest.strip())
    dates = DATE.findall(URL.sub(" ", rest))
    if not dates:
        report.add("warning", "no_date", f"[{number}] has no YYYY-MM-DD date", line)
    # One day of slack covers every time zone.
    latest = datetime.now(timezone.utc).date() + timedelta(days=1)
    for value in dates:
        try:
            if date.fromisoformat(value) > latest:
                report.add("warning", "future_date", f"[{number}] date {value} is in the future", line)
        except ValueError:
            report.add("error", "invalid_date", f"[{number}] invalid date {value}", line)


def check_consistency(report: Report, has_text: bool) -> None:
    if not has_text:
        report.add("error", "empty_report", "the report is empty")
        return
    if not report.cited and not report.sources and not any(i.level == "error" for i in report.issues):
        report.add("error", "no_citations", "the report contains no numbered citations")
    if report.cited and not report.sources:
        report.add("error", "no_sources", "markers found but no Sources section")
    for cited, line in sorted({**report.mentioned, **report.cited}.items()):
        if report.sources and cited not in report.sources:
            report.add("error", "missing_source", f"[{cited}] is cited but not listed", line)
    seen: dict[Paper | str, int] = {}
    for number, source in sorted(report.sources.items()):
        if number not in report.cited:
            report.add("warning", "uncited_source", f"[{number}] is listed but never cited", source.line)
        if not source.url:
            continue
        key = source_key(source.url)
        if isinstance(key, Paper):
            group = report.article_groups.setdefault(key.work, [])
            group.append(dict(number=number, url=source.url, revision=key.revision, page=key.page))
            if len(group) == 2:
                report.add("note", "related_article",
                           f"{key.work} appears more than once. Compare revisions and count one origin.",
                           source.line)
        if key in seen:
            reason = "repeat the same article locator" if isinstance(key, Paper) else "are the same page"
            report.add("error", "duplicate_source", f"[{number}] and [{seen[key]}] {reason}", source.line)
        else:
            seen[key] = number
