# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Bilingual relation checks on literal evidence, including counterexamples."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/deep-research/scripts/check_citations.py"
URL = "https://example.org/nota"
PT = "Lia fundou a Aurora."
EN = "Lia founded Aurora."
# Every case goes through the Markdown parser, source binding and snapshot checker.
CASES = [
    (PT, PT, "SUPPORTED", "aligned"),
    (EN, EN, "SUPPORTED", "aligned"),
    (PT, "A Aurora foi fundada por Lia.", "SUPPORTED", "aligned"),
    (EN, "Aurora was founded by Lia.", "SUPPORTED", "aligned"),
    (PT, "Lia não fundou a Aurora.", "CONTRADICTED", "negation"),
    (EN, "Lia did not found Aurora.", "CONTRADICTED", "negation"),
    (PT, "A Aurora não foi fundada por Lia.", "CONTRADICTED", "negation"),
    (EN, "Aurora was not founded by Lia.", "CONTRADICTED", "negation"),
    ("Lia nunca fundou a Aurora.", PT, "CONTRADICTED", "negation"),
    ("Lia didn't found Aurora.", EN, "CONTRADICTED", "negation"),
    (PT, "A Aurora fundou Lia.", "UNSUPPORTED", "reversed_roles"),
    (EN, "Aurora founded Lia.", "UNSUPPORTED", "reversed_roles"),
    (PT, "Lia visitou a Aurora.", "UNSUPPORTED", "different_predicate"),
    (EN, "Lia visited Aurora.", "UNSUPPORTED", "different_predicate"),
    (PT, "Lia teria fundado a Aurora.", "PARTIAL", "weaker_evidence"),
    (EN, "Lia may have founded Aurora.", "PARTIAL", "weaker_evidence"),
    (PT, "Liana fundou a Aurora.", "UNSUPPORTED", "different_endpoints"),
    (EN, "Liana founded Aurora.", "UNSUPPORTED", "different_endpoints"),
    (PT, "Lia fundou a Aurora em 2020.", "UNVERIFIED", "time_scope"),
    (EN, "Lia founded Aurora in 2020.", "UNVERIFIED", "time_scope"),
    (PT, "Lia não só fundou a Aurora como a financiou.", "UNVERIFIED", "outside_grammar"),
    (EN, "Lia not only founded Aurora but financed it.", "UNVERIFIED", "outside_grammar"),
    ("O Atlas usa Redis.", "O Atlas não usa Redis.", "CONTRADICTED", "negation"),
    ("Atlas usa Redis.", "Atlas pode usar Redis.", "PARTIAL", "weaker_evidence"),
    ("Atlas uses Redis.", "Atlas may use Redis.", "PARTIAL", "weaker_evidence"),
    ("Atlas suporta TLS 1.3.", "Atlas não suporta TLS 1.3.", "CONTRADICTED", "negation"),
    ("Atlas supports TLS 1.3.", "Atlas does not support TLS 1.3.", "CONTRADICTED", "negation"),
    ("Atlas uses Redis.", "Atlas does not use Redis.", "CONTRADICTED", "negation"),
    ("Atlas depende de Redis.", "Redis depende de Atlas.", "UNSUPPORTED", "reversed_roles"),
    ("Atlas depends on Redis.", "Redis depends on Atlas.", "UNSUPPORTED", "reversed_roles"),
    ("A taxa caiu 0,5%.", "A taxa caiu 5%.", "CONTRADICTED", "different_value"),
    ("The rate fell by 0.5%.", "The rate fell by 5%.", "CONTRADICTED", "different_value"),
    ("A taxa caiu 5%.", "A taxa subiu 5%.", "CONTRADICTED", "opposite_trend"),
    ("Costs rose by 5%.", "Costs fell by 5%.", "CONTRADICTED", "opposite_trend"),
    ("A taxa caiu 5%.", "A taxa caiu 5 pontos percentuais.", "UNVERIFIED", "measurement_basis"),
    ("Costs rose by 5%.", "Costs rose to 5%.", "UNVERIFIED", "measurement_basis"),
    ("A taxa caiu 5,00%.", "A taxa caiu 5%.", "SUPPORTED", "aligned"),
    ("Costs rose by 5.00%.", "Costs increased by 5%.", "SUPPORTED", "aligned"),
]


class RelationTests(unittest.TestCase):
    def run_report(self, text, body, expected, flags=("--semantic",)):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "text.json"
            file.write_text(json.dumps([dict(number=1, url=URL, text=body)]), encoding="utf-8")
            cmd = [sys.executable, "-IB", SCRIPT, "-", "--snapshots", file, "--json", *flags]
            report = f"{text}\n\n## Fontes\n[1] {URL} 2025-06-01\n"
            p = subprocess.run(cmd, input=report.encode(), timeout=10, capture_output=True)
            self.assertEqual(p.returncode, expected, p.stderr or p.stdout[:600])
            return json.loads(p.stdout)

    def test_bilingual_cases(self):
        # The same source text may be quoted for multiple different assertions.
        for statement, quote, verdict, reason in CASES:
            with self.subTest(statement=statement, quote=quote):
                r = self.run_report(f"{statement} “{quote}” [1]", quote, int(verdict != "SUPPORTED"))
                q = r["snapshots"]["quotes"][0]
                self.assertEqual(q["status"], "exact")
                self.assertEqual(q["support"], dict(verdict=verdict, reason=reason))

    def test_context_and_coverage(self):
        for claim, body, reason in [
            (PT, "É falso que " + PT, "clipped_context"),
            (EN, "It is false that " + EN, "clipped_context"),
            (PT, PT + " Porém o relato foi desmentido.", "nearby_caveat"),
            (EN, EN + " However, the report was withdrawn.", "nearby_caveat"),
            (PT, PT + " Lia não fundou a Aurora.", "nearby_conflict"),
            (EN, "Lia did not found Aurora. " + EN, "nearby_conflict"),
            (PT, PT + " " + PT, "ambiguous_location"),
            (EN, EN + " " + EN, "ambiguous_location"),
        ]:
            with self.subTest(body=body):
                r = self.run_report(f'{claim} "{claim}" [1]', body, 1)
                self.assertEqual(r["snapshots"]["quotes"][0]["support"]["reason"], reason)
        for text in ["Afirmação [1]", f"{EN} “{EN}” [1] Unchecked [1]", f"“{PT}” [1]",
                     f"{PT} “{PT}” [1]\nOutra [1]", f"{'A'*1001} “{PT}” [1]"]:
            self.run_report(text, PT if EN not in text else EN, 1)

    def test_nearby_disclaimers_and_exceptions(self):
        for claim, note in [(PT, "A afirmação é falsa."), (EN, "This claim is false."),
                            (PT, "Ressalva: o registro está em disputa."), (EN, "This result was retracted."),
                            ("Atlas usa Redis.", "Somente no modo de teste."),
                            ("Atlas supports TLS.", "Only in version 1.")]:
            with self.subTest(note=note):
                result = self.run_report(f'{claim} “{claim}” [1]', claim + " " + note, 1)
                self.assertEqual(result["snapshots"]["quotes"][0]["support"]["reason"], "nearby_caveat")

    def test_negated_measurements(self):
        for statement, passage, verdict in [
                ("A taxa caiu 5%.", "A taxa não caiu 5%.", "CONTRADICTED"),
                ("Costs rose by 5%.", "Costs did not rise by 5%.", "CONTRADICTED"),
                ("A taxa caiu 5%.", "A taxa não caiu 2%.", "UNVERIFIED"),
                ("Costs rose by 5%.", "Costs did not fall by 5%.", "UNVERIFIED")]:
            with self.subTest(passage=passage):
                r = self.run_report(f"{statement} “{passage}” [1]", passage, 1)
                self.assertEqual(r["snapshots"]["quotes"][0]["support"]["verdict"], verdict)

    def test_normalized_quote_and_default_warning(self):
        q = "Lia não fundou a Aurora."
        result = self.run_report(f"{PT} “{q}” [1]", q.replace("ã", "a\u0303"), 0, flags=())
        self.assertEqual(result["summary"]["warnings"], 1)
        self.assertEqual(result["snapshots"]["quotes"][0]["status"], "normalized")
        self.run_report(f"{PT} “{q}” [1]", q, 1, flags=("--strict",))

    def test_missing_snapshots(self):
        p = subprocess.run([sys.executable, "-IB", SCRIPT, "-", "--semantic"],
                           input=b"", capture_output=True, timeout=10)
        self.assertEqual(p.returncode, 2)
        self.assertIn(b"--snapshots", p.stderr)


class PublishedLanguageTests(unittest.TestCase):
    """Short synthetic regressions for patterns observed in primary documents."""
    def test_real_document_constructions(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("review", SCRIPT.with_name("relation_support.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for claim, evidence, expected in [
            ("O índice aumentou 2,1% em 2022.", "Em 2022 o índice cresceu 2,1% em relação ao ano anterior.", "SUPPORTED"),
            ("Sales rose by 2.1% in 2022.", "Sales increased 2.8 percent in 2022.", "CONTRADICTED"),
            ("Atlas suporta Linux.", "O Atlas é compatível com Linux, Solaris e Windows.", "SUPPORTED"),
            ("Atlas supports Linux.", "Atlas supports Windows and Solaris.", "UNVERIFIED"),
            ("Ana fundou a Lua.", "A Lua foi fundada por Lia e Ana.", "SUPPORTED"),
            ("Sun founded Mia.", "Sun was founded by Mia and Leo.", "UNVERIFIED"),
            ("Nova usa HTTP/3.", "Nova usa HTTP/2.", "UNSUPPORTED"),
            ("API uses XML.", "API uses XML with permission only.", "UNVERIFIED"),
            ("Atlas usa Redis.", "Atlas usa Redis se configurado.", "UNVERIFIED"),
            ("The client requires Core 1.0 or newer.", "The client requires Core 1.0 or newer.", "SUPPORTED"),
            ("Atlas usa SQL.", "Atlas não utiliza qualquer SQL, assim, ele é diferente.", "CONTRADICTED"),
            ("O Atlas usa Protocolo (ABC).", "O Atlas usa Protocolo (XYZ).", "UNVERIFIED"),
            ("Cloud supports secure transport (FTP).", "Cloud supports secure transport (TLS).", "UNVERIFIED"),
            ("Cloud supports private APIs.", "Yes, Cloud supports private APIs.", "SUPPORTED"),
        ]:
            with self.subTest(claim=claim):
                self.assertEqual(mod.compare(claim, evidence)[0], expected)
