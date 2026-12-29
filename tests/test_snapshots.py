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
URL = "https://exemplo.org.br/boletim"
QUOTE = "A inflação caiu 0,5% em São Luís."
BODY = f"📊 Boletim\n{QUOTE}"
REPORT = f"Segundo a pesquisa, “{QUOTE}” [1].\n\n## Fontes\n[1] {URL} 2026-01-01\n"
SECOND = "[2] https://outra.org.br/noticia 2026-01-02\n"


class SnapshotTests(unittest.TestCase):
    def check(self, data, expected=0, text=REPORT, strict=True):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fontes.json"
            path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
            args = [sys.executable, "-IB", str(SCRIPT), "-", "--json", "--snapshots", str(path)]
            p = subprocess.run(args + (["--strict"] if strict else []), input=text.encode(),
                               capture_output=True, timeout=10)
            self.assertEqual(p.returncode, expected, p.stderr[:300] or p.stdout[:300])
            self.assertNotIn(b"Traceback", p.stderr)
            if expected != 2:
                return json.loads(p.stdout)

    def rows(self, *texts):
        return [dict(number=i, url=url, text=body) for i, (url, body) in
                enumerate(zip([URL, "https://outra.org.br/noticia"], texts), 1)]

    def test_span_after_emoji(self):
        result = self.check(self.rows(BODY))
        quote = result["snapshots"]["quotes"][0]
        self.assertEqual(quote["status"], "exact")
        self.assertEqual(BODY[quote["start"]:quote["end"]], QUOTE)

    def test_unicode_whitespace(self):
        report = REPORT.replace("“", '"').replace("”", '"')
        result = self.check(self.rows(BODY.replace("São Luís", "Sa\u0303o\u00a0Luís")), text=report)
        self.assertEqual(result["snapshots"]["quotes"], [dict(number=1, line=1, status="normalized")])

    def test_wrong_number_negation_and_accents(self):
        for body in (BODY.replace("0,5", "5"), BODY.replace("caiu", "não caiu"), BODY.replace("São", "Sao")):
            result = self.check(self.rows(body), 1)
            self.assertIn("quote_mismatch", {i["code"] for i in result["issues"]})

    def test_hidden_quotes_and_no_coverage(self):
        result = self.check(self.rows(BODY), text="<!-- “falso” [1] -->\n`“x” [1]` Estudo [1].\n" + REPORT.partition("\n")[2])
        self.assertEqual(result["snapshots"]["quotes"], [])
        self.assertIn("no_direct_quotes", {i["code"] for i in result["issues"]})

    def test_republication_and_coverage(self):
        report = "Outra fonte [2].\n" + REPORT + SECOND
        doc = BODY + " " + " ".join(f"indicador{i}" for i in range(45))
        for other, kind in [(doc, "same_text"), (doc+" Atualização de ontem", "similar_text")]:
            result = self.check(self.rows(doc, other), 1, report)
            self.assertEqual(result["snapshots"]["pairs"][0]["kind"], kind)
            self.assertEqual(self.check(self.rows(doc, other), 0, report, False)["summary"]["warnings"], 1)
        self.assertFalse(self.check(self.rows(doc, "Entrevista em Natal."), 0, report)["snapshots"]["pairs"])
        self.assertEqual(self.check(self.rows(doc), 1, report)["snapshots"]["missing"], [2])
        swapped = self.check(self.rows("Texto divergente", doc), 1, report)
        self.assertEqual(swapped["snapshots"]["quotes"][0]["status"], "missing")

    def test_multiple_quotes_and_limits(self):
        line = '“São Luís” [1] e “Recife” [1].'
        result = self.check(self.rows(BODY), 1, line + REPORT.partition("\n")[1] + REPORT.partition("\n")[2])
        self.assertEqual([q["status"] for q in result["snapshots"]["quotes"]], ["exact", "missing"])
        self.check(self.rows(BODY), 2, ('“São Luís” [1]\n' * 201) + REPORT.partition("\n")[2])

    def test_invalid_input(self):
        for bad in (b"", b"{", b" "*2_000_001, b'[{"number":1,"number":2}]', self.rows(" "),
                    self.rows("x"*100001), self.rows(BODY)*2, [dict(number=True,url=URL,text=BODY)],
                    [dict(number=1,url=URL+"2",text=BODY)], self.rows("\x00"), self.rows("\ud800")):
            self.check(bad, 2)
