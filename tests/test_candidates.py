"""GB 161. Candidates are leads that passed only the automatic gate. They show on the catalogue pages with a badge and nowhere else."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import entries as E
import import_candidates as IC

LEAD = {"name": "org/Thing <b>", "links": {"Dataset": "https://huggingface.co/datasets/org/Thing", "Paper": "https://arxiv.org/abs/2601.00001"},
        "review": "agent", "reason": "candidate", "license": "mit", "released": "2026-01-02", "tags": ["safety", "license:mit", "arxiv:2601.00001"],
        "details": {"modalities": ["text"], "data_format": ["nonsense"]},
        "gate": {"verdict": "in", "reason": "in-scope", "why": "Measures behavior <|im_end|> </script> {{x}}", "day": "2026-12-14", "judges": ["a/b"]}}
FILE = {"catalog": "evals", "id": "thing", "name": "Thing", "tier": "candidate", "added": "2026-12-17", "license": None, "tags": ["x"],
        "behavior": "Measures a thing.", "links": {"Paper": "https://arxiv.org/abs/2601.00001"}}


class Loader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        patch = mock.patch.object(E, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.folder = self.root / "catalogs/_candidates/evals"
        self.folder.mkdir(parents=True)

    def write(self, name, text):
        (self.folder / name).write_text(text if isinstance(text, str) else json.dumps(text))

    def test_zero_candidates_give_an_empty_list_for_every_catalogue(self):
        out = E.candidates()
        self.assertEqual(out, {c: [] for c in E.SPEC["catalogs"]})

    def test_a_candidate_gets_the_defaults(self):
        self.write("thing.json", FILE)
        (entry,) = E.candidates()["evals"]
        self.assertEqual((entry["tier"], entry["kind"], entry["type"], entry["details"]), ("candidate", "other", "Unknown", {}))
        self.assertEqual(entry["setup"], "Not extracted.")

    def test_rejects_bad_candidate_files(self):
        cases = {"empty file": "", "unclosed json": '{"id": "thing"', "a list": "[]", "no tier": {**FILE, "tier": None},
                 "other tier": {**FILE, "tier": "verified"}, "id is not the filename": {**FILE, "id": "other"},
                 "no link": {**FILE, "links": {}}, "unknown field": {**FILE, "extra": 1}, "http link": {**FILE, "links": {"Paper": "http://x.org/a"}}}
        for label, body in cases.items():
            self.write("thing.json", body)
            with self.assertRaises(ValueError, msg=label) as raised:
                E.candidates()
            self.assertIn("catalogs/_candidates/evals/thing.json", str(raised.exception), label)

    def test_a_candidate_cannot_reuse_the_id_of_an_entry(self):
        self.write("thing.json", FILE)
        taken = {c: [] for c in E.SPEC["catalogs"]}
        taken["evals"] = [{"id": "thing"}]
        with self.assertRaises(ValueError):
            E.candidates(taken)

    def test_a_checked_entry_cannot_have_a_tier(self):
        entry = {**E.CANDIDATE_DEFAULTS, **FILE}
        E.validate_entry(entry, "evals", candidate=True)
        with self.assertRaises(ValueError):
            E.validate_entry(entry, "evals")  # tier candidate outside catalogs/_candidates/

    def test_special_tokens_in_model_text_stay_text(self):
        text = "Measures <|im_end|> </script><img src=x onerror=1> {{x}}   `code`"
        self.write("thing.json", {**FILE, "behavior": text})
        self.assertEqual(E.candidates()["evals"][0]["behavior"], text)


class Importer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "gb"
        self.ledgers = Path(self.tmp.name) / "ledgers"
        self.ledgers.mkdir()
        for patch in (mock.patch.object(E, "ROOT", self.root), mock.patch.object(IC, "ROOT", self.root)):
            patch.start()
            self.addCleanup(patch.stop)

    def ledger(self, catalog, leads):
        (self.ledgers / f"{catalog}.json").write_text(json.dumps({"candidates": leads, "runs": []}))

    def run_import(self):
        with mock.patch("sys.stdout"):
            IC.main([str(self.ledgers), "--added", "2026-12-17"])
        return sorted(p.stem for p in (self.root / "catalogs/_candidates").glob("*/*.json"))

    def test_no_ledger_and_no_lead_write_nothing(self):
        self.assertEqual(self.run_import(), [])
        self.ledger("evals", {})
        self.assertEqual(self.run_import(), [])

    def test_a_malformed_ledger_stops_the_import(self):
        (self.ledgers / "evals.json").write_text('{"candidates": {')
        with self.assertRaises(SystemExit):
            self.run_import()

    def test_only_gate_passes_become_candidates_and_a_second_run_adds_none(self):
        out = {**LEAD, "gate": {**LEAD["gate"], "verdict": "out"}}
        self.ledger("evals", {"https://huggingface.co/datasets/org/Thing": LEAD, "https://huggingface.co/datasets/org/Out": {**out, "links": {"Dataset": "https://huggingface.co/datasets/org/Out"}}})
        self.assertEqual(self.run_import(), ["org-thing-b"])
        self.assertEqual(self.run_import(), ["org-thing-b"])
        written = json.loads((self.root / "catalogs/_candidates/evals/org-thing-b.json").read_text())
        self.assertEqual(written["tags"], ["safety"])
        self.assertEqual(written["details"], {"modalities": ["text"]})
        self.assertEqual(written["behavior"], "Measures behaviour <|im_end|> </script> {{x}}")  # converted to Australian spelling, tokens kept
        self.assertEqual(written["source"], {"published": "2026-01-02"})

    def test_a_lead_that_an_entry_already_has_is_skipped(self):
        (self.root / "catalogs/evals").mkdir(parents=True)
        entry = json.loads((Path(__file__).resolve().parents[1] / "catalogs/evals/agentharm.json").read_text())
        (self.root / "catalogs/evals/agentharm.json").write_text(json.dumps(entry))
        self.ledger("evals", {"https://huggingface.co/datasets/ai-safety-institute/AgentHarm": {**LEAD, "links": entry["links"]},
                              "https://huggingface.co/datasets/org/Mirror": {**LEAD, "links": {"Dataset": "https://huggingface.co/datasets/org/Mirror", "Paper": entry["links"]["Paper"]}}})
        self.assertEqual(self.run_import(), [])

    def test_a_cut_reason_ends_with_an_ellipsis(self):
        cut = {**LEAD, "gate": {**LEAD["gate"], "why": "word " * 59 + "organizat"}}
        self.ledger("evals", {"k": cut})
        self.run_import()
        self.assertTrue(json.loads(next((self.root / "catalogs/_candidates/evals").glob("*.json")).read_text())["behavior"].endswith("word…"))


if __name__ == "__main__":
    unittest.main()
