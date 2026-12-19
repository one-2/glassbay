"""GB 320. The flat results export: CSV, JSON and Parquet hold the same rows, and the results page states real counts."""
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import results_export as X

ROW = {"role": "eval", "model": {"name": "m1", "hf_id": "o/m1"}, "dataset": {"task_id": "T"}, "metric": "F1", "value": 0, "unit": "%", "n": 12, "spread": {"type": "ci95", "low": 1.5, "high": 2.5},
       "source": {"url": "https://arxiv.org/abs/1", "name": "P"}, "locator": "Table 2", "setting": "s", "verified": {"date": "2026-12-18"}}


def table(scores=None, names=None):
    return X.rows(scores if scores is not None else {"evals/a": [ROW]}, names or {"evals/a": "A"})


class Export(unittest.TestCase):
    def test_flat_row(self):
        row = table()[0]
        self.assertEqual((row["entry"], row["entry_name"], row["model"], row["model_hf_id"], row["dataset"], row["spread_low"], row["verified"]), ("evals/a", "A", "m1", "o/m1", "T", 1.5, "2026-12-18"))
        self.assertEqual(list(row), list(X.COLUMNS))
        self.assertEqual(row["value"], 0)  # a zero value stays 0

    def test_empty_input(self):
        for scores in ({}, {"evals/a": []}):
            t = table(scores)
            self.assertEqual(t, [])
            self.assertEqual(X.to_csv(t), ",".join(X.COLUMNS) + "\r\n")
            self.assertEqual(json.loads(X.to_json(t)), [])
            self.assertTrue(X.to_parquet(t).startswith(b"PAR1") and X.to_parquet(t).endswith(b"PAR1"))

    def test_malformed_rows_are_skipped_or_blank(self):
        t = table({"evals/a": [None, "x", {"metric": "M", "model": "text", "spread": 5, "source": None}], "evals/b": "not a list"})
        self.assertEqual(len(t), 1)
        self.assertEqual((t[0]["metric"], t[0]["model"], t[0]["spread_low"], t[0]["source_url"], t[0]["entry_name"]), ("M", None, None, None, "A"))

    def test_zero_verified_count_on_the_page(self):
        with tempfile.TemporaryDirectory() as d:
            t, folder = X.write(Path(d), {"evals/a": [{**ROW, "verified": None}]}, {"evals/a": "A"})
            text = X.fill("{{verified}}/{{unverified}}/{{rows}}/{{catalogues}}/{{no_spread}}/{{csv_kb}}", t, folder)
        self.assertEqual(text, "0/1/1/1 catalogue/0/1")

    def test_special_tokens_in_text(self):
        nasty = 'a,"b"\nc {{rows}} <|im_end|> </script> ü'
        t = table({"evals/a": [{**ROW, "setting": nasty, "model": {"name": nasty}}]})
        self.assertEqual(list(csv.DictReader(io.StringIO(X.to_csv(t), newline="")))[0]["setting"], nasty)
        self.assertEqual(json.loads(X.to_json(t))[0]["model"], nasty)
        self.assertIn(nasty.encode(), X.to_parquet(t))
        with tempfile.TemporaryDirectory() as d:
            _, folder = X.write(Path(d), {"evals/a": [ROW]}, {})
            self.assertEqual(X.fill("{{rows}} x", t, folder), "1 x")

    def test_csv_and_json_agree(self):
        t = table({"evals/a": [ROW, {**ROW, "value": 3.5, "n": None}]})
        from_csv = list(csv.DictReader(io.StringIO(X.to_csv(t), newline="")))
        from_json = json.loads(X.to_json(t))
        self.assertEqual(len(from_csv), len(from_json), 2)
        self.assertEqual([r["value"] for r in from_csv], ["0", "3.5"])
        self.assertEqual(from_json[1]["n"], None)

    def test_parquet_reads_back_when_pyarrow_is_present(self):
        try:
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("pyarrow is not installed")
        t = table({"evals/a": [ROW, {**ROW, "value": 3.5, "n": None, "setting": None}]})
        got = pq.read_table(io.BytesIO(X.to_parquet(t))).to_pylist()
        self.assertEqual([r["value"] for r in got], [0.0, 3.5])
        self.assertEqual([r["n"] for r in got], [12.0, None])
        self.assertEqual([r["setting"] for r in got], ["s", None])
        self.assertEqual(pq.read_table(io.BytesIO(X.to_parquet([]))).num_rows, 0)

    def test_build_writes_files_and_fills_page(self):
        import build
        entry = {"id": "a", "name": "A", "behavior": "b", "kind": "k", "tags": [], "details": None, "links": {}}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "data").mkdir()
            (out / "results.html").write_text("{{rows}} rows, {{csv_kb}} KB")
            build.write_data(out, {"evals": [entry]}, {"evals/a": [ROW]}, {"evals": {"emoji": "e", "title": "T"}})
            self.assertEqual((out / "results.html").read_text(), "1 rows, 1 KB")
            self.assertEqual(sorted(p.name for p in (out / "data" / "export").iterdir()), ["glassbay-results.csv", "glassbay-results.json", "glassbay-results.parquet"])


if __name__ == "__main__":
    unittest.main()
