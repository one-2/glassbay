"""GB 271. Hand-verified result rows: the overlay file, the marks in data/ files, and the verified-only results page."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verified  # noqa: E402


def row(**kw):
    base = {"model": {"name": "Model A"}, "metric": "accuracy", "value": 91.5, "unit": "%", "setting": None, "locator": "Table 1", "source": {"url": "https://arxiv.org/abs/2601.00001"}}
    return {**base, **kw}


def record(**kw):
    base = {"entry": "evals/x", "source_url": "https://arxiv.org/abs/2601.00001", "locator": "Table 1", "model": "Model A", "metric": "accuracy", "setting": None, "value": 91.5, "unit": "%",
            "verified": "2026-12-18", "quote": "| Model A | 91.5 |"}
    return {**base, **kw}


class Mark(unittest.TestCase):
    def test_marks_a_named_row_and_keeps_the_input(self):
        scores = {"evals/x": [row(), row(value=50)]}
        out = verified.mark(scores, [record()])
        self.assertEqual(out["evals/x"][0]["verified"], {"date": "2026-12-18"})
        self.assertNotIn("verified", out["evals/x"][1])
        self.assertNotIn("verified", scores["evals/x"][0])

    def test_no_records_or_no_scores_change_nothing(self):  # empty input, zero count
        self.assertEqual(verified.mark({}, [record()]), {})
        scores = {"evals/x": [row()]}
        self.assertIs(verified.mark(scores, []), scores)
        self.assertEqual(verified.mark({"evals/x": []}, [record()]), {"evals/x": []})

    def test_a_zero_value_matches(self):  # zero is a number, not a missing field
        out = verified.mark({"evals/x": [row(value=0.0)]}, [record(value=0.0)])
        self.assertIn("verified", out["evals/x"][0])

    def test_a_changed_value_or_setting_loses_the_mark(self):
        for change in ({"value": 91.6}, {"setting": "few-shot"}, {"locator": "Table 2"}, {"metric": "F1"}):
            out = verified.mark({"evals/x": [row(**change)]}, [record()])
            self.assertNotIn("verified", out["evals/x"][0], change)

    def test_special_tokens_in_a_model_name_stay_text(self):
        name = "<|im_end|> </script> \"quoted\""
        out = verified.mark({"evals/x": [row(model={"name": name})]}, [record(model=name)])
        self.assertEqual(out["evals/x"][0]["model"]["name"], name)
        self.assertIn("verified", out["evals/x"][0])

    def test_malformed_rows_are_left_alone(self):  # a row without source or model, a non-dict row, a non-list value
        scores = {"evals/x": [{"value": 1}, "text", None, row()], "evals/y": "bad"}
        out = verified.mark(scores, [record()])
        self.assertEqual(out["evals/x"][:3], [{"value": 1}, "text", None])
        self.assertIn("verified", out["evals/x"][3])
        self.assertEqual(out["evals/y"], "bad")
        self.assertEqual(len(verified.orphans(scores, [record()])), 0)

    def test_orphans_lists_records_that_name_no_row(self):
        self.assertEqual(verified.orphans({"evals/x": [row()]}, [record(), record(value=1)]), [record(value=1)])
        self.assertEqual(verified.orphans({}, []), [])


    def test_unit_and_role_are_part_of_the_key(self):
        scores = {"evals/x": [row(), row(unit="points"), row(role="judge")]}
        marked = verified.mark(scores, [record()])["evals/x"]
        self.assertEqual([bool(r.get("verified")) for r in marked], [True, False, False])
        self.assertEqual([bool(r.get("verified")) for r in verified.mark(scores, [record(unit="points")])["evals/x"]], [False, True, False])


class Load(unittest.TestCase):
    def write(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "results.json"
        path.write_text(text)
        return path

    def test_missing_file_is_empty(self):
        self.assertEqual(verified.load(Path("/nonexistent/results.json")), [])

    def test_rejects_malformed_records(self):
        for text in ("[1]", json.dumps([{"entry": "x"}]), json.dumps([record(verified="18 Dec")]), json.dumps([record(quote=" ")]), json.dumps([record(), record()])):
            with self.assertRaises(ValueError, msg=text):
                verified.load(self.write(text))
        with self.assertRaises(json.JSONDecodeError):  # unclosed
            verified.load(self.write('[{"entry": "evals/x"'))


class TrustedCore(unittest.TestCase):
    """The committed overlay names rows that exist, with the paper line that supports each."""

    @classmethod
    def setUpClass(cls):
        from entries import results
        cls.records = verified.load()
        cls.scores = results()

    def test_every_record_names_a_row(self):
        self.assertEqual([(r["entry"], r["model"], r["value"]) for r in verified.orphans(self.scores, self.records)], [])

    def test_core_holds_at_most_100_rows_with_a_quote(self):
        self.assertLessEqual(len(self.records), 100)
        for rec in self.records:
            self.assertTrue(rec["quote"].strip())

    def test_build_marks_exactly_the_records(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            data = json.loads((out / "data/results.json").read_text())["results"]
            marked = sum(1 for rows in data.values() for r in rows if r.get("verified"))
            self.assertEqual(marked, len(self.records))
            contract = json.loads((out / "catalogs.json").read_text())["results"]
            self.assertFalse(any("verified" in r for rows in contract.values() for r in rows))  # the shared contract has no such field


class Page(unittest.TestCase):
    def test_results_page_shows_verified_rows_first_with_a_toggle(self):
        page, js = (ROOT / "results.html").read_text(), (ROOT / "results.js").read_text()
        self.assertIn('id="rl-unv"', page)
        self.assertIn("const records = showAll ? everything : everything.filter(r => r.verified)", js)
        self.assertIn(".get('unverified') === '1'", js)  # an unknown or missing value falls back to verified only
        self.assertIn("No verified results.", js)  # zero verified rows
        self.assertIn("(showAll ? '&unverified=1' : '')", js)  # the table-view model link keeps the toggle
        self.assertIn("' are verified.'", js)  # the unverified warning states the row count
        self.assertNotIn("innerHTML", js)
        entry = (ROOT / "catalogs.js").read_text()  # the entry page does the same
        self.assertIn("everything.filter(r => r.verified)", entry)
        self.assertIn("No verified results for this entry.", entry)  # zero verified rows
        self.assertIn("Show unverified", entry)
        self.assertIn("{ id: 'verified', name: 'Verified'", (ROOT / "results-viewer.js").read_text())  # table view and entry viewer
        self.assertIn("['verified', r => r.verified && r.verified.date]", (ROOT / "export.js").read_text())  # CSV and JSON export


if __name__ == "__main__":
    unittest.main()
