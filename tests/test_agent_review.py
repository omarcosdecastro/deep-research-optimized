# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/deep-research/scripts/check_citations.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.quote = "Ana leads the team."
        self.url = "https://example.org/teams"
        (self.root / "report").write_text(
            f'Ana is the team leader. “{self.quote}” [1]\n\n## Sources\n[1] {self.url} 2020-01-01\n',
            encoding="utf-8")
        self.source(self.quote)

    def source(self, body):
        (self.root / "snap").write_text(json.dumps([dict(number=1, url=self.url, text=body)]))

    def check(self, expected, *args):
        proc = subprocess.run([sys.executable, "-IB", SCRIPT, "report", "--semantic", "--strict",
                               "--snapshots", "snap", "--json", *args], cwd=self.root, capture_output=True)
        self.assertEqual(proc.returncode, expected, proc.stderr or proc.stdout)
        if expected != 2:
            return json.loads(proc.stdout)["snapshots"]["quotes"][0]

    def prepare(self):
        row = self.check(1, "--review-queue", "task")
        self.assertEqual(row["support"]["reason"], "outside_grammar")
        key = row["review_key"]
        self.assertIn(key, json.loads((self.root / "task").read_text())["items"])
        for name in ("a", "b"):
            (self.root / name).write_text(json.dumps({key: ["SUPPORTED", "Ana leads."]}))
        return key

    def test_replay(self):
        key = self.prepare()
        row = self.check(1, "--review-votes", "a", "b")
        self.assertEqual(row["support"]["verdict"], "UNVERIFIED")
        self.assertEqual(row["untrusted_replay"]["proposal"]["reason"], "agent_consensus")
        (self.root / "b").write_text(json.dumps({key: ["CONTRADICTED", "Disputed."]}))
        self.assertEqual(self.check(1, "--review-votes", "a", "b")["support"]["verdict"], "UNVERIFIED")
        self.source(self.quote + " However, that statement is false.")
        self.check(2, "--review-votes", "a", "b")

    def test_invalid(self):
        key = self.prepare()
        self.check(2, "--review-queue", "task")
        self.check(2, "--review-votes", "a", "a")
        for value in ("", "{", "{}", "x"*2000001, '{"x":[],"x":[]}', json.dumps({key:["SUPPORTED"," "]})):
            (self.root / "b").write_text(value)
            self.check(2, "--review-votes", "a", "b")

    def test_exclusions(self):
        for i, text in enumerate([self.quote + " However, this is false.", "No statement.", self.quote*2, "False that " + self.quote]):
            self.source(text)
            self.check(1, "--review-queue", str(i))
            self.assertEqual(json.loads((self.root / str(i)).read_text())["items"], {})

    def test_direct_supervisor_preserves_report_errors(self):
        from unittest.mock import patch
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import _independent_review as direct
            import citation_snapshots as snapshots
        finally:
            sys.path.pop(0)
        text = (self.root / "report").read_text(encoding="utf-8")
        peers = [direct.Peer(n, n[0]*64, n, i, "/"+n, n)
                 for i, n in enumerate(("alpha", "beta"), 1)]
        batch = direct.Session(peers)
        def run(budget):
            return snapshots.decide_snapshots(text, self.root / "snap", batch, budget=budget)
        with patch.object(direct, "request", return_value=(["SUPPORTED", "Ana leads."], "x", 21)) as ask:
            report, result = run(1)
            self.assertIn("claim_support", [i.code for i in report.issues])
            self.assertEqual(result["quotes"][0]["review_status"], "budget_deferred")
            report, result = run(1)
            self.assertNotIn("claim_support", [i.code for i in report.issues])
            self.assertEqual(result["quotes"][0]["support"]["verdict"], "SUPPORTED")
            text = "Missing [2].\n" + text
            report, result = run(0)
            self.assertTrue(any(i.level == "error" for i in report.issues))
            self.assertEqual(ask.call_count, 2)
