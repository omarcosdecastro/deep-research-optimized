# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Reports and servers that try to slip past the checker, stall it or misuse it."""
from __future__ import annotations

import http.server
import os
import random
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

if __package__:
    from .test_check_citations import SCRIPT, cc, ch, codes, cp
else:
    from test_check_citations import SCRIPT, cc, ch, codes, cp

SOURCES = "\n\n## Sources\n[1] A — https://a.example/x — 2026-01-01\n"


def check(body: str, sources: str = SOURCES):
    return cc.parse(body + sources)


class HiddenCitationTests(unittest.TestCase):
    """Each report cites [99], which has no source. None may pass."""

    def test_missing_source_is_found_in_every_format(self):
        cases = {
            "semicolon": "[1; 99]", "page": "[99, p. 5]", "section": "[99, §2]", "table": "[99, Table 3]",
            "escaped link": r"[\[99\]](https://b.example/)", "em dash range": "[98—99]",
        }
        for name, marker in cases.items():
            with self.subTest(name):
                self.assertIn("missing_source", codes(check(f"Claim [1] {marker}")))

    def test_claims_after_the_source_list_are_checked(self):
        for name, tail in {
            "paragraph": "\nBut a late claim [99].", "setext heading": "\nNotes\n-----\nClaim [99]",
            "one-line fence": "\n## More\n```x``` text\nClaim [99]",
        }.items():
            with self.subTest(name):
                self.assertIn("missing_source", codes(check("Claim [1]", SOURCES + tail)))

    def test_invisible_source_list_does_not_count(self):
        text = "Claim [1]\n<!--\n## Sources\n[1] A https://a.example/x 2026-01-01\n-->\n"
        self.assertIn("no_sources", codes(cc.parse(text)))

    def test_comments_are_skipped_and_code_spans_are_not_comments(self):
        self.assertEqual(check("Claim [1] <!-- [99] --> end\n<!-- a\n[98]\n-->").issues, [])
        self.assertIn("missing_source", codes(check("Claim [1] `<!--` [99]")))

    def test_text_hidden_by_an_open_block_is_reported(self):
        self.assertIn("unclosed_fence", codes(check("Claim [1]", SOURCES + "\n```\n[99]")))
        self.assertIn("unclosed_comment", codes(check("Claim [1]", SOURCES + "\n<!--\n[99]")))

    def test_unsupported_markers_are_reported(self):
        for marker in ("【99†source】", "citeturn0search1", "[cite: 99]", ":contentReference[oaicite:0]{index=0}"):
            with self.subTest(marker):
                self.assertIn("unresolved_marker", codes(check(f"Claim [1] {marker}")))
        self.assertIn("named_footnote", codes(check("Claim [1] [^smith]")))

    def test_split_range_cites_the_middle(self):
        self.assertEqual(sorted(check("Claim [1]–[3]").cited), [1, 2, 3])


class SourceListTests(unittest.TestCase):
    def test_heading_styles_and_languages(self):
        for heading in ("## 5. Sources", "## **Sources**", "## Sources and references", "## Fuentes", "## Quellen",
                        "## Références", "## Referências", "## 参考文献", "Sources\n-------", "References\n=========="):
            with self.subTest(heading):
                self.assertEqual(cc.parse(f"C [1]\n\n{heading}\n[1] A https://a.example/x 2026-01-01").issues, [])

    def test_entry_styles(self):
        for entry in ("1) A https://a.example/x 2026-01-01", "**[1]** A https://a.example/x 2026-01-01",
                      "[1] A long title\n    https://a.example/x\n    2026-01-01",
                      r"\[1\] A https://a.example/x 2026-01-01"):
            with self.subTest(entry):
                report = cc.parse(f"C [1]\n\n## Sources\n{entry}\n")
                self.assertEqual(report.issues, [])
                self.assertEqual(report.sources[1].url, "https://a.example/x")

    def test_punctuation_around_urls(self):
        for raw in ("**https://a.example/x**", "https://a.example/x。", "(https://a.example/x.).",
                    "[T](https://a.example/x)*", "“https://a.example/x”", "`https://a.example/x`"):
            with self.subTest(raw):
                report = cc.parse(f"C [1]\n\n## Sources\n[1] A {raw} 2026-01-01")
                self.assertEqual(report.sources[1].urls, ["https://a.example/x"])

    def test_second_url_is_matched_and_requested(self):
        text = ("C [[1]](https://b.example/y)\n\n## Sources\n"
                "[1] A https://a.example/x https://b.example/y 2026-01-01")
        report = cc.parse(text)
        self.assertEqual(report.issues, [])
        with mock.patch.object(cc, "fetch_status", return_value=("LIVE", "HTTP 200")):
            cc.check_urls(report, 1, 1, 10, False, False)
        self.assertEqual(set(report.url_status), {"https://a.example/x", "https://b.example/y"})

    def test_future_date(self):
        self.assertIn("future_date", codes(cc.parse("C [1]\n\n## Sources\n[1] A https://a.example/x 2999-01-01")))

    def test_unlisted_url_is_a_note_that_strict_mode_accepts(self):
        report = check("Claim [1] per [Study](https://fake.example/z) and https://fake.example/z.")
        self.assertEqual([(i.level, i.code) for i in report.issues], [("note", "unlisted_url")])
        result = subprocess.run([sys.executable, "-I", str(SCRIPT), "-", "--strict"], capture_output=True,
                                input=("Claim [1] https://fake.example/z" + SOURCES).encode(), timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(b"1 notes", result.stdout)

    def test_canonical_url(self):
        same = [("https://a.example/%c3%a9", "https://a.example/é"), ("https://a.example/%7Eu", "https://a.example/~u"),
                ("https://münchen.example/", "https://xn--mnchen-3ya.example"),
                ("https://dx.doi.org/10.1/AB", "https://doi.org/10.1/ab"),
                ("https://arxiv.org/abs/hep-th/9901001v2", "https://arxiv.org/pdf/hep-th/9901001")]
        different = [("https://g.example/a?ref=v1", "https://g.example/a?ref=v2"),
                     ("https://s.example/#/a", "https://s.example/#/b"),
                     ("https://a.example/a%2Fb", "https://a.example/a/b")]
        for left, right in same:
            self.assertEqual(cp.canonical_url(left), cp.canonical_url(right))
        for left, right in different:
            self.assertNotEqual(cp.canonical_url(left), cp.canonical_url(right))


class ResourceTests(unittest.TestCase):
    def test_line_numbers_match_an_editor(self):
        self.assertEqual(check("a\u2028b\x0cc\r\nClaim [1]").cited, {1: 2})

    def test_quadratic_patterns_stay_bounded(self):
        width = cp.MAX_LINE_CHARS
        lines = ["[1](a" * (width // 5), "[1](((a)" * (width // 8), "[1 " * (width // 3), "<!---->" * (width // 7),
                 "https://" + "é" * (width - 8), " ".join("`" * (i % 150 + 1) for i in range(250))]
        started = time.monotonic()
        for line in lines:
            cc.parse("\n".join([line] * 5) + SOURCES)
        self.assertLess(time.monotonic() - started, 10)

    def test_limits_are_reported(self):
        self.assertIn("long_line", codes(check("Claim [1]\n" + "x" * (cp.MAX_LINE_CHARS + 1))))
        with mock.patch.object(cp, "MAX_CITATIONS", 10):
            self.assertIn("too_many_citations", codes(check("[1]\n" * 20)))
        self.assertIsNone(ch.parse_http_url("https://a.example/" + "x" * ch.MAX_URL_CHARS))

    def test_random_markdown_never_crashes(self):
        rng = random.Random(3)
        tokens = ["[", "]", "(", ")", "^", "1", "99", "-", "–", ",", ";", "`", "```", "~~~", "<!--", "-->", "\n", "\n\n",
                  " ", "## Sources", "Sources", "---", "https://a.example/x", "https://[::1", "https://a..b/", "\\", "!",
                  "2026-01-01", "2026-99-99", "é", "\u202e", "\x00", "١", "【1†a】", "|", "*", "\"", ":", "%zz", "#/"]
        for _ in range(3000):
            text = "".join(rng.choices(tokens, k=rng.randint(1, 40)))
            with self.subTest(text=text):
                cc.parse(text)

    def test_closed_pipe_and_narrow_terminal_do_not_trace(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "r.md"
            path.write_text("C [5] https://a.example/é\n" * 50_000, encoding="utf-8")
            process = subprocess.Popen([sys.executable, str(SCRIPT), str(path)], stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, env={**os.environ, "PYTHONIOENCODING": "ascii"})
            self.assertIn(b"\\xe9", process.stdout.readline())
            process.stdout.close()
            errors = process.stderr.read()
            process.stderr.close()
            process.wait(timeout=20)
        self.assertEqual(errors, b"")

    def test_invisible_characters_in_urls_are_rejected(self):
        for character in "\u202e\u200b\x9b\x1b":
            self.assertIsNone(ch.parse_http_url(f"https://a.example/{character}x"))


class HostileServer(http.server.BaseHTTPRequestHandler):
    hits: list[str] = []

    def log_message(self, *args) -> None:
        pass

    def do_GET(self) -> None:
        self.hits.append(self.path)
        try:
            if self.path == "/drip":
                self.wfile.write(b"HTTP/1.1 200 OK\r\nX: ")
                for _ in range(40):
                    self.wfile.write(b"a")
                    time.sleep(0.1)
                return
            if self.path == "/endless" and self.command == "HEAD":
                self.send_response(405)
            elif self.path in ("/endless", "/soft"):
                self.send_response(302)
                self.send_header("Location", "/ok" if self.path == "/endless" else "/")
            else:
                self.send_response({"/range": 416, "/pay": 402}.get(self.path, 200))
            self.end_headers()
            if self.path == "/endless" and self.command == "GET":
                while True:
                    self.wfile.write(b"x" * 65536)
        except OSError:
            pass

    do_HEAD = do_GET


class HostileNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), HostileServer)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        HostileServer.hits.clear()
        direct = mock.patch.object(ch.urllib.request, "getproxies", return_value={})
        direct.start()
        self.addCleanup(direct.stop)

    def fetch(self, path: str, timeout: float = 5) -> tuple[str, str]:
        return cc.fetch_status(f"http://127.0.0.1:{self.port}{path}", timeout, True)

    def test_dns_rebinding_cannot_reach_a_private_address(self):
        real, calls = socket.getaddrinfo, []

        def rebind(host, *args, **kwargs):
            if host == "rebind.test":
                calls.append(host)
                host = "1.1.1.1" if len(calls) == 1 else "127.0.0.1"
            return real(host, *args, **kwargs)

        with mock.patch.object(socket, "getaddrinfo", rebind):
            status, _ = cc.fetch_status(f"http://rebind.test:{self.port}/secret", 2, False)
        self.assertEqual(status, "UNKNOWN")
        self.assertGreater(len(calls), 1)
        self.assertEqual(HostileServer.hits, [])

    def test_slow_headers_hit_the_deadline(self):
        started = time.monotonic()
        self.assertEqual(self.fetch("/drip", 0.3), ("UNKNOWN", "time limit reached"))
        self.assertLess(time.monotonic() - started, 3)

    def test_endless_redirect_body_is_not_read(self):
        self.assertEqual(self.fetch("/endless", 2)[0], "LIVE")

    def test_status_details(self):
        self.assertEqual(self.fetch("/soft")[0], "UNKNOWN")
        self.assertEqual(self.fetch("/range")[0], "LIVE")
        self.assertEqual(self.fetch("/pay")[0], "BLOCKED")

    def test_configured_proxy_still_works(self):
        proxies = {"http": f"http://127.0.0.1:{self.port}"}
        with mock.patch.object(ch.urllib.request, "getproxies", return_value=proxies), \
                mock.patch.object(ch.urllib.request, "proxy_bypass", return_value=False):
            status, _ = cc.fetch_status("http://1.1.1.1/page", 5, False)
        self.assertEqual(status, "LIVE")
        self.assertEqual(HostileServer.hits, ["http://1.1.1.1/page"])

    def test_offline_machine_does_not_condemn_sources(self):
        missing = socket.gaierror(socket.EAI_NONAME, "unknown")
        with mock.patch.object(socket, "getaddrinfo", side_effect=missing):
            self.assertEqual(cc.fetch_status("https://a.example/x", 1, False)[0], "UNKNOWN")
        with mock.patch.object(socket, "getaddrinfo", side_effect=missing), \
                mock.patch.object(ch, "dns_works", return_value=True):
            self.assertEqual(cc.fetch_status("https://a.example/x", 1, False)[0], "DEAD")

    def test_addresses_that_wrap_private_ipv4(self):
        for address in ("127.0.0.1", "::1", "::ffff:10.0.0.1", "::7f00:1", "64:ff9b::7f00:1", "64:ff9b:1::1",
                        "2002:7f00:1::", "fec0::1", "fe80::1%en0", "169.254.169.254", "100.64.0.1", "224.0.0.1"):
            self.assertFalse(ch.is_public_address(address), address)
        for address in ("1.1.1.1", "2606:4700:4700::1111", "64:ff9b::101:101"):
            self.assertTrue(ch.is_public_address(address), address)


if __name__ == "__main__":
    unittest.main()
