"""GB 298: evaluations as a field, a demo. Every number comes from entries and verified results."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evals_field as ef  # noqa: E402


def ev(id, name="E", org=None, evaluator=None, published="2024-01-01", tags=(), kind="other"):
    return {"id": id, "name": name, "kind": kind, "tags": list(tags), "details": {}, "source": {"organisation": org, "evaluator": evaluator, "published": published}}


def card(id, reports=(), published="2024-06-10", tags=(), areas=(), org="Lab"):
    return {"id": id, "name": id, "tags": list(tags), "details": {"reports_evals": [{"id": r} for r in reports], "safety_areas": list(areas)}, "source": {"organisation": org, "published": published}}


def row(value, unit="%", verified=True, **extra):
    return {"role": "eval", "higher_is": "better", "value": value, "unit": unit, "model": {"name": "M"}, "date": "2024-07-01", **({"verified": {"date": "2026-01-01"}} if verified else {}), **extra}


class EvalsFieldTest(unittest.TestCase):
    def test_empty_input_and_zero_counts(self):
        body = ef.body({}, {})
        self.assertIn("Demo. 0 evaluations, 0 model cards and 0 verified result rows", body)
        self.assertIn("No model card of this site reports an evaluation", body)
        self.assertIn("0 of 0 evaluations have a verified result", body)
        self.assertNotIn("Risk areas that lab frameworks name", body)  # no framework tag: the section hides
        self.assertNotIn("<li>", body)
        self.assertEqual(ef.body({"evals": [], "modelcards": []}, None), body)

    def test_adoption_first_card_and_gap(self):
        shown = {"evals": [ev("a", "Alpha", published="2024-01-15")], "modelcards": [card("c1", ["a"], "2024-06-10"), card("c2", ["a"], "2024-03"), card("c3", [], "2025-01")]}
        intro, rows = ef.adoption(shown)
        self.assertIn("2 of 3", intro)
        self.assertIn("1 of 1 evaluations", intro)
        self.assertEqual(len(rows), 1)
        self.assertIn("first in", rows[0])
        self.assertIn("(2024-03)", rows[0])
        self.assertIn("2 cards", rows[0])
        self.assertIn("2 months after the paper", rows[0])

    def test_adoption_ignores_unknown_ids_and_malformed_reports(self):
        c = card("c1", ["missing", "a", "a"])
        c["details"]["reports_evals"] += [None, "x", {"section": "no id"}]
        bad = {"id": "c2", "name": "c2", "tags": None, "details": {"reports_evals": "oops"}, "source": None}
        _, rows = ef.adoption({"evals": [ev("a")], "modelcards": [c, bad]})
        self.assertEqual(len(rows), 1)
        self.assertIn("1 card", rows[0])

    def test_saturation_uses_verified_comparable_rows_only(self):
        shown = {"evals": [ev("a", "Alpha", published="2024-01-01"), ev("b", "Beta"), ev("c", "Gamma")]}
        scores = {"evals/a": [row(95.0), row(50.0, verified=False), row(99.0, verified=False)],
                  "evals/b": [row(12.0, higher_is="worse")],  # verified but not comparable
                  "evals/c": [row(0.99, unit="fraction", verified=False)]}  # not verified
        intro, rows = ef.saturation(shown, scores)
        self.assertIn("2 of 3 evaluations have a verified result", intro)
        self.assertIn("1 have a verified score", intro)
        self.assertEqual(len(rows), 1)
        self.assertIn("top verified score 95%", rows[0])
        self.assertIn("possibly saturated, first at 90% or more 6 months after the paper", rows[0])

    def test_saturation_malformed_rows(self):
        shown = {"evals": [ev("a", published=None)]}
        scores = {"evals/a": [None, "x", {"verified": True}, row(True), row("high"), row(float("nan")), row(0.5, unit="fraction")]}
        _, rows = ef.saturation(shown, scores)
        self.assertEqual(len(rows), 1)
        self.assertNotIn("possibly saturated", rows[0])
        self.assertEqual(ef.saturation(shown, {"evals/a": "oops"})[1], [])

    def test_publishers_counts_organisations_once_per_evaluation(self):
        evals = [ev("a", org="Stanford University; stanford university"), ev("b", org="Stanford University"), ev("c", org="Solo Lab"), ev("d", evaluator="developer"), ev("e", org=" ;; ")]
        intro, rows, orgrows = ef.publishers({"evals": evals})
        self.assertEqual(orgrows, ['Stanford University <span class="map-why">2 evaluations</span>'])
        self.assertIn("3 of 5 evaluations name an organisation, 2 organisations in all", intro)
        self.assertIn("the other 1 organisation publishes one each", intro)
        self.assertTrue(any("Run by the developer" in r and "1 evaluation<" in r for r in rows))
        self.assertTrue(any("Not tagged" in r and "4 evaluations" in r for r in rows))

    def test_frameworks_from_card_tags_and_area_words(self):
        shown = {"evals": [ev("a", tags=["Cybersecurity"]), ev("b", kind="jailbreak")],
                 "modelcards": [card("c1", tags=["preparedness framework"], areas=["cyber", "autonomy", "other"], org="OpenAI"), card("c2", tags=["x"], areas=["cyber"])]}
        (name, labs, cards, rows), = ef.frameworks(shown)
        self.assertEqual((name, labs, len(cards)), ("preparedness framework", ["OpenAI"], 1))
        self.assertEqual(len(rows), 2)  # "other" is not a risk area
        self.assertIn("no evaluation", rows[0])  # same card count: sorted by area key, autonomy first
        self.assertIn("Cyber", rows[1])
        self.assertIn("1 evaluation", rows[1])

    def test_special_tokens_in_model_text_are_escaped(self):
        bad = '<script>{{BODY}}<|im_end|><!--HEADER-->'
        shown = {"evals": [ev("a", bad, org=bad, published="2024-01")], "modelcards": [card("c1", ["a"], tags=["preparedness framework"], org=bad)]}
        body = ef.body(shown, {"evals/a": [row(95.0, model={"name": bad})]})
        for token in ("<script>", "<|im_end|>", "<!--HEADER-->"):
            self.assertNotIn(token, body)
        self.assertIn("&lt;script&gt;", body)
        # Unclosed or odd dates do not raise.
        self.assertEqual(ef.gap("2024-", "x"), "")
        self.assertEqual(ef.gap("2024-13-01", "2024-01"), "")
        self.assertEqual(ef.gap("2024-01-01", "2024-01-30"), "in the month of the paper")
        self.assertEqual(ef.gap("2024-02", "2024-01"), "1 month before the paper")


if __name__ == "__main__":
    unittest.main()
