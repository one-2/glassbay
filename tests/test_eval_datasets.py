"""GB 283: eval datasets and licences demo."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import eval_datasets as ed  # noqa: E402


def ev(id, name, url=None, lic="mit", text="", **extra):
    return {"id": id, "name": name, "license": lic, "behavior": text, "setup": None, "evidence": "", "limitation": "",
            "links": {"Dataset": url} if url else {}, **extra}


class EvalDatasetsTest(unittest.TestCase):
    def test_empty_and_zero(self):
        self.assertEqual(ed.datasets([]), [])
        self.assertIn("Demo. 0 of 0 evaluations link a dataset", ed.eval_datasets_body([]))
        body = ed.eval_datasets_body([ev("a", "AlphaBench")])  # an eval with no Dataset link: zero rows
        self.assertIn("0 of 1 evaluations", body)
        self.assertNotIn("<table", body)

    def test_licence_carried_and_upstream(self):
        up = ev("b", "BetaSet", "https://huggingface.co/datasets/o/beta", "odc-by")
        a = ev("a", "AlphaBench", "https://huggingface.co/datasets/o/alpha", "cc-by-4.0", "Machine translations of BetaSet.")
        rows = ed.datasets([a, up])
        self.assertEqual([r["url"] for r in rows], ["https://huggingface.co/datasets/o/alpha", "https://huggingface.co/datasets/o/beta"])
        self.assertEqual([o["id"] for o in rows[0]["built_on"]], ["b"])
        body = ed.eval_datasets_body([a, up])
        self.assertIn("BetaSet</a> (odc-by)", body)
        self.assertIn("2 of 2 evaluations", body)

    def test_unknown_other_and_shared_dataset(self):
        a = ev("a", "AlphaBench", "https://x.org/d", None)
        b = ev("b", "BetaSet", "https://x.org/d", "other", license_name="Custom terms")
        self.assertEqual(ed.licence(a), "Unknown")
        self.assertEqual(ed.licence(b), "Custom terms")
        self.assertEqual(len(ed.datasets([a, b])), 1)  # one row for a dataset that two evals link
        self.assertIn("1 of those give no licence", ed.eval_datasets_body([a, b]))

    def test_malformed_and_special_tokens(self):
        # Unclosed parenthesis and regex characters in names, an unclosed quote in a URL, markup and placeholders in model text.
        a = ev("a", 'C++ (Bench [v2', 'https://huggingface.co/datasets/o/"x<script>', "<|im_end|> {{BODY}}", "Based on C++ (Bench [v2 itself.")
        b = ev("b", "<script>Other*Bench", "https://huggingface.co/datasets/o/y", "mit", "Derived from <script>Other*Bench.")
        body = ed.eval_datasets_body([a, b])
        self.assertNotIn("<script>", body)
        self.assertNotIn('"x<', body)
        self.assertEqual(body.count("<tr>"), body.count("</tr>"))
        self.assertEqual(ed.upstream(a, [a, b]), [])  # no self link


    def test_name_breaks_at_separators(self):
        """GB 333: a dataset name gets a break opportunity after each separator, none inside a word. Special tokens stay escaped."""
        body = ed.eval_datasets_body([ev("a", "A", "https://huggingface.co/datasets/Org-X/data_set.v2")])
        self.assertIn(">Org-<wbr>X/<wbr>data_<wbr>set.<wbr>v2</a>", body)
        odd = ed.eval_datasets_body([ev("a", "A", "https://huggingface.co/datasets/o/<b>&-")])
        self.assertNotIn("<b>", odd)
        self.assertIn("&lt;b&gt;&amp;-</a>", odd)  # a trailing separator gets no break

    def test_name_breaks_at_separators(self):
        """GB 333: a dataset name gets a break opportunity after each separator, none inside a word. Special tokens stay escaped."""
        body = ed.eval_datasets_body([ev("a", "A", "https://huggingface.co/datasets/Org-X/data_set.v2")])
        self.assertIn(">Org-<wbr>X/<wbr>data_<wbr>set.<wbr>v2</a>", body)
        odd = ed.eval_datasets_body([ev("a", "A", "https://huggingface.co/datasets/o/<b>&-")])
        self.assertNotIn("<b>", odd)
        self.assertIn("&lt;b&gt;&amp;-</a>", odd)  # a trailing separator gets no break

if __name__ == "__main__":
    unittest.main()
