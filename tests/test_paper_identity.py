# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""An article is one origin even when its evidence spans editions or pages."""
import json
import unittest

if __package__:
    from .test_citation_workflows import cc, codes, run_cli
else:
    from test_citation_workflows import cc, codes, run_cli


ABS = "https://arxiv.org/abs/1706.03762"
PDF = "https://arxiv.org/pdf/1706.03762"
VIEW = "https://www.alphaxiv.org/pdf/1706.03762"
DOI = "https://doi.org/10.48550/arXiv.1706.03762"


def report(*urls):
    body = " ".join(f"[{n}]" for n in range(1, len(urls) + 1))
    return body + "\n\n## Sources\n" + "".join(
        f"[{n}] Identical title — {url} — 2025-01-01\n" for n, url in enumerate(urls, 1))


class ArticleTests(unittest.TestCase):
    def test_aliases(self):
        for a, b in [(ABS, VIEW), (ABS, DOI), (ABS + "v7", PDF + "v7.pdf"),
                     (PDF + "v2.pdf#page=2", VIEW + "v2?page=2"),
                     ("https://export.arxiv.org/abs/hep-th/9901001v2",
                      "https://arxiv.org/pdf/hep-th/9901001v2.pdf"),
                     (ABS, "https://ALPHAXIV.org:443/abs/1706.03762")]:
            with self.subTest(b=b):
                result = cc.parse(report(a, b))
                self.assertIn("duplicate_source", codes(result))
                self.assertEqual(len(result.article_groups), 1)
                self.assertEqual([s.url for s in result.sources.values()], [a, b])

    def test_strict_keeps_all_locators_and_unknown_revision(self):
        urls = [ABS, ABS + "v1", ABS + "v7", VIEW + "v7?page=2", PDF + "v7.pdf#page=6"]
        run = run_cli(report(*urls).encode(), "--strict", "--json")
        self.assertEqual(run.returncode, 0, run.stdout)
        data = json.loads(run.stdout)
        self.assertEqual([i["code"] for i in data["issues"]], ["related_article"])
        self.assertEqual(data["summary"]["sources"], 5)
        group = data["article_groups"]["arxiv:1706.03762"]
        self.assertEqual([m["url"] for m in group], urls)
        self.assertEqual([m["number"] for m in group], [1, 2, 3, 4, 5])
        self.assertEqual([m["revision"] for m in group], [None, "v1", "v7", "v7", "v7"])
        self.assertEqual([m["page"] for m in group], [None, None, None, "2", "6"])

    def test_duplicate_is_error_even_after_other_revision(self):
        run = run_cli(report(ABS, ABS + "v1", DOI).encode(), "--strict")
        self.assertEqual(run.returncode, 1)
        self.assertIn(b"duplicate_source", run.stdout)
        self.assertIn(b"[3] and [1]", run.stdout)

    def test_ambiguous_inputs_never_supply_an_identity(self):
        for url in ["", "https://alphaxiv.org.example.org/abs/1706.03762",
                    "https://arxiv.org@other.invalid/abs/1706.03762",
                    ABS.replace("1706", "1713"), ABS.replace(".org", ".org:8888"),
                    VIEW + "?id=1706.03762", VIEW + "?page=0", VIEW + "?page=1#page=2",
                    VIEW + "v0", VIEW + "v" + "1"*4096, DOI + ".erratum", ABS + "#section"]:
            with self.subTest(url=url[:80]):
                result = cc.parse(report(ABS, url))
                self.assertNotIn("duplicate_source", codes(result))
                self.assertNotIn("related_article", codes(result))
                self.assertEqual(sum(map(len, result.article_groups.values())), 1)

    def test_distinct_ids_same_title(self):
        result = cc.parse(report(ABS, "https://arxiv.org/abs/2604.03173"))
        self.assertEqual(len(result.article_groups), 2)
        self.assertFalse(result.issues)

    def test_other_documents_keep_page_fragments(self):
        for base in ["https://example.org/a.pdf", "https://doi.org/10.5555/abc"]:
            result = cc.parse(report(base + "#page=1", base + "#page=2"))
            self.assertFalse(result.issues)

    def test_clickable_citations(self):
        for target, listed, conflict in [(VIEW + "v1", ABS + "v1", False),
                                         (PDF + "v2", ABS + "v1", True),
                                         (PDF + "#page=2", PDF + "#page=6", True),
                                         (VIEW + "v2?page=2", ABS, False)]:
            text = report(listed).replace("[1]", f"[[1]]({target})", 1)
            self.assertEqual("link_mismatch" in codes(cc.parse(text)), conflict, text)
