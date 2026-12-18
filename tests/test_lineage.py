"""GB 282: eval lineage demo. Edges come from entry text and new_version only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lineage  # noqa: E402


def ev(id, name, text="", **extra):
    return {"id": id, "name": name, "behavior": text, "setup": None, "evidence": "", "limitation": "", **extra}


class LineageTest(unittest.TestCase):
    def test_empty_and_zero(self):
        self.assertEqual(lineage.edges([]), [])
        body = lineage.lineage_body([])
        self.assertIn("Demo. 0 links between 0 evaluations", body)
        self.assertNotIn("<section", body)  # zero count: no graph
        self.assertEqual(lineage.components([]), [])

    def test_text_edge_and_new_version(self):
        a, b, c = ev("a", "AlphaBench", "A translation of BetaSet into 20 languages."), ev("b", "BetaSet"), ev("c", "GammaBench", new_version="a")
        found = lineage.edges([a, b, c])
        self.assertEqual([(e["from"], e["to"], e["label"]) for e in found], [("a", "b", "translates"), ("a", "c", "supersedes")])
        self.assertEqual(lineage.components(found), [["a", "b", "c"]])
        self.assertIn("2 links between 3 evaluations", lineage.lineage_body([a, b, c]))

    def test_no_relation_word_no_edge(self):
        self.assertEqual(lineage.edges([ev("a", "AlphaBench", "Compared with BetaSet on the same prompts."), ev("b", "BetaSet")]), [])

    def test_malformed_names_and_special_tokens(self):
        # Unclosed parenthesis, regex characters, a self-reference and an unknown new_version must not raise or link.
        a = ev("a", "C++ (Bench [v2", "Based on C++ (Bench [v2 itself.", new_version="missing")
        b = ev("b", "Other*Bench", "Derived from AlphaBench? No.")
        self.assertEqual(lineage.edges([a, b]), [])
        # Page markup, placeholders and special tokens in model text are escaped, not run.
        x = ev("x", "<script>XBench", "")
        y = ev("y", "YBench", "Extends <script>XBench {{BODY}} <|im_end|> done.")
        body = lineage.lineage_body([x, y])
        self.assertNotIn("<script>", body)
        self.assertEqual(body.count("<li>"), body.count("</li>"))
        self.assertEqual(body.count("<section"), body.count("</section>"))


if __name__ == "__main__":
    unittest.main()
