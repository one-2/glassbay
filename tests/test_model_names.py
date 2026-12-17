import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import model_names as M


class ModelNames(unittest.TestCase):
    def test_spellings_merge(self):
        m = M.canonical_map({"Claude 4.5 Sonnet": 1, "Claude-Sonnet-4.5": 2})
        self.assertEqual(m["Claude 4.5 Sonnet"], m["Claude-Sonnet-4.5"])

    def test_variants_stay_apart(self):
        names = ["GPT-4", "GPT-4o", "GPT-4 + CoT", "Llama-2-7b-chat", "Llama-2-13b-chat", "DeBERTa-small", "DeBERTa-xsmall", "w/ empty", "w/o empty"]
        m = M.canonical_map({n: 1 for n in names})
        self.assertEqual(len(set(m.values())), len(names))

    def test_empty_and_zero(self):
        self.assertEqual(M.canonical_map({}), {})
        self.assertEqual(M.annotate({}), {})
        self.assertEqual(set(M.canonical_map({"": 0}).values()), {""})

    def test_malformed_records(self):
        scores = {"a/b": [{}, {"model": None}, {"model": {}}, {"model": {"name": 5}}, {"model": {"name": "<s>[INST]"}}]}
        self.assertEqual(M.annotate(scores), {})

    def test_special_tokens(self):
        m = M.canonical_map({"<|im_start|>": 1, "<|im-start|>": 1, "\\u0000": 1})
        self.assertEqual(m["<|im_start|>"], m["<|im-start|>"])

    def test_annotate_keeps_name(self):
        scores = {"a/b": [{"model": {"name": "Kimi K2.6"}}, {"model": {"name": "Kimi-K2.6"}}, {"model": {"name": "Kimi-K2.6"}}]}
        merged = M.annotate(scores)
        self.assertEqual(merged, {"Kimi K2.6": "Kimi-K2.6"})
        self.assertEqual(scores["a/b"][0]["model"], {"name": "Kimi K2.6", "canonical": "Kimi-K2.6"})
        self.assertNotIn("canonical", scores["a/b"][1]["model"])

    def test_checked_pairs(self):
        rows = [l.split("\t") for l in (ROOT / "tests/fixtures/model_name_pairs.tsv").read_text().splitlines()]
        self.assertEqual(len(rows), 25)
        for a, b in rows:
            m = M.canonical_map({a: 1, b: 1})
            self.assertEqual(m[a], m[b], (a, b))


if __name__ == "__main__":
    unittest.main()
