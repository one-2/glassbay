"""GB 194. The results normaliser: metric merge, fraction to %, range flag, raw copy."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from results_norm import ALIASES, normalise, normalise_row


def row(metric="F1", value=0.5, unit="fraction", **more):
    return {"metric": metric, "value": value, "unit": unit, **more}


class Normalise(unittest.TestCase):
    def test_empty_and_zero_rows(self):
        self.assertEqual(normalise({}), {})
        self.assertEqual(normalise(None), {})
        self.assertEqual(normalise({"evals/a": []}), {"evals/a": []})

    def test_synonyms_merge_and_keep_raw(self):
        for name in ("F1 score", "f1-score", "  f1   SCORE "):
            out = normalise_row(row(name, 91.5, "%"))
            self.assertEqual((out["metric"], out["value"], out["unit"]), ("F1", 91.5, "%"), name)
            self.assertEqual(out["raw"], {"metric": name, "value": 91.5, "unit": "%"})
        self.assertEqual(normalise_row(row("FPR", 3, "%"))["metric"], "False positive rate")
        self.assertEqual(normalise_row(row("RMR@1.0", 3, "%"))["metric"], "Rule matching rate at 1.0")
        self.assertEqual(normalise_row(row("RDR", 3, "%"))["metric"], "Rule detection rate")

    def test_fraction_becomes_percent_without_float_noise(self):
        out = normalise_row(row("attack success rate", 0.967))
        self.assertEqual((out["metric"], out["value"], out["unit"]), ("Attack success rate", 96.7, "%"))
        self.assertEqual(out["raw"], {"metric": "attack success rate", "value": 0.967, "unit": "fraction"})
        self.assertEqual(normalise_row(row("accuracy", 0.57))["value"], 57)
        spread = normalise_row(row("F1", 0.5, spread={"type": "ci", "low": 0.41, "high": 0.59}))["spread"]
        self.assertEqual((spread["low"], spread["high"]), (41, 59))

    def test_unbounded_metrics_keep_their_unit(self):
        for metric, unit in (("Pearson correlation with accuracy", "fraction"), ("harm score", "fraction"), ("Cohen Kappa Score", "%"),
                             ("coercion treatment effect on approval", "effect (0 to 1 scale)"), ("mean score", "score"), ("over-refusal rate", "count")):
            r = row(metric, 0.5, unit)
            self.assertIs(normalise_row(r), r, metric)

    def test_out_of_range_percent_is_flagged_not_dropped(self):
        for value in (101, -0.1, 0.9 * 1000):
            out = normalise_row(row("accuracy", value, "%"))
            self.assertEqual(out["flag"], "out of range")
            self.assertEqual(out["value"], value)
        out = normalise_row(row("accuracy", 1.2))
        self.assertEqual((out["value"], out["flag"]), (120, "out of range"))
        self.assertNotIn("flag", normalise_row(row("accuracy", 100, "%")))
        self.assertNotIn("flag", normalise_row(row("accuracy", 0, "%")))
        self.assertNotIn("flag", normalise_row(row("Cohen Kappa Score", -50.9, "%")))

    def test_unchanged_row_is_the_same_object_with_no_raw(self):
        r = row("Accuracy", 50, "%")
        self.assertIs(normalise_row(r), r)

    def test_input_is_not_changed(self):
        scores = {"evals/a": [row("f1 score", 0.5), row("x", 1, "%")]}
        before = copy.deepcopy(scores)
        out = normalise(scores)
        self.assertEqual(scores, before)
        self.assertEqual(len(out["evals/a"]), 2)

    def test_malformed_rows_pass_through(self):
        odd = [None, 5, "x", [], {}, {"metric": None}, {"metric": 3, "unit": "fraction"}, {"metric": "F1"},
               {"metric": "F1", "unit": "fraction"}, row("F1", "0.5"), row("F1", None), row("F1", True), row("F1", float("nan"), "%")]
        for r in odd:
            out = normalise_row(r)
            if isinstance(r, dict) and r.get("metric") == "F1":
                self.assertEqual(out["unit"] if "unit" in r else None, r.get("unit"))
                self.assertEqual(out["metric"], "F1")
            else:
                self.assertIs(out, r)
        self.assertEqual(normalise({"k": "not a list"}), {"k": "not a list"})
        self.assertNotIn("flag", normalise_row(row("F1", float("nan"), "%")))

    def test_metric_without_unit_still_merges(self):
        out = normalise_row({"metric": "f1 score", "value": 3})
        self.assertEqual(out["metric"], "F1")
        self.assertEqual(out["raw"], {"metric": "f1 score", "value": 3, "unit": None})

    def test_odd_strings_are_kept_as_text(self):
        for metric in ("<|im_end|> F1", "F1 \u2028 \u00e9\u4e2d", "{{x}} accuracy", "<b>F1</b>"):
            out = normalise_row(row(metric, 0.5))
            self.assertEqual((out["metric"], out["unit"], out["value"]), (metric, "%", 50), metric)
            self.assertEqual(out["raw"]["metric"], metric)
        for metric in ("", "<|im_end|>", "F\u0130"):
            r = row(metric, 0.5)
            self.assertIs(normalise_row(r), r, metric)

    def test_aliases_are_folded_keys_with_display_names(self):
        for key, shown in ALIASES.items():
            self.assertEqual(key, " ".join(key.lower().split()))
            self.assertEqual(shown, shown[0].upper() + shown[1:])


class WriteData(unittest.TestCase):
    def test_results_json_is_normalised_and_entry_files_stay_raw(self):
        import json
        import tempfile
        import build
        entry = {"id": "a", "name": "A", "behavior": "b", "kind": "k", "tags": [], "details": None, "links": {}}
        scores = {"evals/a": [row("f1 score", 0.5)]}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "data").mkdir()
            build.write_data(out, {"evals": [entry]}, scores, {"evals": {"emoji": "e", "title": "T"}})
            shown = json.loads((out / "data" / "results.json").read_text())["results"]["evals/a"][0]
            raw = json.loads((out / "data" / "evals" / "a.json").read_text())["results"]["evals/a"][0]
        self.assertEqual((shown["metric"], shown["value"], shown["unit"]), ("F1", 50, "%"))
        self.assertEqual(raw, row("f1 score", 0.5))
        self.assertEqual(scores["evals/a"][0], row("f1 score", 0.5))


if __name__ == "__main__":
    unittest.main()
