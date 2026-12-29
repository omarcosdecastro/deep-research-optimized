# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: Apache-2.0
"""Development controls for directional inferences."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/deep-research/scripts"))
try:
    from relation_support import assess
finally:
    sys.path.pop(0)


class ParaphraseTests(unittest.TestCase):
    def test_inference_and_control(self):
        for passage, supported, control in [
            ("Sol, funded by Lua, is a project.", "Lua financed Sol.", "Sol financed Lua."),
            ("Sol, criado por Lia, é um projeto.", "Lia criou Sol.", "Sol criou Lia."),
            ("Lua provided funding for Sol.", "Lua funded Sol.", "Sol funded Lua."),
            ("Lia é a autora de Sol.", "Lia escreveu Sol.", "Lia publicou Sol."),
            ("Sol was published by Lua.", "Lua published Sol.", "Lua wrote Sol."),
            ("Sol tem sede em Lima.", "Sol está sediada em Lima.", "Sol foi fundada em Lima."),
            ("Lia e Ana fundaram Sol.", "Lia fundou Sol.", "Sol fundou Lia."),
            ("Sol’s founder was Lia.", "Lia founded Sol.", "Lia co-founded Sol."),
            ("A fundadora de Sol foi Lia.", "Lia fundou Sol.", "Ana fundou Sol."),
            ("The acquisition of Sol by Lua occurred in 2020.", "Lua bought Sol.", "Sol acquired Lua."),
            ("A aquisição de Sol por Lua ocorreu em 2020.", "Lua comprou Sol.", "Lua comprou Sol em 2021."),
            ("Sol was purchased by Lua.", "Lua acquired Sol.", "Sol bought Lua."),
            ("Atlas is written in Rust.", "Atlas uses Rust.", "Atlas requires Rust."),
            ("Atlas usa Rust.", "Atlas utiliza Rust.", "Atlas é escrito em Rust."),
            ("JSON is a prerequisite for Atlas.", "Atlas requires JSON.", "JSON requires Atlas."),
            ("Atlas inclui Edit e Sync.", "Sync faz parte de Atlas.", "Atlas faz parte de Sync."),
            ("Atlas offers support for Linux and Solaris.", "Atlas supports Linux.", "Atlas supports BSD."),
            ("Atlas oferece suporte a dois tipos de rede: local e pública.", "Atlas suporta rede local.", "Atlas suporta rede privada."),
        ]:
            with self.subTest(passage=passage):
                self.assertEqual(assess(supported, passage, passage)["verdict"], "SUPPORTED")
                self.assertNotEqual(assess(control, passage, passage)["verdict"], "SUPPORTED")

    def test_scope(self):
        for claim, passage in [
            ("Lua bought Sol.", "Lua reportedly acquired Sol."),
            ("Lua comprou Sol.", "Lua não adquiriu Sol."),
            ("Atlas uses Rust.", "Atlas is written in Rust only if enabled."),
            ("Atlas usa Rust.", "Atlas é escrito em Rust quando necessário."),
            ("Atlas requires JSON.", "Atlas needs JSON or XML."),
            ("Atlas supports Red.", "Atlas offers support for Red and blue widgets."),
            ("Lua bought Sol.", "Lua may have acquired Sol."),
            ("Lua comprou Sol.", "Lua teria adquirido Sol."),
            ("Lia founded Sol.", "Lia and Ana founded Sol in 2012."),
            ("", ""), ("?", "??"), ("X" * 1001, "Atlas uses Rust."),
        ]:
            with self.subTest(passage=passage):
                self.assertNotEqual(assess(claim, passage, passage)["verdict"], "SUPPORTED")
