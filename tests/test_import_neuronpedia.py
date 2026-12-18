"""GB 251. The Neuronpedia importer reads a saved home page, drops duplicates and writes interp candidates."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import import_neuronpedia as N

SET = {"name": "res", "visibility": "PUBLIC", "releaseName": "rel-a", "description": "Residual <|im_end|> </script> {{x}}", "type": "Residual Stream",
       "creatorName": "Ann", "urls": ["https://huggingface.co/ann/saes"]}
MODELS = {"m1": {"sourceSets": [SET, {**SET, "visibility": "UNLISTED", "releaseName": "hidden"}]}, "m2": {"sourceSets": [{**SET, "name": "r2"}]}}


def page(models):
    data = json.dumps("x:" + '"initialModels":' + json.dumps(models) + ",")
    return f'<script>self.__next_f.push([1,{data}])</script>'


class Importer(unittest.TestCase):
    def test_page_with_no_data_is_an_error_and_empty_models_give_nothing(self):
        with self.assertRaises(ValueError):
            N.page_models("<html></html>")
        self.assertEqual(N.releases({}), {})
        self.assertEqual(N.releases(None), {})
        self.assertEqual(N.releases({"m": {"sourceSets": []}}), {})

    def test_unclosed_page_data_is_an_error(self):
        with self.assertRaises(ValueError):
            N.page_models(page(MODELS).replace("}]}}", "")[:-14])

    def test_only_public_sets_group_by_release(self):
        found = N.releases(N.page_models(page(MODELS)))
        self.assertEqual(list(found), ["rel-a"])
        self.assertEqual(len(found["rel-a"]), 2)

    def test_special_tokens_in_model_text_stay_text(self):
        (c, *_), = [x for x in N.build(MODELS, "2026-12-18") if x["id"] == "rel-a-neuronpedia"],
        self.assertIn("<|im_end|> </script> {{x}}", c["behavior"])
        self.assertEqual(c["links"]["Hugging Face"], "https://huggingface.co/ann/saes")
        self.assertEqual(c["tier"], "candidate")

    def test_a_related_url_is_a_duplicate_and_a_new_one_is_added(self):
        cands = N.build(MODELS, "2026-12-18")
        taken = {N.url_key("https://huggingface.co/ann/saes/")}
        new, dup = N.split(cands, taken, set())
        self.assertNotIn("rel-a-neuronpedia", [c["id"] for c in new])
        self.assertIn("rel-a-neuronpedia", [c["id"] for c in dup])
        self.assertEqual(len(new) + len(dup), len(cands))

    def test_a_bare_site_or_organisation_page_is_no_parent(self):
        self.assertFalse(N.related("https://neuronpedia.org", "https://neuronpedia.org/x"))
        self.assertFalse(N.related("https://huggingface.co/org", "https://huggingface.co/org/repo"))
        self.assertTrue(N.related("https://huggingface.co/org/repo", "https://huggingface.co/org/repo/tree/main"))

    def test_a_listed_source_comes_first_and_a_release_with_none_says_so(self):
        rel = {"rel-a": {"urls": ["https://arxiv.org/abs/2601.00001"], "descriptionShort": "Title"}}
        by_id = {c["id"]: c for c in N.build({"m": {"sourceSets": [{**SET, "urls": []}]}}, "2026-12-18", rel)}
        self.assertIn("Paper", by_id["rel-a-neuronpedia"]["links"])
        bare = {c["id"]: c for c in N.build({"m": {"sourceSets": [{**SET, "urls": []}]}}, "2026-12-18")}
        self.assertIn("lists no paper", bare["rel-a-neuronpedia"]["limitation"])

    def test_zero_new_when_every_id_is_taken(self):
        cands = N.build({}, "2026-12-18")  # tools and platform only
        new, dup = N.split(cands, set(), {c["id"] for c in cands})
        self.assertEqual((len(new), len(dup)), (0, len(cands)))

    def test_same_as_targets_exist_in_the_repo(self):
        ids = {p.stem for p in (N.ROOT / "catalogs").glob("interp/*.json")} | {p.stem for p in (N.ROOT / "catalogs/_candidates/interp").glob("*.json")}
        self.assertEqual({v for v in N.SAME_AS.values()} - ids, set())


if __name__ == "__main__":
    unittest.main()
