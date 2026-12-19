"""GB 278: lab pages come from existing entries only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import labs  # noqa: E402

CARD = {"id": "c1", "name": "Card <|im_end|> & {{x}}", "tags": ["Preparedness Framework".lower()], "source": {"organisation": "Google", "published": "2025-01-01"},
        "subjects": [{"name": "M1", "release_date": "2025-01", "weights": "closed"}], "details": {"reports_evals": [{"id": "e1", "section": "s"}, {"id": "gone", "section": "s"}, {"name": "No id (GB 266)", "section": "s", "result": "0.1"}]}}
SHOWN = {"modelcards": [CARD, {**CARD, "id": "c2", "name": "Card 2", "source": {"organisation": "Google DeepMind"}}], "evals": [{"id": "e1", "name": "Eval"}],
         "incidents": [{"id": "i1", "name": "Incident", "source": {"organisation": "Google DeepMind"}}, {"id": "i2", "name": "Other", "source": None}]}


class Labs(unittest.TestCase):
    def test_empty_input_gives_only_the_index(self):
        self.assertEqual(list(labs.pages({})), ["labs.html"])
        self.assertIn("No labs.", labs.index_body({}))

    def test_zero_cards_zero_evals_and_no_framework_say_so(self):
        body = labs.lab_body("X", {"modelcards": []})
        self.assertIn("Model cards (0)", body)
        self.assertIn("No card of this lab names a framework", body)

    def test_malformed_entries_do_not_raise(self):
        shown = {"modelcards": [{"id": "a", "name": "A", "source": {}}, {"id": "b", "name": "B", "source": {"organisation": None}, "subjects": None, "details": None, "tags": None}], "incidents": [{"id": "i", "name": "I"}]}
        self.assertEqual(labs.lab_names(shown), [])
        self.assertIn("Model cards (0)", labs.lab_body("A", shown))

    def test_alias_merge_links_and_special_tokens(self):
        self.assertEqual(labs.lab_names(SHOWN), ["Google DeepMind"])
        body = labs.lab_body("Google DeepMind", SHOWN)
        self.assertIn("Model cards (2)", body)
        self.assertIn("Evaluations its cards report (1)", body)  # the id "gone" is not an entry, so no link
        self.assertIn("Preparedness Framework", body)
        self.assertIn('entry.html?c=incidents&amp;id=i1', body)
        self.assertNotIn("i2", body)
        self.assertNotIn("<|im_end|>", body)
        self.assertEqual(labs.slug("xAI & Co."), "xai-co")


if __name__ == "__main__":
    unittest.main()
