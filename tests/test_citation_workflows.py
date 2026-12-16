# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for report review, pipelines and partial network failures."""
from __future__ import annotations

import http.client
import json
import socket
import subprocess
import sys
import unittest
from unittest import mock

if __package__:
    from .test_check_citations import SCRIPT, cc, codes, cp
else:
    from test_check_citations import SCRIPT, cc, codes, cp


def report(body: str, url: str = "https://example.org/a", date: str = "2024-02-29") -> str:
    return f"{body}\n\n## Sources\n[1] Document — {url} — {date}\n"


def run_cli(data: bytes, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "-", *args],
                          input=data, capture_output=True, timeout=10)


class MarkdownTests(unittest.TestCase):
    def test_plain_and_clickable_adjacent_markers(self):
        for body in ("Claim [1]: qualified", "Claim [1][2](https://example.org/b)",
                     "Claim [1][[2]](https://example.org/b)"):
            with self.subTest(body=body):
                text = report(body)
                if "2" in body:
                    text += "[2] Document B https://example.org/b 2024-03-01\n"
                self.assertEqual(cc.parse(text).issues, [])

    def test_malformed_clickable_marker_cannot_disappear(self):
        for target in ("", "broken", "bad link", "ftp://example.org", "https://example.org:bad/a"):
            with self.subTest(target=target):
                found = codes(cc.parse(report(f"Claim [1] and [2]({target}).")))
                self.assertIn("invalid_url", found)
                self.assertIn("missing_source", found)

    def test_nested_and_ipv6_destinations(self):
        for url in ("https://example.org/a_(b_(c))", "https://[2001:db8::1]:8080/file"):
            with self.subTest(url=url):
                parsed = cc.parse(report(f"[[1]]({url})", f"[Page]({url})"))
                self.assertEqual(parsed.issues, [])
                self.assertEqual(parsed.sources[1].url, url)

    def test_ports_and_versions(self):
        first = "https://example.org:8443/a"
        second = "https://example.org:9443/a"
        self.assertIn("link_mismatch", codes(cc.parse(report(f"Claim [[1]]({first}).", second))))
        self.assertEqual(cp.canonical_url("https://example.org:443/a"), cp.canonical_url("https://example.org/a"))
        self.assertEqual(cc.parse(report("[1]", "HTTPS://EXAMPLE.ORG/a")).issues, [])

    def test_date_must_be_real_and_outside_the_url(self):
        for invalid in ("2023-02-29", "2024-13-01", "2025-09-31"):
            self.assertIn("invalid_date", codes(cc.parse(report("[1]", date=invalid))))
        self.assertIn("no_date", codes(cc.parse(report("[1]", "https://example.org/2024-01-01", ""))))
        self.assertEqual(cc.parse(report("[1]")).issues, [])

    def test_markdown_delimiters_and_fences(self):
        body = "A [1]\n~~~~text\n```\n[88]\n~~~\n[77]\n~~~~\n``code `[99]``"
        self.assertEqual(cc.parse(report(body)).issues, [])
        self.assertEqual(cc.parse(report(r"Claim [1]. \[9] ![8](figure.png)")).issues, [])

    def test_heading_prefix_does_not_hide_findings(self):
        self.assertIn("missing_source", codes(cc.parse(report("## Sources of error\nClaim [1] and [3]"))))

    def test_real_footnotes(self):
        text = "Answer [^1]. Caveat [^2].\n\n[^1]: A https://example.org/a 2025-01-01\n[^2]: B https://example.org/b 2025-01-01"
        parsed = cc.parse(text)
        self.assertEqual(parsed.issues, [])
        self.assertEqual(sorted(parsed.cited), [1, 2])


class PipelineTests(unittest.TestCase):
    def test_report_skeleton_and_examples_are_checkable(self):
        root = SCRIPT.parents[3]
        template = (SCRIPT.parents[1] / "references/report-template.md").read_text(encoding="utf-8")
        skeleton = template.split("```markdown\n", 1)[1].split("```", 1)[0]
        for data in (skeleton.encode(), (root / "docs/focused-investigation.md").read_bytes(),
                     (root / "docs/example-report.md").read_bytes()):
            result = run_cli(data, "--strict")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_json_cross_references(self):
        result = run_cli(report("First [1] [1].\nThen [1, 2].").encode(), "--json")
        self.assertEqual(result.returncode, 1)
        output = json.loads(result.stdout)
        self.assertEqual(output["citations"], [
            {"number": 1, "source_line": 5, "cited_lines": [1, 2]},
            {"number": 2, "source_line": None, "cited_lines": [2]},
        ])
        self.assertEqual(output["urls"], {})

    def test_pipe_handles_bom_bad_encoding_and_limit(self):
        for raw, expected in [(report("Claim [1]").encode("utf-8-sig"), 0),
                              (b"  ", 1), (b"\xff", 2), (b"x" * (cc.MAX_REPORT_BYTES + 1), 2)]:
            with self.subTest(size=len(raw)):
                result = run_cli(raw, "--strict")
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)

    def test_bad_options_are_usage_errors(self):
        for flag in ("--workers=0", "--workers=999999", "--timeout=nan", "--timeout=inf",
                     "--timeout=-1", "--max-urls=-2", "--wayback"):
            with self.subTest(flag=flag):
                result = run_cli(b"any", flag)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"usage:", result.stderr)


class OnlineResilienceTests(unittest.TestCase):
    def test_temporary_dns_error_is_inconclusive(self):
        with mock.patch.object(socket, "getaddrinfo", side_effect=socket.gaierror(socket.EAI_AGAIN, "retry")):
            self.assertEqual(cc.fetch_status("https://example.org", 1, False)[0], "UNKNOWN")

    def test_protocol_error_is_local_to_one_url(self):
        with mock.patch("urllib.request.build_opener") as opener:
            opener.return_value.open.side_effect = http.client.BadStatusLine("bad response")
            self.assertEqual(cc.fetch_status("https://example.org", 1, True)[0], "UNKNOWN")

    def test_archive_rejects_wrong_json_shapes(self):
        samples = [
            ([], None), ({}, None), ({"archived_snapshots": []}, None),
            ({"archived_snapshots": {"closest": {"available": "false"}}}, None),
            ({"archived_snapshots": {}}, False),
            ({"archived_snapshots": {"closest": {"available": True}}}, True),
        ]
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 0))]
        with mock.patch.object(socket, "getaddrinfo", return_value=public), mock.patch("urllib.request.urlopen") as request:
            for payload, expected in samples:
                with self.subTest(payload=payload):
                    request.return_value.__enter__.return_value.read.return_value = json.dumps(payload).encode()
                    self.assertIs(cc.wayback_has_snapshot("https://example.org", 1), expected)

    def test_url_budget_is_visible_in_json(self):
        parsed = cc.parse(report("Citation [1,2]") + "[2] https://example.org/z 2024-03-01\n")
        with mock.patch.object(cc, "fetch_status", return_value=("LIVE", "HTTP 200")) as fetch:
            cc.check_urls(parsed, 1, 1, 1, False, False)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(cc.summary(parsed)["url_status"], {"LIVE": 1, "SKIPPED": 1})
        self.assertIn("url_limit", codes(parsed))
