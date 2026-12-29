# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Offline comparison of supplied source text. Never fetch or follow its URLs."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from itertools import combinations
from pathlib import Path

from relation_support import assess, parse_fact
from citation_parse import INLINE_CODE, Report, citation_number, visible_lines

MAX_BYTES = 2_000_000
MAX_SOURCES = 40
MAX_QUOTES = 200
# Only a direct quotation immediately preceding a single numbered marker.
QUOTE = re.compile(r'“([^”\r\n]+)”[ \t]*\[([0-9]+)\]|"([^"\r\n]+)"[ \t]*\[([0-9]+)\]')
SPACE = re.compile(r"[ \t\r\n\u00a0]+")


def normalized(text: str) -> str:
    return SPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate snapshot field")
        obj[key] = value
    return obj


def load_sources(path: Path, report: Report) -> dict[int, str]:
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("snapshot file exceeds 2000000 bytes")
    rows = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_SOURCES:
        raise ValueError("expected 1 to 40 source snapshots")
    sources = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"number", "url", "text"}:
            raise ValueError(f"snapshot {index} needs number, url and text")
        number, url, body = row["number"], row["url"], row["text"]
        if type(number) is not int or number in sources or number not in report.sources:
            raise ValueError(f"unknown or repeated source in snapshot {index}")
        if url not in report.sources[number].urls:
            raise ValueError(f"snapshot URL differs from source [{number}]")
        if not isinstance(body, str) or not body.strip() or "\x00" in body or len(body) > 100_000:
            raise ValueError(f"expected 1 to 100000 nonblank text characters for [{number}]")
        body.encode("utf-8")  # Reject unpaired surrogates before computing hashes.
        sources[number] = body
    return sources


def shingles(body: str) -> set[tuple[str, ...]]:
    # Whole words preserve accents. Short or repetitive samples cannot support
    # a near-copy warning. The full text still participates in exact comparison.
    words = re.findall(r"\w+", body[:20_000].casefold())
    return set(zip(words, words[1:], words[2:], words[3:], words[4:]))


def check_snapshots(report: Report, text: str, path: Path, *, semantic: bool = False, reviewer=None) -> dict:
    sources = load_sources(path, report)
    bodies = {n: normalized(body) for n, body in sources.items()}
    features = {n: shingles(body) for n, body in bodies.items()}
    hashes = {n: hashlib.sha256(body.encode()).hexdigest() for n, body in sources.items()}
    pairs, quotes = [], []
    for a, b in combinations(sorted(sources), 2):
        same = bodies[a] == bodies[b]
        x, y = features[a], features[b]
        if not same and min(len(x), len(y)) < 20:
            continue
        score = 1.0 if same else 2 * len(x & y) / (len(x) + len(y))
        if score >= 0.8:
            kind = "same_text" if same else "similar_text"
            pairs.append(dict(numbers=[a, b], kind=kind, score=round(score, 4)))
            report.add("warning", kind, f"[{a}] and [{b}] may share an origin. Review before counting.")
    missing = sorted(report.cited.keys() - sources.keys())
    if missing:
        report.add("error", "missing_snapshot", f"{len(missing)} cited sources lack text, first [{missing[0]}]",
                   report.cited[missing[0]])
    cited_lines = {n: set(lines) for n, lines in report.cited_lines.items()}
    reviewed = {line for lines in cited_lines.values() for line in lines}
    checked = 0
    for line, visible in visible_lines(text, Report()):
        if line not in reviewed:
            continue
        # A code span must not turn into a quotation or join adjacent prose.
        visible = INLINE_CODE.sub("\x00", visible)
        for match in QUOTE.finditer(visible):
            quote, digits = match.groups()[:2] if match[1] else match.groups()[2:]
            number = citation_number(digits)
            if number not in sources or line not in cited_lines.get(number, ()):
                continue
            if len(quotes) >= MAX_QUOTES:
                raise ValueError("over 200 direct quotations")
            body = sources[number]
            start = body.find(quote)
            needle = normalized(quote)
            record = dict(number=number, line=line)
            if needle and start >= 0:
                record.update(status="exact", start=start, end=start + len(quote))
            elif needle and needle in bodies[number]:
                record.update(status="normalized")
            else:
                record.update(status="missing")
                report.add("error", "quote_mismatch", f"quotation absent from [{number}]", line)
            # Bind only the immediately preceding statement on the same visible line.
            # A later quote must not inherit a previous claim or its marker.
            statement = visible[:match.start()].strip().removesuffix(":").strip()
            if semantic or (len(statement) <= 1000 and parse_fact(statement)):
                if record["status"] == "exact":
                    review = assess(statement, quote, body, pending=bool(reviewer))
                elif record["status"] == "normalized":
                    review = assess(statement, needle, bodies[number])
                else:
                    review = {"verdict": "UNVERIFIED", "reason": "missing_quote"}
                if semantic and visible[match.end():].strip() not in ("", "."):
                    review = {"verdict": "UNVERIFIED", "reason": "unbound_text"}
                record["support"] = review
                if reviewer and record["status"] == "exact":
                    reviewer.apply(record, statement, quote, body)
                    if "agent_votes" in record and not reviewer.origin:
                        record["untrusted_replay"] = dict(proposal=record["support"],
                                                         votes=record.pop("agent_votes"))
                        record["support"] = record.pop("screening")
                    review = record["support"]
                checked += 1
                if review["verdict"] != "SUPPORTED":
                    report.add("error" if semantic else "warning", "claim_support",
                               f"[{number}] {review['verdict']} ({review['reason']})", line)
            quotes.append(record)
    if semantic:
        covered = {(q["number"], q["line"]) for q in quotes}
        uncovered = [(n, line) for n, lines in cited_lines.items() for line in sorted(lines)
                     if (n, line) not in covered]
        if uncovered or not checked:
            report.add("error", "semantic_coverage",
                       f"{len(uncovered)} citation/source lines without a checked quote. "
                       "Use one statement and one direct quote per line.", uncovered[0][1] if uncovered else 0)
    if not quotes:
        report.add("note", "no_direct_quotes", "No supported direct quotations checked.")
    return dict(snapshot_sha256=hashes, pairs=pairs, quotes=quotes, missing=missing)


def decide_snapshots(text, path, session, *, routine=(), budget=48):
    """Supervisor-only adapter. Return all citation errors alongside review results."""
    from citation_parse import parse

    def screen(reviewer):
        report = parse(text)
        result = check_snapshots(report, text, path, semantic=True, reviewer=reviewer)
        return report, result

    return session.run(screen, routine=routine, budget=budget)
