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

    def test_subjects_are_annotated(self):
        groups = {"evals": [{"subjects": [{"name": "Qwen3 8B"}, {"name": "Qwen3-8B"}, "x", {}, {"name": None}]}, {"subjects": None}, {}]}
        annotate = M.annotate({}, groups)
        self.assertEqual(len(annotate), 1)
        names = [s for s in groups["evals"][0]["subjects"][:2]]
        self.assertEqual(names[0].get("canonical", names[0]["name"]), names[1].get("canonical", names[1]["name"]))
        self.assertEqual(names[0]["name"], "Qwen3 8B")
        self.assertEqual(M.annotate({}, {}), {})
        self.assertEqual(M.annotate({"a/b": []}, {"c": []}), {})

    def test_checked_pairs(self):
        rows = [l.split("\t") for l in (ROOT / "tests/fixtures/model_name_pairs.tsv").read_text().splitlines()]
        self.assertEqual(len(rows), 25)
        for a, b in rows:
            m = M.canonical_map({a: 1, b: 1})
            self.assertEqual(m[a], m[b], (a, b))

    def test_checked_subject_pairs(self):
        rows = [l.split("\t") for l in (ROOT / "tests/fixtures/subject_name_pairs.tsv").read_text().splitlines()]
        self.assertEqual(len(rows), 96)
        m = M.canonical_map({n: 1 for r in rows for n in r})
        for a, b in rows:
            self.assertEqual(m[a], m[b], (a, b))

    def test_ledger_confirm_and_reject(self):
        row = lambda v, i, d: {"variant": v, "into": i, "verdict": d, "source": "https://example.org/x", "checked": "2026-12-18"}
        counts = {"Qwen 3.5 397A17B": 1, "Qwen3.5-397B-A17B": 2, "GPT4": 1, "GPT-4": 2}
        self.assertEqual(M.canonical_map(counts)["Qwen 3.5 397A17B"], "Qwen 3.5 397A17B")  # not merged without a verdict
        m = M.canonical_map(counts, [row("Qwen 3.5 397A17B", "Qwen3.5-397B-A17B", "confirmed")])
        self.assertEqual(m["Qwen 3.5 397A17B"], "Qwen3.5-397B-A17B")
        self.assertEqual(M.canonical_map(counts)["GPT4"], "GPT-4")  # the rules join it
        self.assertEqual(M.canonical_map(counts, [row("GPT4", "GPT-4", "rejected")])["GPT4"], "GPT4")  # a rejection splits it

    def test_verdicts_keep_spelling_mates(self):
        row = lambda v, i, d: {"variant": v, "into": i, "verdict": d, "source": "https://example.org/x", "checked": "2026-12-18"}
        counts = {"Qwen 3.5 397A17B": 1, "Qwen-3.5-397A17B": 1, "Qwen3.5-397B-A17B": 2, "Qwen2.5-7B-Instruct": 2, "Qwen2.5 7B Instruct": 1, "Qwen2.5-VL-7B-Instruct": 1}
        rows = [row("Qwen 3.5 397A17B", "Qwen3.5-397B-A17B", "confirmed"), row("Qwen2.5-7B-Instruct", "Qwen2.5-VL-7B-Instruct", "rejected")]
        m = M.canonical_map(counts, rows)
        self.assertEqual({m["Qwen 3.5 397A17B"], m["Qwen-3.5-397A17B"], m["Qwen3.5-397B-A17B"]}, {"Qwen3.5-397B-A17B"})
        self.assertEqual(M.canonical_map({"Qwen 3.5 397A17B": 5, "Qwen3.5-397B-A17B": 1}, rows)["Qwen 3.5 397A17B"], "Qwen3.5-397B-A17B")  # into wins over the count
        self.assertEqual(m["Qwen2.5 7B Instruct"], m["Qwen2.5-7B-Instruct"])
        self.assertNotEqual(m["Qwen2.5-7B-Instruct"], m["Qwen2.5-VL-7B-Instruct"])
        self.assertEqual(M.proposals(counts, rows), [])

    def test_proposals(self):
        counts = {"Qwen 3.5 397A17B": 1, "Qwen3.5-397B-A17B": 2, "GPT-4": 1, "GPT-4o": 1, "Llama 3 1 8B": 1, "Llama 3.1 8B": 3, "Gemma 2B": 1, "Gemma 7B": 1}
        found = {(p["variant"], p["into"]) for p in M.proposals(counts)}
        self.assertEqual(found, {("Qwen 3.5 397A17B", "Qwen3.5-397B-A17B"), ("Llama 3 1 8B", "Llama 3.1 8B")})  # numbers differ: no proposal for Gemma
        done = [{"variant": "Qwen 3.5 397A17B", "into": "Qwen3.5-397B-A17B", "verdict": "rejected", "source": "https://x.org", "checked": "d"}]
        self.assertEqual({p["variant"] for p in M.proposals(counts, done)}, {"Llama 3 1 8B"})
        self.assertEqual(M.proposals({}), [])
        self.assertEqual(M.proposals({"a": 0}), [])
        self.assertEqual(M.rule_merges({"GPT4": 1, "GPT-4": 2}), [{"variant": "GPT4", "into": "GPT-4"}])
        self.assertEqual(M.rule_merges({}), [])

    def test_rows_and_due(self):
        good = {"variant": "a", "into": "b", "verdict": "confirmed", "source": "https://x.org/p", "checked": "2026-12-18"}
        self.assertEqual(M.valid_row(good), [])
        for bad in (None, {}, {**good, "source": "http://x.org"}, {**good, "source": ""}, {**good, "verdict": "maybe"}, {**good, "into": "a"}, {**good, "variant": 5}, {**good, "checked": None}):
            self.assertTrue(M.valid_row(bad), bad)
        self.assertFalse(M.due({"reviewed_items": 100}, 149))
        self.assertTrue(M.due({"reviewed_items": 100}, 150))
        self.assertFalse(M.due({}, 0))
        self.assertTrue(M.due({}, 50))

    def test_ledger_file(self):
        ledger = M.load_ledger()
        self.assertEqual(M.load_ledger(ROOT / "no-such-file.json"), {"reviewed_items": 0, "reviewed": "", "merges": []})
        self.assertEqual(sorted(ledger), ["merges", "reviewed", "reviewed_items"])
        for row in ledger["merges"]:
            self.assertEqual(M.valid_row(row), [], row)
        pairs = [(r["variant"], r["into"]) for r in ledger["merges"]]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_special_tokens_in_verdicts(self):
        row = {"variant": "<|im_start|>", "into": "<|im_end|>", "verdict": "rejected", "source": "https://x.org/a", "checked": "d"}
        self.assertEqual(M.canonical_map({"<|im_start|>": 1, "<|im_end|>": 1}, [row])["<|im_start|>"], "<|im_start|>")
        self.assertEqual(M.canonical_map({"": 0}, [row]), {"": ""})


if __name__ == "__main__":
    unittest.main()
