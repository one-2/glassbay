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
                 "other tier": {**FILE, "tier": "verified"}, "empty tier": {**FILE, "tier": ""}, "id is not the filename": {**FILE, "id": "other"},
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
        self.assertEqual(self.run_import(), ["org-thing"])
        self.assertEqual(self.run_import(), ["org-thing"])
        written = json.loads((self.root / "catalogs/_candidates/evals/org-thing.json").read_text())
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

    def test_a_paper_link_from_a_hub_tag_is_flagged_and_a_paper_only_lead_is_not(self):
        tagged = {**LEAD, "tags": ["arxiv:2601.00001"]}
        self.assertIn("arXiv tag", IC.paper_note(tagged))
        self.assertEqual(IC.paper_note({**tagged, "tags": ["safety"]}), "")  # the tag is not on the lead
        self.assertEqual(IC.paper_note({**tagged, "links": {"Paper": "https://arxiv.org/abs/2601.00001"}}), "")
        self.assertEqual(IC.paper_note({**tagged, "links": {"Dataset": "https://huggingface.co/datasets/o/x"}}), "")
        self.assertEqual(IC.paper_note({**tagged, "tags": None}), "")

    def test_a_table_row_name_is_cleaned(self):
        row = '<tr><td width="18%">Fair&#8203;MT-&#8203;Bench &amp; Co</td><td width="46%">Multi-turn <b>fairness</b></td>'
        self.assertEqual(IC.clean_name(row), "FairMT-Bench & Co")
        self.assertEqual(IC.clean_name("a<br/>paper"), "a paper")
        for empty in ("", "   ", None, "<tr></tr>", "<tr><td></td>"):
            self.assertEqual(IC.clean_name(empty), "", repr(empty))

    def test_a_cut_reason_ends_with_an_ellipsis(self):
        cut = {**LEAD, "gate": {**LEAD["gate"], "why": "word " * 59 + "organizat"}}
        self.ledger("evals", {"k": cut})
        self.run_import()
        self.assertTrue(json.loads(next((self.root / "catalogs/_candidates/evals").glob("*.json")).read_text())["behavior"].endswith("word…"))


class Queue(unittest.TestCase):
    """The GR 66 queue results: items/<job>.json hold the leads, results/<job>.jsonl hold the verdicts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "gb"
        self.ledgers = Path(self.tmp.name) / "ledgers"
        self.ledgers.mkdir()
        for patch in (mock.patch.object(E, "ROOT", self.root), mock.patch.object(IC, "ROOT", self.root)):
            patch.start()
            self.addCleanup(patch.stop)
        self.queue = Path(self.tmp.name) / "queue"
        (self.queue / "items").mkdir(parents=True)
        (self.queue / "results").mkdir()

    def job(self, name, catalog, leads, verdicts, tail=""):
        items = [{"id": f"{catalog}|{k}", "catalog": catalog, "lead": {"key": k, **lead}} for k, lead in leads.items()]
        (self.queue / "items" / f"{name}.json").write_text(json.dumps(items))
        rows = [{"id": f"{catalog}|{k}", "verdict": v, "reason": r, "why": "Fits.", "at": "2026-12-16T06:07:37Z", "model": "m/x"} for k, (v, r) in verdicts.items()]
        (self.queue / "results" / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows) + tail)

    def run_queue(self):
        with mock.patch("sys.stdout"):
            IC.main([str(self.ledgers), "--added", "2026-12-17", "--queue", str(self.queue)])
        return {p.stem: json.loads(p.read_text()) for p in (self.root / "catalogs/_candidates").glob("*/*.json")}

    def lead(self, name, **links):
        return {"name": name, "links": links or {"Dataset": f"https://huggingface.co/datasets/org/{name}"}, "tags": []}

    def test_empty_queue_writes_nothing(self):
        self.assertEqual(self.run_queue(), {})

    def test_only_verdict_in_is_imported_and_a_cut_last_line_is_skipped(self):
        leads = {k: self.lead(k) for k in ("a", "b", "c", "d")}
        self.job("gb23-rest", "evals", leads, {"a": ("in", "in-scope"), "b": ("out", "not-useful"), "c": ("in", "unread")}, tail='{"id": "evals|d", "verd')
        out = self.run_queue()
        self.assertEqual(list(out), ["a"])
        self.assertEqual((out["a"]["tier"], out["a"]["limitation"].count("judges: m/x")), ("candidate", 1))

    def test_a_lead_that_the_audit_lets_in_is_uncertain(self):
        self.job("audit-rejected", "evals", {"z": self.lead("z")}, {"z": ("in", "in-scope")})
        out = self.run_queue()
        self.assertEqual(out["z"]["tier"], "uncertain")
        self.assertIn("judges disagree", out["z"]["limitation"])

    def test_a_lead_with_no_name_or_no_usable_link_is_skipped(self):
        leads = {"n": {**self.lead("n"), "name": "  "}, "l": {"name": "l", "links": {"Weights": "http://x.org/a", "Nonsense": "https://x.org/a"}},
                 "s": {"name": "s", "links": {"Paper": "https://arxiv.org/abs/2601.00009", "Evaluation": "https://x.org/e"}}}
        self.job("gb23-rest", "evals", leads, {k: ("in", "in-scope") for k in leads})
        self.assertEqual(list(self.run_queue()), ["s"])

    def test_a_catalogue_that_the_ledgers_do_not_cover_is_imported_from_the_queue(self):
        self.job("bf-taxonomies", "taxonomies", {"t": self.lead("t")}, {"t": ("in", "in-scope")})
        self.assertEqual(self.run_queue()["t"]["catalog"], "taxonomies")


class RealData(unittest.TestCase):
    """Reads the committed catalogues, not a temp directory."""

    def test_no_candidate_repeats_a_checked_entry_link(self):
        """Batch 3: a candidate that shares any link URL with a checked entry in any catalogue is dropped. The checked entry wins."""
        checked = {IC.url_key(u) for group in E.entries().values() for e in group for u in e["links"].values() if u}
        self.assertTrue(checked)
        repeats = [(c, e["id"]) for c, group in E.candidates().items() for e in group
                   for u in e["links"].values() if u and IC.url_key(u) in checked]
        self.assertEqual(repeats, [])


class BulkJson(unittest.TestCase):
    """GB 197 items 10 and 11: the bulk JSON lists candidates apart from entries. The card labels the gate text."""

    @classmethod
    def setUpClass(cls):
        import build
        cls.tmp = tempfile.TemporaryDirectory()
        build.build(Path(cls.tmp.name) / "site")
        cls.bulk = json.loads((Path(cls.tmp.name) / "site/catalogs.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_candidates_key_is_separate_and_every_item_has_a_tier(self):
        self.assertIn("candidates", self.bulk)
        for catalog, group in self.bulk["candidates"].items():
            self.assertIn(catalog, self.bulk["entries"])
            ids = {e["id"] for e in self.bulk["entries"][catalog]}
            for e in group:  # an empty group is fine
                self.assertTrue(e.get("tier"))
                self.assertNotIn(e["id"], ids)
        self.assertFalse(any(e.get("tier") for g in self.bulk["entries"].values() for e in g))

    def test_llms_txt_names_the_key_and_says_unchecked(self):
        text = (E.ROOT / "llms.txt").read_text()
        self.assertIn("`candidates`", text)
        self.assertIn("unchecked", text)

    def test_card_labels_gate_text_for_candidates_only(self):
        js = (E.ROOT / "catalogs.js").read_text()
        self.assertIn("if (isCandidate(entry)) body.append(el('strong', 'Why we accepted it'", js)


if __name__ == "__main__":
    unittest.main()
