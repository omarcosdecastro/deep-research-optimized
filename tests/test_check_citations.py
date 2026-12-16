# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Tests for skills/deep-research/scripts/check_citations.py (stdlib only)."""
from __future__ import annotations

import http.server
import importlib.util
import io
import json
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "deep-research" / "scripts" / "check_citations.py"
spec = importlib.util.spec_from_file_location("check_citations", SCRIPT)
cc = importlib.util.module_from_spec(spec)
assert spec.loader is not None
# dataclasses resolve string annotations through sys.modules (Python 3.11-3.13).
sys.modules[spec.name] = cc
spec.loader.exec_module(cc)
cp = sys.modules["citation_parse"]
ch = sys.modules["citation_http"]

GOOD = """# Report

**Summary.** Answer [1]. Caveat [2, 3].

- Clickable [[1]](https://arxiv.org/abs/2604.03173v1) and range [1-3].
- Code is ignored: `items[9]`

```python
x = values[7]
```

## Sources

[1] Rao et al. — Reference hallucinations — https://arxiv.org/pdf/2604.03173 — Published 2026-04-03 — Tier 2
[2] Org — Doc — https://example.org/doc — Accessed 2026-11-29 — Tier 1
[3] Org — Other — https://example.org/other?utm_source=x — Accessed 2026-11-29 — Tier 1
"""


def codes(report) -> set[str]:
    return {issue.code for issue in report.issues}


class ParseTests(unittest.TestCase):
    def test_clean_report_has_no_issues(self) -> None:
        report = cc.parse(GOOD)
        self.assertEqual(sorted(report.sources), [1, 2, 3])
        self.assertEqual(sorted(report.cited), [1, 2, 3])
        self.assertEqual(report.issues, [])

    def test_missing_and_uncited_sources(self) -> None:
        text = "Claim [4].\n\n## References\n\n[1] A — https://a.example/x — 2026-01-01\n"
        report = cc.parse(text)
        self.assertIn("missing_source", codes(report))
        self.assertIn("uncited_source", codes(report))

    def test_markers_without_sources_section(self) -> None:
        self.assertIn("no_sources", codes(cc.parse("Claim [1].\n")))

    def test_empty_report(self) -> None:
        self.assertIn("empty_report", codes(cc.parse("   \n")))

    def test_duplicate_canonical_url(self) -> None:
        text = ("A [1] B [2]\n\n## Sources\n"
                "[1] X — https://www.Example.org/page/ — 2026-01-01\n"
                "[2] Y — http://example.org/page?utm_medium=z#top — 2026-01-01\n")
        self.assertIn("duplicate_source", codes(cc.parse(text)))

    def test_arxiv_versions_are_one_page(self) -> None:
        self.assertEqual(cp.canonical_url("https://arxiv.org/pdf/2604.03173v2.pdf"),
                         cp.canonical_url("https://arxiv.org/abs/2604.03173"))

    def test_link_mismatch(self) -> None:
        text = "A [[1]](https://other.example/x)\n\n## Sources\n[1] X — https://a.example/x — 2026-01-01\n"
        self.assertIn("link_mismatch", codes(cc.parse(text)))

    def test_no_url_and_no_date(self) -> None:
        text = "A [1]\n\n## Sources\n[1] Only a title\n"
        found = codes(cc.parse(text))
        self.assertIn("no_url", found)
        self.assertIn("no_date", found)

    def test_numbered_list_and_bold_label(self) -> None:
        text = "A [1] B [2]\n\n**Sources:**\n1. X — https://a.example/1 — 2026-01-01\n2. Y — https://a.example/2 — 2026-01-02\n"
        report = cc.parse(text)
        self.assertEqual(sorted(report.sources), [1, 2])
        self.assertEqual(report.issues, [])

    def test_reference_definitions_and_adjacent_markers(self) -> None:
        text = "A [1][2].\n\n[1]: https://a.example/1 2026-01-01\n[2]: https://a.example/2 2026-01-01\n"
        report = cc.parse(text)
        self.assertEqual(sorted(report.cited), [1, 2])
        self.assertEqual(report.issues, [])

    def test_sources_section_ends_at_next_heading(self) -> None:
        text = ("A [1]\n\n## Sources\n[1] X — https://a.example/1 — 2026-01-01\n\n"
                "## Appendix\nLater claim [2].\n")
        self.assertIn("missing_source", codes(cc.parse(text)))

    def test_wikipedia_parentheses_url(self) -> None:
        text = "A [1]\n\n## Sources\n[1] W — https://en.wikipedia.org/wiki/Foo_(bar) — 2026-01-01\n"
        report = cc.parse(text)
        self.assertEqual(report.sources[1].url, "https://en.wikipedia.org/wiki/Foo_(bar)")

    def test_huge_range_is_not_expanded(self) -> None:
        self.assertEqual(cp.expand("1-100000"), [])
        self.assertEqual(cp.expand("2, 4-6"), [2, 4, 5, 6])

    def test_invalid_groups_and_long_identifiers_report_errors(self) -> None:
        very_long = "9" * 4_301
        report = cc.parse(f"A [1, 2–99]. B [3–1]. C [{very_long}].\n\n## Sources\n[{very_long}] Example https://example.org 2026-01-01\n")
        self.assertEqual([issue.code for issue in report.issues].count("invalid_marker"), 3)
        self.assertIn("invalid_source_number", codes(report))
        self.assertEqual(report.cited, {})

    def test_parenthesized_clickable_url_matches_source(self) -> None:
        url = "https://en.wikipedia.org/wiki/Foo_(bar)"
        text = f"A [[1]]({url})\n\n## Sources\n[1] Example {url} 2026-01-01\n"
        self.assertEqual(cc.parse(text).issues, [])

    def test_malformed_urls_rejected_before_network_access(self) -> None:
        honest_url = "https://example.org/paper"
        malformed = ("https://example.org:wrong/paper", "https://:443/path", "https://user@example.org/paper")
        for url in malformed:
            with self.subTest(url=url):
                report = cc.parse(f"A [[1]]({url}) B [2].\n\n## Sources\n[1] {honest_url} 2026-01-01\n[2] {url} 2026-01-01\n")
                self.assertEqual([issue.code for issue in report.issues], ["invalid_url", "invalid_url"])
                self.assertFalse(report.sources[2].url)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:  # silence test output
        pass

    def _reply(self) -> None:
        codes_by_path = {"/ok": 200, "/missing": 404, "/gone": 410, "/blocked": 403, "/broken": 500}
        if self.path == "/head-not-allowed":
            code = 405 if self.command == "HEAD" else 200
        elif self.path == "/head-not-found":
            code = 404 if self.command == "HEAD" else 200
        elif self.path == "/redirect-ok":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        else:
            code = codes_by_path.get(self.path, 404)
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_HEAD = _reply
    do_GET = _reply


class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def status(self, path: str) -> str:
        return cc.fetch_status(self.base + path, timeout=5, allow_private=True)[0]

    def test_status_classes(self) -> None:
        self.assertEqual(self.status("/ok"), "LIVE")
        self.assertEqual(self.status("/missing"), "DEAD")
        self.assertEqual(self.status("/gone"), "DEAD")
        self.assertEqual(self.status("/blocked"), "BLOCKED")
        self.assertEqual(self.status("/broken"), "UNKNOWN")
        self.assertEqual(self.status("/head-not-allowed"), "LIVE")
        self.assertEqual(self.status("/head-not-found"), "LIVE")
        self.assertEqual(self.status("/redirect-ok"), "LIVE")

    def test_private_hosts_are_skipped_by_default(self) -> None:
        status, detail = cc.fetch_status(self.base + "/ok", timeout=5, allow_private=False)
        self.assertEqual(status, "UNKNOWN")
        self.assertIn("non-public", detail)

    def test_non_http_scheme_is_dead(self) -> None:
        self.assertEqual(cc.fetch_status("ftp://example.org/x", 5, False)[0], "DEAD")

    def test_wayback_does_not_send_private_urls(self) -> None:
        with mock.patch.object(ch.urllib.request, "urlopen") as open_url:
            self.assertIsNone(cc.wayback_has_snapshot(self.base + "/missing", 5))
        open_url.assert_not_called()

    def test_wayback_classification(self) -> None:
        text = f"A [1] B [2]\n\n## Sources\n[1] X — {self.base}/missing — 2026-01-01\n[2] Y — {self.base}/gone — 2026-01-01\n"
        report = cc.parse(text)
        answers = {f"{self.base}/missing": True, f"{self.base}/gone": False}
        with mock.patch.object(cc, "wayback_has_snapshot", side_effect=lambda url, timeout: answers[url]):
            cc.check_urls(report, timeout=5, workers=2, max_urls=10, wayback=True, allow_private=True)
        self.assertEqual(report.url_status[f"{self.base}/missing"]["status"], "STALE")
        self.assertEqual(report.url_status[f"{self.base}/gone"]["status"], "LIKELY_HALLUCINATED")
        self.assertIn("likely_hallucinated", codes(report))


class CliTests(unittest.TestCase):
    def run_cli(self, text: str, *args: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.md"
            path.write_text(text, encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = cc.main([str(path), *args])
        return code, buffer.getvalue()

    def test_clean_report_exits_zero(self) -> None:
        code, output = self.run_cli(GOOD)
        self.assertEqual(code, 0)
        self.assertIn("3 sources", output)

    def test_strict_turns_warnings_into_errors(self) -> None:
        text = "A [1]\n\n## Sources\n[1] X — https://a.example/1\n"
        self.assertEqual(self.run_cli(text)[0], 0)
        self.assertEqual(self.run_cli(text, "--strict")[0], 1)

    def test_blank_and_uncited_reports_fail(self) -> None:
        cases = {" \n\t": "empty_report", "A finding without any evidence.": "no_citations"}
        for content, issue in cases.items():
            with self.subTest(issue=issue):
                code, output = self.run_cli(content, "--strict")
                self.assertEqual(code, 1)
                self.assertIn(issue, output)

    def test_invalid_utf8_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.md"
            path.write_bytes(b"\xff")
            self.assertEqual(cc.main([str(path)]), 2)

    def test_json_output(self) -> None:
        code, output = self.run_cli("Claim [2].\n\n## Sources\n[1] X — https://a.example/1 — 2026-01-01\n", "--json")
        self.assertEqual(code, 1)
        self.assertGreaterEqual(json.loads(output)["summary"]["errors"], 1)

    def test_missing_file_exits_two(self) -> None:
        self.assertEqual(cc.main(["/nonexistent/report.md"]), 2)

    def test_oversized_file_exits_two(self) -> None:
        with mock.patch.object(cc, "MAX_REPORT_BYTES", 10):
            self.assertEqual(self.run_cli("x" * 100)[0], 2)


if __name__ == "__main__":
    unittest.main()
