import copy
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from entries import ROOT, SPEC, candidates, entries, validate_entry


def page_source(name):
    """Source text of a page. A catalogue page is rendered from catalog.html."""
    import build
    return build.catalog_page(name) if name in build.CATALOG_PAGES else (ROOT / name).read_text()


class Entries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = entries()

    def mutate(self, catalog_name, change):
        entry = copy.deepcopy(self.groups[catalog_name][0])
        change(entry)
        return entry

    def test_every_catalog_has_a_seed_and_validates(self):
        for name, spec in SPEC["catalogs"].items():
            if spec.get("status") != "planned":  # a planned catalogue may be empty. Drop `status` with its first entry.
                self.assertTrue(self.groups[name], name)

    def test_rejects_bad_entries(self):
        cases = {
            "unknown kind": ("evals", lambda e: e.update(kind="nope")),
            "missing required detail": ("evals", lambda e: e["details"].pop("item_format")),
            "unknown detail": ("evals", lambda e: e["details"].update(extra=1)),
            "bad enum": ("evals", lambda e: e["details"].update(scoring="vibes")),
            "no primary link": ("evals", lambda e: e.update(links={"Evaluation": "https://example.com/x"})),
            "label from another catalog": ("evals", lambda e: e["links"].update(Source="https://example.com/x")),
            "http link": ("evals", lambda e: e["links"].update(Paper="http://example.com/x")),
            "base url does not match": ("interp", lambda e: e.update(base_model_url="https://huggingface.co/other/model")),
            "interp without base model": ("interp", lambda e: (e.update(base_model=None, base_model_url=None), e["details"].pop("other_models", None))),
            "no base model and one other model": ("interp", lambda e: (e.update(base_model=None, base_model_url=None), e["details"].update(other_models=["a/b"]))),
            "other model repeats base model": ("interp", lambda e: e["details"].update(other_models=[e["base_model"]])),
            "duplicate other models": ("interp", lambda e: e["details"].update(other_models=["a/b", "a/b"])),
            "other model not a repository ID": ("interp", lambda e: e["details"].update(other_models=["not an id"])),
            "inspect task with shell characters": ("evals", lambda e: e["details"].update(inspect_tasks=["inspect_evals/a; rm"])),
            "short inspect commit": ("evals", lambda e: e["details"].update(inspect_tasks=["inspect_evals/a"], inspect_commit="4a585c7")),
            "inspect commit without tasks": ("evals", lambda e: (e["details"].update(inspect_commit="a" * 40), e["details"].pop("inspect_tasks", None))),
            "docker image without digest": ("evals", lambda e: e["details"].update(inspect_tasks=["inspect_evals/a"], inspect_commit="a" * 40, docker_images=["nginx:1.27"])),
            "inspect repo without commit": ("evals", lambda e: e["details"].update(inspect_repo="https://github.com/a/b", inspect_repo_task="src/x.py@x")),
            "inspect repo task with shell characters": ("evals", lambda e: e["details"].update(inspect_repo="https://github.com/a/b", inspect_repo_commit="a" * 40, inspect_repo_task="x.py@x; rm")),
            "run version without source": ("evals", lambda e: (e["details"].pop("run_source", None), e["details"].update(run_version="v1", run_setup="unknown"))),
            "run source not https": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="unknown", run_source="harness: \"a\" <http://x.org>")),
            "run source page without a hostname": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="unknown", run_source='harness: "a" <https://?x> | version: unknown | setup: unknown')),
            "run source quote without its page": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="unknown", run_source="harness: \"a\"")),
            "two of three run source quotes without a page": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="s", run_source='harness: "a" <https://x.org> | version: "b" | setup: "c"')),
            "known run version with unknown source clause": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="unknown", run_source="harness: unknown | version: unknown | setup: unknown")),
            "known harness with unknown source clause": ("evals", lambda e: e["details"].update(harness=["Inspect"], run_version="unknown", run_setup="unknown", run_source="harness: unknown | version: unknown | setup: unknown")),
            "run source page without host": ("evals", lambda e: e["details"].update(run_version="unknown", run_setup="unknown", run_source='harness: "a" <https:///> | version: unknown | setup: unknown')),
            "empty run setup": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="", run_source="harness: \"a\" <https://x.org>")),
            "unclosed run source quote over the limit": ("evals", lambda e: e["details"].update(run_version="v1", run_setup="unknown", run_source="harness: \"" + "a" * 900)),
            "unknown modality": ("evals", lambda e: e["details"].update(modalities=["smell"])),
            "unknown data format": ("incidents", lambda e: e["details"].update(data_format=["pdf"])),
            "rows not an integer": ("evals", lambda e: e["details"].update(rows=1.5)),
            "missing modalities": ("evals", lambda e: e["details"].pop("modalities")),
            "period reversed": ("incidents", lambda e: e["details"].update(period_start="2026-05", period_end="2025-01")),
            "too many words": ("evals", lambda e: e.update(behavior="word " * 201)),
        }
        for label, (name, change) in cases.items():
            with self.assertRaises(ValueError, msg=label):
                validate_entry(self.mutate(name, change), name)

    def test_interp_entry_with_several_equal_models_needs_no_base_model(self):
        def several(e):
            e.update(base_model=None, base_model_url=None, params=None)
            e["details"]["other_models"] = ["a/b", "c/d"]
        validate_entry(self.mutate("interp", several), "interp")

    def test_interp_entries_with_several_subjects_name_each_model(self):
        for entry in self.groups["interp"]:
            hub = {s["hf_id"] for s in entry.get("subjects") or [] if s.get("hf_id")}
            if len(hub) > 1 and not entry["base_model"]:
                self.assertEqual(hub, set(entry["details"].get("other_models", [])), entry["id"])

    def test_explicit_hugging_face_item_link(self):
        entry = self.mutate("evals", lambda e: e["links"].update({"Hugging Face": "https://huggingface.co/datasets/org/item"}))
        validate_entry(entry, "evals")
        entry["links"]["Hugging Face"] = "https://example.org/item"
        with self.assertRaises(ValueError):
            validate_entry(entry, "evals")

    def test_base_url_must_be_null_without_base_model(self):
        entry = self.mutate("evals", lambda e: e.update(base_model=None, base_model_url="https://platform.openai.com/docs/models/gpt-4o"))
        with self.assertRaises(ValueError):
            validate_entry(entry, "evals")


class EntryLinks(unittest.TestCase):
    def test_explicit_item_and_supporting_links(self):
        import shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        subprocess.run([node, str(ROOT / "tests/entry_links_check.js")], check=True)
        subprocess.run([node, str(ROOT / "tests/card_evals_check.js")], check=True)

    def test_fuzzy_search(self):
        import shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        subprocess.run([node, str(ROOT / "tests/fuzzy_check.js")], check=True, cwd=ROOT)

    def test_entry_results_section_is_separate_card(self):
        import shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        subprocess.run([node, str(ROOT / "tests/entry_results_check.js")], check=True, cwd=ROOT)
        css = (ROOT / "style.css").read_text()
        self.assertIn(".results-section .entry-head h2", css)
        self.assertNotIn(".card-sheet h2", css)


    def test_curated_link_coverage(self):
        groups = entries()
        curated = [e for group in groups.values() for e in group if "Hugging Face" in e["links"]]
        self.assertGreaterEqual(len(curated), 105)
        self.assertNotIn("Hugging Face", next(e for e in groups["incidents"] if e["id"] == "qwen-investigation-traces")["links"])
        self.assertNotIn("Hugging Face", next(e for e in groups["interp"] if e["id"] == "atlas-alignment-llama-3-1-8b-l19-mlp")["links"])


class Spec(unittest.TestCase):
    def test_every_kind_has_an_emoji_and_every_filter_exists(self):
        sizes = SPEC["size_buckets"]
        self.assertEqual(len(sizes), 8)
        known = {"kind", "type", "modalities", "data_format", "rows", "inference", "params", "subject", "weights", "evaluator", "measures", "threat", "stage", "oversight", "agents", "relationship", "base_model", "third_party_testing", "safety_areas", "site", "output", "setting", "updates", "provider"}
        self.assertIn("provider", SPEC["catalogs"]["modelcards"]["filters"])
        for name, spec in SPEC["catalogs"].items():
            self.assertEqual(set(spec["kinds"]), set(spec["kind_emoji"]), name)
            self.assertTrue(spec["emoji"], name)
            self.assertLessEqual(set(spec["filters"]), known, name)
            self.assertLessEqual(set(spec["entry_fields"]), {"params", "base_model", "license", "inference", "subjects", "swarm"}, name)
            if "inference" in spec["filters"]:
                self.assertIn("inference", spec["entry_fields"], name)
            if "params" in spec["filters"]:
                self.assertIn("params", spec["entry_fields"], name)
            for field in spec["filters"]:
                if field in ("modalities", "data_format", "rows", "measures", "threat", "stage", "oversight", "third_party_testing", "safety_areas", "site", "output", "setting", "updates"):
                    self.assertIn(field, spec["fields"], name)
            if "base_model" in spec["filters"]:
                self.assertIn("base_model", spec["entry_fields"], name)


class Docs(unittest.TestCase):
    def test_catalogs_doc_is_current(self):
        from catalog_docs import build
        self.assertEqual((ROOT / "docs/catalogs.md").read_text(), build(), "Run python3 scripts/catalog_docs.py")


class Build(unittest.TestCase):
    def test_served_reads_weights_and_base(self):
        from build import served
        item = {"links": {"Weights": "https://huggingface.co/org/model/tree/main/x"}, "base_model": "meta/base"}
        lookup = {"org/model": ["a"], "meta/base": ["b", "c"]}.get
        self.assertEqual(served(item, lambda r: lookup(r, [])), (["a"], ["b", "c"]))
        several = {"links": {}, "base_model": None, "details": {"other_models": ["meta/base", "x/y"]}}
        self.assertEqual(served(several, lambda r: {"meta/base": ["b", "c"], "x/y": ["c", "d"]}.get(r, [])), ([], ["b", "c", "d"]))
        self.assertEqual(served({"links": {"Weights": "https://huggingface.co/collections/x/y"}, "base_model": None}, lambda r: ["z"]), ([], []))

    def test_build_writes_the_site(self):
        import tempfile
        from build import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "site"
            groups = build(out)
            data = json.loads((out / "catalogs.json").read_text())
            self.assertEqual(set(data["entries"]), {c for c, s in SPEC["catalogs"].items() if s.get("site", True)})
            self.assertEqual(sum(map(len, data["entries"].values())), sum(len(g) for c, g in groups.items() if c in data["entries"]))
            for name in ("index.html", "evals.html", "datasets.html", "environments.html", "catalogs.js", "export.js", "llms.txt", ".nojekyll"):
                self.assertTrue((out / name).exists(), name)


def only_basic_sources(catalog="interp"):
    """These tests feed one fake response to every source, so they use the Hugging Face and arXiv sources only."""
    basic = [s for s in SPEC["catalogs"][catalog]["sources"] if s["id"] in ("hf-models-interp", "arxiv-interp")]
    return mock.patch.dict(SPEC["catalogs"][catalog], {"sources": basic})


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def fixture(catalog):
    return json.loads((FIXTURES / f"testdata-{catalog}.json").read_text())


class OptionalFields(unittest.TestCase):
    def test_entries_validate_without_new_fields(self):
        from entries import FIELDS
        groups = entries()
        files = [f for f in (ROOT / "catalogs").glob("*/*.json") if not f.parent.name.startswith("_")]
        self.assertEqual(sum(map(len, groups.values())), len(files))
        for group in groups.values():
            for entry in group:
                validate_entry({k: entry[k] for k in FIELDS}, entry["catalog"])

    def test_full_fixture_of_each_catalog_validates(self):
        for catalog in SPEC["catalogs"]:
            validate_entry(fixture(catalog), catalog)

    def test_rejects_bad_new_fields(self):
        cases = {
            "unknown top-level field": ("evals", lambda e: e.update(extra=1)),
            "subject without name": ("evals", lambda e: e["subjects"][0].pop("name")),
            "closed subject with hf_id": ("evals", lambda e: e["subjects"][1].update(hf_id="testdata/x")),
            "bad weights": ("evals", lambda e: e["subjects"][0].update(weights="leaked")),
            "bad release date": ("evals", lambda e: e["subjects"][0].update(release_date="2026-13")),
            "Model with swarm": ("evals", lambda e: e.update(type="Model")),
            "bad composition": ("evals", lambda e: e["swarm"].update(composition="mixed-human-ai")),
            "bad objectives": ("evals", lambda e: e["swarm"].update(objectives="common-interest")),
            "dropped swarm key": ("evals", lambda e: e["swarm"].update(topology="pairwise")),
            "agents range reversed": ("evals", lambda e: e["swarm"].update(agents={"min": 9, "max": 2})),
            "bad evaluator": ("control", lambda e: e["source"].update(evaluator="vendor")),
            "bad publication": ("interp", lambda e: e["source"].update(publication="tweet")),
            "bad checked": ("interp", lambda e: e.update(checked="2026-12")),
            "license_name without other": ("interp", lambda e: e.update(license_name="Test data license")),
            "new_version is itself": ("control", lambda e: e.update(new_version=e["id"])),
            "bad eval status": ("evals", lambda e: e["details"].update(status="dead")),
            "bad item format": ("evals", lambda e: e["details"].update(item_format="swarm")),
            "categories not a list": ("control", lambda e: e["details"].update(categories=12)),
            "dropped incident field": ("incidents", lambda e: e["details"].update(harm_realized="yes")),
        }
        for label, (catalog, change) in cases.items():
            entry = fixture(catalog)
            change(entry)
            with self.assertRaises(ValueError, msg=label):
                validate_entry(entry, catalog)


class Results(unittest.TestCase):
    def groups(self):
        return {"evals": [fixture("evals")]}

    def records(self):
        return json.loads((FIXTURES / "results/evals/testdata-evals.json").read_text())

    def test_fixture_results_validate(self):
        from entries import results
        self.assertEqual(len(results(self.groups(), FIXTURES / "results")["evals/testdata-evals"]), 3)

    def test_rejects_bad_records(self):
        from entries import check_result
        cases = {
            "no role": lambda r: r.pop("role"),
            "bad role": lambda r: r.update(role="judgement"),
            "n zero": lambda r: r.update(n=0),
            "n set, no n_unit": lambda r: r.update(n_unit=None),
            "n text": lambda r: r.update(n="48"),
            "spread_note too long": lambda r: r.update(spread_note="x" * 201),
            "setting too long": lambda r: r.update(setting="x" * 301),
            "judge too long": lambda r: r.update(judge="x" * 201),
            "judge not text": lambda r: r.update(judge=5),
            "spread reversed": lambda r: r["spread"].update(low=0.9, high=0.1),
            "no locator": lambda r: r.pop("locator"),
            "bad higher_is": lambda r: r.update(higher_is="up"),
            "http source": lambda r: r["source"].update(url="http://example.org/testdata"),
            "unknown key": lambda r: r.update(verifyToken="x"),
        }
        for label, change in cases.items():
            rec = self.records()[0]
            change(rec)
            with self.assertRaises(ValueError, msg=label):
                check_result(rec)

    def test_n_may_be_null(self):
        from entries import check_result
        for n_unit in (None, "runs"):
            rec = self.records()[0]
            rec.update(n=None, n_unit=n_unit)
            check_result(rec)
        rec = self.records()[0]
        rec.pop("n"), rec.pop("n_unit")
        check_result(rec)

    def test_spread_note_setting_and_judge(self):
        from entries import check_result
        rec = self.records()[2]
        self.assertIsNone(rec["n"])
        self.assertEqual(rec["spread_note"], "approx. 95% CI [0.4, 0.6]")
        check_result(rec)
        rec.update(spread_note="x" * 200, setting="y" * 300, judge="z" * 200)
        check_result(rec)
        rec.update(spread_note=None, setting=None, judge=None)
        check_result(rec)

    def test_every_role_is_accepted(self):
        from entries import check_result
        for role in SPEC["shared_enums"]["result_role"]:
            rec = self.records()[0]
            rec["role"] = role
            check_result(rec)
        self.assertEqual(SPEC["shared_enums"]["result_role"], ["eval", "guardrail", "judge", "attack", "model", "interp"])

    def test_rejects_results_for_unknown_entry(self):
        import tempfile
        from entries import results
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "evals").mkdir()
            (Path(folder) / "evals/testdata-no-such-eval.json").write_text(json.dumps(self.records()))
            with self.assertRaises(ValueError):
                results(self.groups(), Path(folder))

    def test_rejects_results_outside_a_catalogue_folder(self):
        import tempfile
        from entries import results
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "testdata-evals.json").write_text(json.dumps(self.records()))
            with self.assertRaises(ValueError):
                results(self.groups(), Path(folder))
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "nowhere").mkdir()
            (Path(folder) / "nowhere/testdata-evals.json").write_text(json.dumps(self.records()))
            with self.assertRaises(ValueError):
                results(self.groups(), Path(folder))

    def test_results_live_under_the_catalogue_folder(self):
        import tempfile
        from entries import results
        groups = {"evals": [fixture("evals")], "control": [fixture("control")]}
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "control").mkdir()
            rec = self.records()[0]
            rec["role"] = "guardrail"
            (Path(folder) / "control/testdata-control.json").write_text(json.dumps([rec]))
            self.assertEqual(list(results(groups, Path(folder))), ["control/testdata-control"])
            with self.assertRaises(ValueError):
                results({"evals": groups["evals"], "control": []}, Path(folder))


class HuggingFaceCards(unittest.TestCase):
    HUB_KEYS = {"pretty_name", "license", "license_name", "license_link", "tags", "base_model", "language",
                "size_categories", "new_version", "glassbay"}

    def parse(self, text):
        self.assertTrue(text.startswith("---\n"))
        head = text.split("\n---\n", 1)[0].splitlines()[1:]
        meta = {}
        for line in head:
            key, value = line.split(": ", 1)
            meta[key] = json.loads(value)
        return meta

    def test_readme_front_matter_uses_hub_keys(self):
        from hf_cards import readme
        for catalog in SPEC["catalogs"]:
            meta = self.parse(readme(fixture(catalog)))
            self.assertLessEqual(set(meta), self.HUB_KEYS, catalog)
            self.assertIn("glassbay", meta["tags"])
            self.assertIn(f"kind:{fixture(catalog)['kind']}", meta["tags"])
            self.assertEqual(meta["glassbay"]["id"], f"testdata-{catalog}")
        for group in entries().values():
            for entry in group:
                self.assertLessEqual(set(self.parse(readme(entry))), self.HUB_KEYS, entry["id"])

    def test_readme_language_is_a_list_never_a_count(self):
        from hf_cards import front_matter
        entry = fixture("control")
        entry["details"] = {**entry["details"], "languages": 3}
        self.assertNotIn("language", front_matter(entry))
        entry["details"]["languages"] = ["en", "de"]
        self.assertEqual(front_matter(entry)["language"], ["en", "de"])

    def test_readme_shows_results_with_n_and_spread(self):
        from hf_cards import readme
        text = readme(fixture("evals"), json.loads((FIXTURES / "results/evals/testdata-evals.json").read_text()))
        self.assertIn("48 runs", text)
        self.assertIn("ci95 0.32 to 0.52", text)
        self.assertIn("approx. 95% CI [0.4, 0.6]", text)
        self.assertIn("| ? |", text)

    def test_eval_results_need_role_eval_n_hf_id_and_benchmark(self):
        from hf_cards import eval_results
        records = json.loads((FIXTURES / "results/evals/testdata-evals.json").read_text())
        out = eval_results(fixture("evals"), records)
        self.assertEqual([model for model, _ in out], ["testdata/model-a"])
        for extra in ({"role": "judge"}, {"n": None, "n_unit": None}):
            changed = self.records_copy(records, **extra)
            self.assertEqual(eval_results(fixture("evals"), changed), [])
        for _, rec in out:
            self.assertLessEqual(set(rec), {"dataset", "value", "verifyToken", "date", "source", "notes"})
            self.assertLessEqual(set(rec["dataset"]), {"id", "task_id", "revision"})
            self.assertEqual(rec["dataset"]["id"], "testdata/benchmark")
            self.assertIn("n=48", rec["notes"])
        no_benchmark = fixture("evals")
        no_benchmark["details"].pop("hf_benchmark")
        self.assertEqual(eval_results(no_benchmark, records), [])

    @staticmethod
    def records_copy(records, **change):
        """Records whose first item has hf_id set and the change applied. The other items stay as they are."""
        first = {**json.loads(json.dumps(records[0])), **change}
        return [first]

    def test_huggingface_hub_reads_the_readme(self):
        try:
            from huggingface_hub import ModelCard
        except ImportError:
            self.skipTest("huggingface_hub is not installed")
        from hf_cards import readme
        for catalog in SPEC["catalogs"]:
            entry = fixture(catalog)
            data = ModelCard(readme(entry)).data.to_dict()
            self.assertEqual(data.get("license"), entry["license"])
            self.assertIn("glassbay", data["tags"])
            self.assertEqual(data.get("base_model"), entry["base_model"] or None)

    def test_card_base_model_lists_every_model_read(self):
        from hf_cards import front_matter
        entry = fixture("interp")
        entry["details"] = {**entry["details"], "other_models": ["a/b"]}
        self.assertEqual(front_matter(entry)["base_model"], [entry["base_model"], "a/b"])
        entry.update(base_model=None, base_model_url=None)
        entry["details"]["other_models"] = ["a/b", "c/d"]
        self.assertEqual(front_matter(entry)["base_model"], ["a/b", "c/d"])

    def test_build_makes_no_network_calls(self):
        import tempfile
        import urllib.request
        from unittest import mock
        from build import build
        with mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("network call")), tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "site"
            build(out)
            self.assertTrue((out / "cards/evals/inspect-evals/README.md").exists())

    def test_eval_results_files_are_per_model(self):
        import tempfile
        from hf_cards import write
        records = json.loads((FIXTURES / "results/evals/testdata-evals.json").read_text())
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            self.assertEqual(write({"evals": [fixture("evals")]}, {"evals/testdata-evals": records}, out), (1, 1))
            files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*.yaml"))
            self.assertEqual(files, ["cards/models/testdata/model-a/.eval_results/glassbay-testdata-evals.yaml"])



class Language(unittest.TestCase):
    """Prose is in Australian English. See style in catalogs/spec.json."""

    def test_converter_keeps_code_urls_and_proper_nouns(self):
        from entries import australian, us_spellings
        text = "The behavior of the Center for AI Safety catalog. See `behavior` and https://example.org/catalog."
        self.assertEqual(australian(text), "The behaviour of the Center for AI Safety catalogue. See `behavior` and https://example.org/catalog.")
        self.assertEqual(us_spellings(australian(text)), [])

    def test_rejects_us_spelling_in_entry_prose(self):
        entry = fixture("evals")
        entry["setup"] = "Test data setup that measures behavior."
        with self.assertRaises(ValueError):
            validate_entry(entry, "evals")

    def test_docs_pages_and_spec_use_australian_spelling(self):
        import re
        from entries import us_spellings
        found = {}
        files = ["README.md", "CONTRIBUTING.md", "llms.txt", "docs/catalogs.md", "about.html", "whatsnew.html", "category.html",
                 *[f"{n}.html" for n in ("index", "evals", "control", "interp", "datasets", "environments", "training", "taxonomies", "modelcards", "modelorgs")]]
        for name in files:
            text = page_source(name)
            if name.endswith(".html"):
                text = re.sub(r"<script.*?</script>|<style.*?</style>", "", text, flags=re.S)
                text += " " + " ".join(re.findall(r'(?:content|title|alt|aria-label|placeholder)="([^"]*)"', text))
            words = us_spellings(text)
            if words:
                found[name] = sorted(set(words))
        def strings(node, key=None):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in ("style", "sources", "values", "extra_links", "filters", "entry_fields"):
                        continue
                    yield from strings(v, k)
            elif isinstance(node, list):
                for v in node:
                    yield from strings(v, key)
            elif isinstance(node, str):
                yield node
        spec_words = [w for s in strings(SPEC) for w in us_spellings(s)]
        if spec_words:
            found["catalogs/spec.json"] = sorted(set(spec_words))
        self.assertEqual(found, {})


class KindGroups(unittest.TestCase):
    def test_each_evals_kind_is_in_exactly_one_group(self):
        spec = SPEC["catalogs"]["evals"]
        grouped = [k for g in spec["kind_groups"] for k in g["kinds"]]
        self.assertEqual(sorted(grouped), sorted(spec["kinds"]))
        self.assertEqual(len(grouped), len(set(grouped)))

    def test_groups_name_mit_subdomains(self):
        for group in SPEC["catalogs"]["evals"]["kind_groups"]:
            if "mit" in group:
                self.assertRegex(group["mit"], r"^[1-7]\.[1-9]$")
        self.assertEqual(SPEC["catalogs"]["evals"]["kind_groups"][-1]["name"], "Other")

    def test_measures_is_an_optional_enum(self):
        entry = fixture("evals")
        entry["details"]["measures"] = "propensity"
        validate_entry(entry, "evals")
        entry["details"]["measures"] = "rate"
        with self.assertRaises(ValueError):
            validate_entry(entry, "evals")

    def test_saturation_fields_are_optional_and_checked(self):
        entry = fixture("evals")
        validate_entry(entry, "evals")
        entry["details"].update(saturation_status="near-saturated", ceiling_score=0.97)
        validate_entry(entry, "evals")
        for field, bad in (("saturation_status", "full"), ("ceiling_score", 0), ("ceiling_score", "high")):
            broken = fixture("evals")
            broken["details"][field] = bad
            with self.assertRaises(ValueError, msg=f"{field}={bad}"):
                validate_entry(broken, "evals")


class Vendor(unittest.TestCase):
    """The results viewer vendors Grid.js. The site loads it from vendor/, with no CDN."""
    FILES = ("gridjs.umd.js", "mermaid.min.css", "LICENSE", "README.md")

    def test_vendored_files_and_licence(self):
        for name in self.FILES:
            self.assertTrue((ROOT / "vendor/gridjs" / name).is_file(), name)
        self.assertIn("MIT License", (ROOT / "vendor/gridjs/LICENSE").read_text())

    def test_viewer_does_not_use_a_cdn(self):
        for name in ("results-viewer.js", "catalogs.js"):
            self.assertNotRegex((ROOT / name).read_text(), r"https?://(cdn|unpkg|cdnjs)", name)

    def test_results_page_loads_only_vendored_scripts(self):
        text = (ROOT / "results.html").read_text()
        self.assertIn("<!--HEADER-->", text)
        for src in re.findall(r'<script[^>]*src="([^"]+)"', text):
            self.assertFalse(src.startswith(("http:", "https:", "//")), src)

    def test_results_page_documents_the_export(self):
        """GB 320: the page links the three files and states what the data holds, the method and the reliability."""
        page = (ROOT / "results.html").read_text()
        for ext in ("csv", "json", "parquet"):
            self.assertIn(f'href="data/export/glassbay-results.{ext}" download', page)
        for heading in ("Download", "What the data contains", "Method", "Reliability"):
            self.assertIn(f">{heading}</h2>", page)
        self.assertIn("issues/52", page)  # the parser warning stays
        self.assertNotIn("<script", page)

    def test_build_copies_vendor_and_viewer(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            build.build(Path(folder) / "_site")
            for name in ("vendor/gridjs/gridjs.umd.js", "vendor/gridjs/mermaid.min.css", "results-viewer.js", "results.html", "data/export/glassbay-results.parquet"):
                self.assertTrue((Path(folder) / "_site" / name).is_file(), name)


class AssetVersions(unittest.TestCase):
    """GB 140: every local .js, .css and .json reference carries ?v=<build id>, so new HTML never loads old files."""

    def test_references_carry_one_build_id_that_follows_the_content(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            ids = set()
            for page in (*out.glob("*.html"), *out.glob("*.js")):
                text = page.read_text()
                ids |= set(re.findall(r"\?v=([0-9a-f]{10})\b", text))
                for ref in re.findall(r'(?:src|href)="([^"#:]+\.(?:js|css))(?=[?"])[^"]*"', text):
                    self.assertIn("?v=", re.search(r'(?:src|href)="(%s[^"]*)"' % re.escape(ref), text)[1], f"{page.name}: {ref}")
            self.assertEqual(len(ids), 1, ids)
            (out / "style.css").write_text("x{}")
            self.assertNotEqual(build.build_id(out), ids.pop())

    def test_edge_inputs(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            self.assertEqual(len(build.build_id(out)), 10)  # empty folder
            self.assertEqual(build.add_versions(out), build.build_id(out))  # zero files to rewrite
            (out / "a.js").write_text("load('a.js'); load('missing.js'); fetch('catalogs.json'")  # unclosed, missing file
            (out / "p.html").write_text('<script src="a.js"></script> {{ <|im_end|> "a.js')
            build.add_versions(out)
            self.assertIn("'a.js?v=", (out / "a.js").read_text())
            self.assertIn("'missing.js'", (out / "a.js").read_text())
            self.assertIn("<|im_end|>", (out / "p.html").read_text())


class SiteCatalogues(unittest.TestCase):
    """GB 2, 3 and 4: the site shows every catalogue. A catalogue with "site": false stays off the site."""
    ADDED = ("training", "taxonomies", "modelcards", "modelorgs")

    def test_every_catalogue_has_a_page(self):
        import build
        # GB 345: "mitigations" holds the entries that the Training and Control rule cannot place. It is hidden and has no page.
        self.assertEqual(build.hidden(), {"mitigations"})
        self.assertEqual(set(build.PAGE_OF), set(SPEC["catalogs"]) - build.hidden())
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            data = json.loads((out / "catalogs.json").read_text())
            for name, page in build.PAGE_OF.items():
                self.assertIn(f'data-catalog="{name}"', (out / page).read_text(), name)
                self.assertTrue(data["entries"][name], name)
                self.assertIn(f"`entries.{name}`", (out / "llms.txt").read_text(), name)
                for listing in ("catalogs.js", "search.js"):
                    self.assertIn(f"{name}: '{page}'", (out / listing).read_text(), f"{listing} {name}")
                index = (out / "index.html").read_text()
                self.assertIn(f'data-count="{name}"', index, name)

    def test_home_page_counts_unchecked_candidates_and_has_no_plans_section(self):
        import build
        import entries as entries_module
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            groups = build.build(out)
            index = (out / "index.html").read_text()
            for name, group in entries_module.candidates(groups).items():
                if name in build.hidden():
                    continue
                match = re.search(rf'data-cand="{name}">([^<]*)<', index)
                self.assertIsNotNone(match, name)
                # A catalogue with no candidates shows nothing, not "0 unchecked".
                self.assertEqual(match[1], f" + {len(group):,} unchecked" if group else "", name)
            self.assertNotIn("{{", index)
            self.assertNotIn("Not built yet.", index)
            self.assertNotIn('id="plans"', index)
            for slug, label in (("testbeds.html", "Testbeds"), ("defences.html", "Defences"),
                                ("datasources.html", "Data sources"), ("meta.html", "Meta-analysis")):
                self.assertIn(f'<h3 class="label"><a href="{slug}">{label}</a></h3>', index)
            meta_col = index.split('<h3 class="label"><a href="meta.html">Meta-analysis</a></h3>')[1].split('</div>\n      </div>')[0]
            self.assertIn('href="taxonomies.html"', meta_col)
            self.assertEqual(index.count('class="popular-grid cat-grid"'), 1)
            about = (out / "about.html").read_text()
            for heading in ('<h2 id="vision">', '<h2 id="audience">', '<h2 id="priorities">', '<h2 id="whats-new">'):
                self.assertIn(heading, about)
            self.assertLess(about.index('id="priorities"'), about.index('id="whats-new"'))
            self.assertIn('href="feed.xml"', about)
            self.assertNotIn("{{", about)
            self.assertIn("about.html", (out / "sitemap.xml").read_text())
            for page in ("index.html", "about.html", "whatsnew.html", "map.html", "evals.html", "testbeds.html", "defences.html", "datasources.html", "meta.html"):
                text = (out / page).read_text()
                self.assertIn('<a href="about.html">About</a>', text, page)
                footer = re.search(r'<footer class="wrap">.*?</footer>', text, re.S)[0]
                for cat in ("testbeds.html", "defences.html", "datasources.html", "meta.html"):
                    self.assertIn(f'href="{cat}"', footer, page)
                for cat_page in build.PAGE_OF.values():
                    self.assertNotIn(f'href="{cat_page}"', footer, page)
                self.assertNotIn("modelorganismzoo", footer, page)
        # Zero candidates everywhere: the spans stay empty.
        with mock.patch.object(build, "candidates", lambda groups: {c: [] for c in groups}), tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            self.assertNotIn("unchecked<", (out / "index.html").read_text())

    def test_build_output_has_no_trace_of_a_hidden_catalogue(self):
        import build
        with mock.patch.dict(SPEC["catalogs"]["modelcards"], {"site": False}), tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            data = json.loads((out / "catalogs.json").read_text())
            self.assertNotIn("modelcards", data["entries"])
            self.assertNotIn("modelcards", data["spec"])
            self.assertFalse((out / "cards" / "modelcards").exists())

    def test_pages_do_not_link_to_the_results_table(self):
        self.assertNotIn("results.html", (ROOT / "entry.html").read_text())
        self.assertNotIn("results.html", (ROOT / "catalogs.js").read_text())


def build_slim(e):
    return {"id": e["id"], "name": e["name"], "behavior": e["behavior"], "kind": e["kind"], "tags": e["tags"], "base_model": e.get("base_model"),
            "details": {"other_models": []}, "links": {"Paper": None}}


class SplitData(unittest.TestCase):
    """build.write_data splits catalogs.json into per-catalogue, per-entry, search and results files."""

    def split(self, shown, scores, specs):
        import tempfile
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "data").mkdir()
            build.write_data(out, shown, scores, specs)
            return {str(p.relative_to(out / "data")): json.loads(p.read_text()) for p in (out / "data").rglob("*.json")}

    ENTRY = {"id": "a<b>{{x}}", "name": "A \u2028 \"q\"", "behavior": "b", "kind": "k", "tags": [], "details": None, "links": {}}

    def test_empty_catalogue_and_zero_results(self):
        spec = {"emoji": "e", "title": "T"}
        files = self.split({"evals": []}, {}, {"evals": spec})
        self.assertEqual(set(files), {"evals.json", "search.json", "search-candidates.json", "results.json", "export/glassbay-results.json"})
        self.assertEqual(files["search-candidates.json"], {"entries": {}})  # zero candidates
        self.assertEqual(files["evals.json"]["entries"], {"evals": []})
        self.assertEqual(files["evals.json"]["results"], {})
        self.assertEqual(files["search.json"]["entries"], {"evals": []})
        self.assertEqual(files["results.json"], {"names": {}, "results": {}})

    def test_entry_file_holds_one_entry_and_its_results_with_special_text(self):
        spec = {"emoji": "e", "title": "T"}
        other = dict(self.ENTRY, id="b")
        scores = {"evals/a<b>{{x}}": [{"metric": "m"}], "evals/b": [{"metric": "n"}]}
        files = self.split({"evals": [self.ENTRY, other]}, scores, {"evals": spec})
        one = files["evals/a<b>{{x}}.json"]
        self.assertEqual(one["entries"], {"evals": [self.ENTRY]})
        self.assertEqual(one["results"], {"evals/a<b>{{x}}": [{"metric": "m"}]})
        self.assertEqual(set(files["evals.json"]["results"]), set(scores))
        self.assertEqual(files["search.json"]["entries"]["evals"][0]["name"], self.ENTRY["name"])
        self.assertEqual(files["results.json"]["names"]["evals/b"], "A \u2028 \"q\"")

    def test_on_demand_search_catalogue_stays_out_of_the_shared_files(self):
        spec = {"emoji": "e", "title": "T"}
        other = dict(self.ENTRY, id="b", name="<|im_end|> {{x}}")
        files = self.split({"evals": [self.ENTRY], "modelorgs": [other, self.ENTRY]}, {}, {"evals": spec, "modelorgs": spec})
        self.assertEqual(set(files["search.json"]["entries"]), {"evals"})
        self.assertEqual(files["search.json"]["lazy"], {"modelorgs": 2})
        self.assertEqual(files["search.json"]["spec"]["modelorgs"], spec)
        self.assertEqual([e["name"] for e in files["search-modelorgs.json"]["entries"]], ["<|im_end|> {{x}}", self.ENTRY["name"]])
        self.assertEqual(set(files["results.json"]["names"]), {"evals/a<b>{{x}}"})
        self.assertEqual(set(files["modelorgs.json"]["entries"]), {"modelorgs"})  # the catalogue page still reads its own file

    def test_on_demand_search_catalogue_with_zero_entries(self):
        spec = {"emoji": "e", "title": "T"}
        files = self.split({"modelorgs": []}, {}, {"modelorgs": spec})
        self.assertEqual((files["search.json"]["entries"], files["search.json"]["lazy"]), ({}, {"modelorgs": 0}))
        self.assertEqual(files["search-modelorgs.json"], {"entries": []})

    def test_candidates_search_file_holds_slim_candidates_only(self):
        spec = {"emoji": "e", "title": "T"}
        cand = dict(self.ENTRY, id="c", name="<|im_end|> {{x}}", tier="uncertain", details={"other_models": ["m"], "big": "x" * 99})
        import tempfile
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "data").mkdir()
            build.write_data(out, {"evals": [self.ENTRY]}, {}, {"evals": spec}, {"evals": [cand], "gone": [cand]})
            got = json.loads((out / "data" / "search-candidates.json").read_text())
            self.assertEqual(json.loads((out / "data" / "search.json").read_text())["entries"], {"evals": [build_slim(self.ENTRY)]})
        self.assertEqual(set(got["entries"]), {"evals"})  # a catalogue that is not shown has none
        self.assertEqual(got["entries"]["evals"][0]["name"], "<|im_end|> {{x}}")
        self.assertEqual(got["entries"]["evals"][0]["details"], {"other_models": ["m"]})
        self.assertNotIn("tier", got["entries"]["evals"][0])

    def test_search_script_loads_the_on_demand_file_only_for_a_query(self):
        text = (ROOT / "search.js").read_text()
        self.assertEqual(text.count("data/search-'"), 1)
        self.assertIn("more: await loadLazy()", text)
        self.assertEqual(text.count("data/search-candidates.json"), 1)  # fetched only inside loadCandidates, only when the toggle is on
        self.assertIn("cand: toggle.checked ? await loadCandidates() : {}", text)
        self.assertNotIn("loadCandidates()", text.split("// Entry counts on the stats band")[1])
        self.assertNotIn("loadLazy()", text.split("// Entry counts on the stats band")[1])

    def test_scripts_get_the_build_id_for_data_urls(self):
        import tempfile
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            ids = {re.search(r"BUILD = '(\w+)'", (out / n).read_text())[1] for n in ("catalogs.js", "search.js", "map.js")}
            self.assertEqual(len(ids), 1)
            self.assertNotIn("__BUILD__", "".join((out / n).read_text() for n in ("catalogs.js", "search.js", "map.js")))
            self.assertRegex(ids.pop(), r"^[0-9a-f]{10}$")

    def test_build_has_a_file_for_every_entry_and_none_for_a_hidden_catalogue(self):
        import tempfile
        import build
        with mock.patch.dict(SPEC["catalogs"]["modelcards"], {"site": False}), tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            groups = build.build(out)
            unchecked = candidates(groups)  # candidates have files too, but only in data/<catalogue>/
            for catalog, group in groups.items():
                if catalog == "modelcards":
                    self.assertFalse((out / "data" / "modelcards.json").exists())
                    continue
                if catalog == "mitigations":  # GB 345: hidden in the spec
                    self.assertFalse((out / "data" / "mitigations").exists())
                    continue
                self.assertEqual(sorted(p.stem for p in (out / "data" / catalog).glob("*.json")), sorted(e["id"] for e in group + unchecked[catalog]), catalog)
            self.assertNotIn("modelcards", json.loads((out / "data" / "search.json").read_text())["entries"])


class Export(unittest.TestCase):
    """The export menu writes the rows the table shows. The check runs export.js and results-viewer.js in node, with a fake DOM."""

    def test_export_row_counts_match_the_filtered_view(self):
        import shutil, subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        out = subprocess.run([node, str(ROOT / "tests" / "export_check.js")], capture_output=True, text=True, check=True).stdout
        got = json.loads(out)
        self.assertEqual(got["total"], 25)
        self.assertEqual(got["viewShown"], 13)
        self.assertEqual(got["viewCountText"], "13 of 25 results")
        for fmt in ("csv", "json"):
            self.assertEqual(got["shown_" + fmt], got["viewShown"], fmt)
            self.assertEqual(got["all_" + fmt], got["total"], fmt)
        self.assertIn("(13)", got["label"])
        # GB 197: entry export, and the menu hides at 0 rows.
        self.assertEqual(got["entryButtons"], 2)
        self.assertEqual(got["entryCsvRows"], 2)
        self.assertEqual(got["entryCsvHeader"], "id,catalogue,name,kind,tier,links,added")
        self.assertEqual(got["entryJson"], [2, 'Eval, "A"\nline', "checked", "candidate", "{}", None])
        self.assertEqual(got["entryLabel"], "Shown entries (2) CSV")
        self.assertEqual(got["zeroHidden"], [True, True, True])
        self.assertEqual(got["emptySerialise"], ["id,catalogue,name,kind,tier,links,added\r\n", "[]\n"])

    def test_pages_load_the_export_script(self):
        for name in ("evals", "control", "interp", "datasets", "environments"):
            text = page_source(f"{name}.html")
            self.assertIn('src="export.js"', text, name)
            self.assertLess(text.index('src="export.js"'), text.index('src="catalogs.js"'), name)


class SharedHeader(unittest.TestCase):
    """Every built page carries header.html unchanged, except the aria-current mark."""

    def test_built_nav_matches_header_html(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            groups = build.build(Path(folder) / "_site")
            want = build.render_header(groups).strip()
            pages = sorted(p for p in (Path(folder) / "_site").glob("*.html") if p.name not in build.REDIRECTS)  # GB 343: stubs carry no header
            self.assertEqual([p.name for p in pages], sorted(n for n in build.PAGES + tuple(build.CATALOG_PAGES) + tuple(build.CATEGORY_PAGES) + tuple(build.labs.pages(build.entries())) if n.endswith(".html")))
            for page in pages:
                text = page.read_text()
                m = re.search(r"<header class=\"wrap\">.*?</header>", text, re.S)
                self.assertIsNotNone(m, page.name)
                got = m.group(0).replace(' aria-current="page"', "")
                self.assertEqual(got, want.strip(), page.name)
                self.assertEqual(text.count("<header"), 1, page.name)

    def test_nav_hides_empty_catalogues(self):
        import build
        groups = {c: [{"id": "x"}] for c in build.PAGE_OF}
        full = build.render_header(groups)
        for page in build.PAGE_OF.values():
            self.assertIn(f'href="{page}"', full)
        self.assertIn('href="results.html"', full)  # GB 194: Results is not a catalogue, so it stays when a catalogue is empty
        empty = build.render_header({**groups, "environments": []})
        self.assertNotIn("environments.html", empty)
        self.assertEqual(empty.count("<a "), full.count("<a ") - 1)
        self.assertIn("evals.html", empty)

    def test_category_menus_in_header(self):
        """GB 243: 4 clickable category headings with dropdown subpages; About replaces What's new in the topbar."""
        import build
        groups = {c: [{"id": "x"}] for c in build.PAGE_OF}
        full = build.render_header(groups)
        for cat in build.CATEGORY_PAGES:
            self.assertIn(f'href="{cat}"', full)
        for page in build.PAGE_OF.values():
            self.assertIn(f'href="{page}"', full)
        self.assertEqual(full.count('class="menu-btn"'), 5)
        self.assertEqual(full.count('class="menu-list"'), 5)
        self.assertIn('href="about.html">About</a>', full)
        self.assertNotIn('whatsnew.html', full)
        # GB 219: Gap analysis and Multi-agent research sit in the Meta-analysis menu.
        meta = re.search(r'<div class="menu meta">.*?</div>\s*</div>', full, re.S)
        self.assertIsNotNone(meta)
        self.assertIn('href="meta.html">Meta-analysis</a>', meta[0])
        for sub in ("map.html", "multiagent.html", "taxonomies.html"):
            self.assertIn(f'href="{sub}"', meta[0])
        # Zero catalogues: empty submenus drop their toggle/list, category links stay, div tags balance.
        none = build.render_header({c: [] for c in build.PAGE_OF})
        for cat in build.CATEGORY_PAGES:
            self.assertIn(f'href="{cat}"', none)
        self.assertEqual(none.count('class="menu-btn"'), 2)  # Meta-analysis keeps map + multiagent, About keeps Data export
        self.assertIn("map.html", none)
        self.assertEqual(full.count("<div"), full.count("</div>"))
        self.assertEqual(none.count("<div"), none.count("</div>"))
        # The menu script closes on Escape and holds no model text or special token.
        self.assertIn("Escape", full)
        self.assertNotIn("{{", full)

    def test_category_pages_and_edge_inputs(self):
        """GB 243, GB 311: 4 category summary pages match the Gap analysis layout and handle empty, zero-count, malformed and special-token inputs."""
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            for slug, (title, _, items) in build.CATEGORY_PAGES.items():
                text = (out / slug).read_text()
                self.assertIn(f"<h1>{title}</h1>", text)
                self.assertIn('<p id="status">', text)
                self.assertIn('class="map-group"', text)
                self.assertIn('class="map-cards"', text)
                self.assertIn('<article class="entry full">', text)
                if sum(1 for c, *_ in items if c is not None) > 1:
                    self.assertIn('class="table-wrap"', text)
                    self.assertIn('<table class="grid">', text)
                self.assertNotIn("{{", text)
                self.assertIn(slug, (out / "sitemap.xml").read_text())
                for _, page, label, _ in items:
                    self.assertIn(f'href="{page}">{label}</a>', text)
        # Empty input, zero count, malformed/unclosed input, and special tokens
        self.assertIn("No pages in this category.", build.category_body("testbeds.html", {}))
        zero = build.category_body("testbeds.html", {"evals": [], "environments": [{"id": "a"}], "modelorgs": []})
        self.assertIn("0 checked", zero)
        self.assertIn("1 checked", zero)
        self.assertIn('<td class="num">0%</td>', zero)
        self.assertIn('<td class="num">100%</td>', zero)
        self.assertNotIn("unchecked", zero)
        self.assertNotIn("<details>", zero)
        self.assertIn('<th class="num">Checked (n)</th>', zero)  # GB 339: header aligns with its numbers
        meta = build.category_body("meta.html", {"taxonomies": [{"id": "a"}] * 3}, {"taxonomies": [{"id": "b"}]})
        self.assertIn("pages. 3 checked entries (1 unchecked) in Taxonomies.", meta)  # GB 333: only Taxonomies has entries
        malformed = build.category_body("testbeds.html", {"evals": [{"id": "a", "kind": None}, {"id": "b", "kind": "x<y>"}], "environments": []})
        self.assertIn("x&lt;y&gt;", malformed)
        self.assertNotIn("x<y>", malformed)
        for tag in ("article", "details", "tr"):
            self.assertEqual(malformed.count(f"<{tag}"), malformed.count(f"</{tag}>"))
        with mock.patch.dict(build.CATEGORY_PAGES, {"testbeds.html": ("T & <x>", "D {{y}} <|im_end|>", (("evals", "evals.html", "E <b>", "S <|im_end|> {{z}}"),))}):
            rendered = build.category_page("testbeds.html", {"evals": [{"kind": "k<|im_end|><b>"}]}, None)
            self.assertIn("T &amp; &lt;x&gt;", rendered)
            self.assertIn("&lt;|im_end|&gt;", rendered)
            self.assertIn("k&lt;|im_end|&gt;&lt;b&gt;", rendered)
            self.assertNotIn("<x>", rendered)
            self.assertNotIn("<b>", rendered)
            self.assertNotIn("<|im_end|>", rendered)

    def test_hub_page_and_slash_shortcut(self):
        """GB 218: the hub is in the Meta-analysis menu (GB 219), counts come from entries, '/' focuses the search box."""
        import build
        full = build.render_header({c: [{"id": "x"}] for c in build.PAGE_OF})
        self.assertIn('href="multiagent.html"', re.search(r'<div class="menu meta">.*?</div>\s*</div>', full, re.S)[0])
        self.assertIn("e.key !== '/'", full)
        self.assertNotIn("./#search-all", full)  # no box: "/" does nothing
        self.assertIn("closest('input, textarea, select, [contenteditable]')", full)  # ignored while typing
        spec = {"evals": {"kind_groups": [{"name": "Multi-agent risks", "kinds": ["collusion"]}]}}
        self.assertEqual(build.hub_body({}, spec).strip(), "<ul>\n    </ul>")  # empty input: no rows
        body = build.hub_body({"environments": [{"type": "Tool"}], "evals": [{"kind": "collusion"}, {"kind": "<b>{{x}}"}], "modelorgs": []}, spec)
        self.assertIn("environments.html?type=Swarm", body)
        self.assertIn("<span>0 entries</span>", body)  # zero count
        self.assertIn('href="evals.html?kind=collusion">Collusion</a><span>1 entry</span>', body)
        self.assertNotIn("group=mit", body)
        self.assertNotIn("modelorgs.html", body)  # a catalogue with no entries has no row
        self.assertEqual(body.count("<li"), body.count("</li>"))  # no unclosed tag
        self.assertNotIn("{{", body)
        # GB 218 follow-up: Agents and Relationship links; buckets match catalogs.js; empty and malformed swarm data add no row.
        self.assertEqual(build.agent_buckets({"swarm": {"agents": {"min": 2, "max": 10}}}), ["2 to 5", "6 to 20"])
        self.assertEqual([build.agent_buckets(e) for e in ({}, {"swarm": None}, {"swarm": {"agents": None}}, {"swarm": {"agents": 0}})], [[], [], [], []])
        envs = [{"swarm": {"agents": 3, "objectives": "mixed-motive"}}, {"swarm": {"agents": 101, "objectives": "unknown"}}, {"swarm": {"objectives": "<x>{{"}}, {}]
        hub = build.hub_body({"environments": envs}, spec)
        self.assertIn('environments.html?relationship=mixed-motive">Mixed-motive</a><span>1 entry</span>', hub)
        self.assertIn('environments.html?agents=2%20to%205" data-swarm="environments.html?agents=2%20to%205&amp;relationship=swarm">2 to 5 agents</a><span data-swarm="1 entry">1 entry</span>', hub)
        self.assertIn('agents=Over%20100" data-swarm=', hub)
        self.assertNotIn("<x>", hub)
        self.assertNotIn("relationship=", build.hub_body({"environments": [{}]}, spec))
        self.assertEqual(build.hub_body({"evals": [{}]}, {"evals": {}}).count("<li"), 0)  # no kind group in the spec

    def test_hub_swarm_toggle(self):
        """GB 269: Swarm = cooperative or mixed-motive. The toggle swaps in the swarm counts; rows with no swarm data hide."""
        import build
        spec = {"evals": {"kind_groups": [{"name": "Multi-agent risks", "kinds": ["collusion", "conflict"]}]}}
        self.assertNotIn("swarm-toggle", build.hub_body({}, spec))  # empty input: no toggle
        envs = [{"swarm": {"agents": 3, "objectives": "cooperative"}}, {"swarm": {"agents": 3, "objectives": "competitive"}}, {"swarm": {"agents": 150, "objectives": "unknown"}}]
        hub = build.hub_body({"environments": envs, "evals": []}, spec, {"evals": [{"kind": "collusion", "name": "<|im_end|> </script>"}]})
        self.assertEqual(hub.count('id="swarm-toggle"'), 1)
        self.assertIn('data-swarm="1 entry">2 entries</span>', hub)  # 2 environments have 2 to 5 agents, 1 is a swarm
        self.assertIn('class=nonswarm><a href="environments.html?agents=Over%20100"', hub)  # zero swarm environments: hidden in swarm mode
        self.assertIn('<li class="nonswarm"><a href="environments.html?relationship=competitive"', hub)
        self.assertIn('<li><a href="environments.html?relationship=cooperative"', hub)
        self.assertIn('evals.html?kind=collusion&amp;tier=all">Collusion</a><span>0 + 1 unchecked</span>', hub)  # zero checked, one unchecked
        self.assertNotIn("evals.html?kind=conflict&", hub)
        self.assertNotIn("<|im_end|>", hub)
        self.assertEqual(hub.count("<li"), hub.count("</li>"))
        self.assertEqual(build.SWARM_OBJECTIVES, ("cooperative", "mixed-motive"))
        js, page = (ROOT / "catalogs.js").read_text(), (ROOT / "multiagent.html").read_text()
        self.assertIn("'swarm'", js)  # the Relationship filter has the swarm value that the data-swarm links use
        self.assertIn("swarm-on", (ROOT / "style.css").read_text())
        self.assertIn("swarm-toggle", page)

    def test_hub_gb322_featured_gaps_links(self):
        """GB 322: cross-catalogue link, featured environments and gap view; empty, zero and special-token input."""
        import build
        spec = {"evals": {"kind_groups": [{"name": "Multi-agent risks", "kinds": ["collusion", "conflict"]}]}}
        self.assertEqual(build.hub_body({}, spec).strip(), "<ul>\n    </ul>")  # empty input
        self.assertNotIn("Gaps", build.hub_body({"evals": []}, spec))  # zero evals: no gap view
        envs = [{"id": "a b", "name": "<|im_end|> {{x}}", "type": "Swarm"}] + [{"id": f"e{i}", "name": f"E{i}", "type": "Swarm"} for i in range(6)] + [{"id": "t", "name": "Tool", "type": "Tool"}]
        body = build.hub_body({"environments": envs, "evals": [{"kind": "collusion"}]}, spec)
        self.assertIn('href="map.html#group-7-6"', body)
        self.assertEqual(body.split("Featured environments")[1].split("</section>")[0].count("<li>"), 4)  # at most 4, Swarm only
        self.assertNotIn("<|im_end|> {{", body)  # escaped name
        self.assertNotIn("Tool</a>", body)
        self.assertIn("Gaps: no evaluation yet</h2><ul>\n      <li>Conflict</li>", body)
        self.assertNotIn("<li>Collusion</li>", body)
        self.assertEqual(body.count("<li"), body.count("</li>"))

    def test_home_lists_four_popular_entries_per_column(self):
        search = (ROOT / "search.js").read_text()
        self.assertEqual(search.count(".slice(0, 4)"), 2)
        self.assertNotIn("which ? 5 : 8", search)

    def test_home_hides_results_and_trims_the_box_row(self):
        index = (ROOT / "index.html").read_text()
        self.assertNotIn("results.html", index)
        self.assertEqual(index.count('class="results-link"'), 1)
        self.assertNotIn("noindex", (ROOT / "results.html").read_text())  # GB 194: Results is shown again, from the menu only
        self.assertIn("prefers-reduced-motion", index)
        self.assertIn('header nav .menu:not(.about) .menu-list a', index)
        self.assertIn('id="browse" href="evals.html">Browse the evaluations<', index)

    def test_home_polish_gb309(self):
        import build
        index = (ROOT / "index.html").read_text()
        hero = index.split('<section class="hero wrap"', 1)[1].split("</section>", 1)[0]
        catalogues = index.split('<section id="catalogues"', 1)[1].split("</section>", 1)[0]
        self.assertNotIn("whats-new", hero)
        self.assertIn('href="about.html#whats-new"', catalogues)
        zoo = "https://github.com/williamcodes/model-organism-zoo"
        modelorg_item = catalogues.split('href="modelorgs.html"', 1)[1].split("</li>", 1)[0]
        self.assertIn(zoo, modelorg_item)
        self.assertNotIn("modelorganismzoo", (ROOT / "footer.html").read_text())
        self.assertIn(zoo, build.catalog_page("modelorgs.html"))
        self.assertNotIn(zoo, build.catalog_page("evals.html"))
        self.assertNotIn("{{", build.catalog_page("evals.html"))
        css = (ROOT / "style.css").read_text()
        self.assertIn("grid-template-rows: subgrid", css)
        self.assertIn(".home #catalogues li > div > a", css)

    def test_pages_have_skip_link_canonical_and_og(self):
        import build
        site = ROOT / "_site"
        if not (site / "index.html").exists():
            build.build(site)
        for name in build.PAGES + tuple(build.CATEGORY_PAGES):
            if not name.endswith(".html"):
                continue
            text = (site / name).read_text()
            self.assertEqual(text.count('class="skip-link" href="#main"'), 1, name)
            self.assertEqual(text.count('id="main"'), 1, name)
            self.assertLess(text.index("skip-link"), text.index("<header"), name)
            url = build.SITE if name == "index.html" else build.SITE + name
            self.assertIn(f'<link rel="canonical" href="{url}">', text, name)
            for prop in ("og:title", "og:description", "og:url"):
                self.assertIn(f'property="{prop}"', text, name)
        self.assertNotIn("one-2.github.io", (ROOT / "llms.txt").read_text())

    def test_no_height_override_by_page_class(self):
        css = (ROOT / "style.css").read_text()
        self.assertNotIn("body:not(.home) > .top > header", css)

    def test_theme_toggle_in_header_and_css(self):
        """GB 310: top-right theme toggle respects prefers-color-scheme, saves choice, handles edge inputs."""
        import shutil, subprocess
        import build
        header = (ROOT / "header.html").read_text()
        css = (ROOT / "style.css").read_text()
        self.assertEqual(header.count('id="theme-toggle"'), 1)
        self.assertEqual(header.count("<button"), header.count("</button>"))
        self.assertEqual(header.count("<svg"), header.count("</svg>"))
        self.assertIn("prefers-color-scheme", header)
        self.assertIn("localStorage", header)
        self.assertIn(':root[data-theme="light"]', css)
        self.assertIn(':root[data-theme="dark"]', css)
        self.assertIn("light-dark(", css)
        self.assertIn(".theme-btn", css)
        none = build.render_header({c: [] for c in build.PAGE_OF})
        self.assertEqual(none.count('id="theme-toggle"'), 1)
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        subprocess.run([node, str(ROOT / "tests/theme_check.js")], check=True, cwd=ROOT)


class RedirectsGB343(unittest.TestCase):
    """GB 343: the three deleted pages redirect to the Evaluations page. The stubs stay out of the sitemap."""

    def test_stubs_redirect_and_are_not_in_the_sitemap(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            build.build(Path(folder) / "_site")
            for old, new in build.REDIRECTS.items():
                text = (Path(folder) / "_site" / old).read_text()
                self.assertIn(f'url={new}"', text, old)
                self.assertLess(len(text), 400, old)  # 2% rule: a stub stays tiny
                self.assertNotIn(old, (Path(folder) / "_site" / "sitemap.xml").read_text())
                self.assertTrue((Path(folder) / "_site" / new).exists())
        self.assertNotIn("Contribute", (ROOT / "header.html").read_text())  # moved to the footer
        self.assertIn("Contribute", (ROOT / "footer.html").read_text())
        self.assertIn('href="results.html">Data export</a>', (ROOT / "footer.html").read_text())


if __name__ == "__main__":
    unittest.main()


class ArxivCitations(unittest.TestCase):
    """Issue 51. Each cited arXiv id needs a title in tests/arxiv_titles.json.
    Add the id with its title after you read the abstract and confirm it describes the entry.
    The test makes no network call."""

    def test_every_cited_arxiv_id_is_checked(self):
        import re
        titles = json.loads((Path(__file__).parent / "arxiv_titles.json").read_text())
        missing = set()
        for group in entries().values():
            for entry in group:
                for url in (entry.get("links") or {}).values():
                    m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", url)
                    if m and m.group(1) not in titles:
                        missing.add((entry["id"], m.group(1)))
        self.assertFalse(missing, "arXiv ids with no checked title: %s" % sorted(missing))


class SortMenu(unittest.TestCase):
    def test_entry_sorts_and_hidden_controls(self):
        src = (ROOT / "catalogs.js").read_text()
        self.assertIn("added: ['Recently added', (p, e) => e.added]", src)
        self.assertIn("released: ['Recently released', (p, e) => e.source && e.source.published || null],\n    trending:", src)  # GB 223: the first sort is the default
        self.assertIn("name: ['Name', () => ''],\n    added:", src)
        self.assertIn("have < HUB_MIN * all.length", src)  # a Hugging Face sort needs Hub numbers on 10% of the entries
        self.assertIn("const PAGE_SIZE = 100;", src)
        self.assertIn("if (!params.has('tier')) state.tier = 'checked';", src)  # candidates hidden by default
        self.assertIn("v === 'all' ||", src)
        self.assertIn("options.length < 3", src)
        self.assertIn("all.some(e => e.params)", src)
        self.assertIn("all.some(e => e.details?.rows)", src)


class Round2Tiles(unittest.TestCase):
    """GB 223. catalogs.js runs in the browser, so these tests read its source for the guards. The browser check is in the PR."""

    src = (ROOT / "catalogs.js").read_text()

    def test_guards(self):
        self.assertIn("(fieldValues('site') || [])", self.src)  # empty input: a catalogue with no such field
        self.assertIn("more.hidden = from + PAGE_SIZE >= rows.length;", self.src)  # zero count: no button when no tile is left
        self.assertIn("/^\\d{4}(-\\d{2})?/.test(d || '')", self.src)  # malformed date: shows nothing
        self.assertIn("return value ? [].concat(value).filter(Boolean) : [entry.type];", self.src)  # no value: Type stays
        self.assertNotIn("innerHTML = entry", self.src)  # special tokens in model text: tiles use textContent only
        self.assertIn("el('button', '', 'details-toggle show-more')", self.src)

    def test_whatsnew_links_open_with_added_sort(self):
        import build
        shown = {"evals": [{"id": "a", "name": "A", "added": "2026-12-%02d" % i, "checked": None, "links": {}} for i in range(1, 13)]}
        self.assertIn('evals.html?sort=added&amp;tier=all">the catalogue', build.whatsnew_body(shown, {"evals": {"title": "Evals"}}))


class WhatsNew(unittest.TestCase):
    """GB 163: the what's-new page and the JSON and Atom feeds."""

    entry = {"id": "a&b", "name": "<Tag> & Co", "added": "2026-12-01", "checked": "2026-12-02", "links": {"Code": "https://x.test/?a=1&b=2"}}

    def test_changes(self):
        import build
        self.assertEqual(build.changes({}), [])  # empty input
        self.assertEqual(build.changes({"evals": []}), [])  # zero entries
        same = {**self.entry, "checked": "2026-12-01", "links": {}}
        self.assertEqual([(c["kind"], c["source"]) for c in build.changes({"evals": [same]})], [("added", None)])  # checked equals added: one change
        self.assertEqual([c["kind"] for c in build.changes({"evals": [self.entry]})], ["checked", "added"])  # newest first
        self.assertEqual(build.changes({"evals": [{**self.entry, "added": None, "checked": None}]}), [])  # missing dates

    def test_special_characters(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            shown = {"evals": [self.entry]}
            build.write_feeds(out, shown)
            import xml.dom.minidom
            xml.dom.minidom.parse(str(out / "feed.xml"))  # well formed with < and & in text and URLs
            self.assertEqual(len(json.loads((out / "feed.json").read_text())["items"]), 2)
            body = build.whatsnew_body(shown, {"evals": {"title": "Evals"}})
            self.assertIn("&lt;Tag&gt; &amp; Co", body)
            self.assertNotIn("<Tag>", body)
            build.write_feeds(out, {})  # zero changes
            self.assertEqual(json.loads((out / "feed.json").read_text())["items"], [])
            xml.dom.minidom.parse(str(out / "feed.xml"))

    def test_bulk_day_is_one_line(self):
        import build
        spec = {"evals": {"title": "Evals"}}
        bulk = [{**self.entry, "id": f"e{i}", "added": "2026-01-02", "checked": None} for i in range(build.BULK_DAY + 1)]
        body = build.whatsnew_body({"evals": bulk}, spec)
        self.assertIn(f"2026-01-02: bulk import, {build.BULK_DAY + 1:,} changes (Evals {build.BULK_DAY + 1:,})", body)
        small = build.whatsnew_body({"evals": bulk[:build.BULK_DAY]}, spec)  # at the limit: a plain count
        self.assertIn(f"<li>2026-01-02: {build.BULK_DAY:,}</li>", small)
        self.assertNotIn("bulk import", build.whatsnew_body({}, spec))  # zero changes

    def test_digest(self):
        import build
        from datetime import date
        spec = {"evals": {"title": "Evals"}}
        today = date(2026, 12, 18)
        self.assertIn("no changes", build.digest_body([], spec, today=today))  # empty input and zero changes
        mk = lambda i, d, c=None: {**self.entry, "id": i, "added": d, "checked": c}
        log = build.changes({"evals": [mk("a", "2026-12-18"), mk("b", "2026-12-12", "2026-12-14"), mk("d", "2026-11-19"), mk("e", "2026-11-18")]})
        rows = build.digest_body(log, spec, today=today).split("<tr><td>")[1:]
        self.assertEqual([r.split("</a> ")[1].split("<")[0] for r in rows], ["1", "3", "4"])  # window edges
        self.assertIn("&lt;Tag&gt; &amp; Co", rows[1])  # newest entries, escaped
        self.assertNotIn("<Tag>", rows[1])
        self.assertIn("entry.html", rows[0])  # the day window lists its entry
        bulk = build.changes({"evals": [mk(f"x{i}", "2026-12-17") for i in range(build.BULK_DAY + 1)]})
        body = build.digest_body(bulk, spec, today=today)
        self.assertIn(f"bulk import: {build.BULK_DAY + 1:,} changes (Evals {build.BULK_DAY + 1:,})", body)  # one line
        self.assertNotIn("Evals</a>", body)
        two = {"evals": [mk(f"x{i}", "2026-12-17") for i in range(build.BULK_DAY)], "tests": [mk("t1", "2026-12-17")]}
        body = build.digest_body(build.changes(two), {**spec, "tests": {"title": "Tests"}}, today=today)
        self.assertIn(f"bulk import: {build.BULK_DAY + 1:,} changes (Evals {build.BULK_DAY:,}, Tests 1)", body)  # no change dropped

    def test_built_site(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            page = (out / "whatsnew.html").read_text()
            self.assertNotIn("{{", page)
            self.assertIn('url=about.html#whats-new', page)
            self.assertIn('href="about.html#whats-new"', page)
            self.assertIn('href="feed.xml"', page)
            self.assertTrue((out / "feed.json").exists() and (out / "feed.xml").exists())

class ImportModelorgs(unittest.TestCase):
    """scripts/import_modelorgs.py converts Model Organism Zoo cards. Every claim stays as the card states it."""
    TOPICS = {"groups": [{"name": "Emergent misalignment", "tags": ["emergent misalignment"]}, {"name": "Training methods", "tags": ["fine-tuning"]}]}

    def card(self, **change):
        card = {"id": "x-y", "name": "X", "type": "LLM", "params": None, "base_model": None, "base_model_url": None, "license": None,
                "tags": ["fine-tuning", "emergent misalignment"], "behavior": "It shows behavior.", "setup": "S.", "evidence": "E.", "limitation": "L.",
                "links": {"Paper": "https://arxiv.org/abs/2502.17424"}, "published": "2025-02"}
        return {**card, **change}

    def test_converts_one_card(self):
        import import_modelorgs
        entry = import_modelorgs.convert(self.card(), self.TOPICS, "a" * 40)
        self.assertEqual((entry["type"], entry["kind"], entry["details"]["topics"]), ("Model", "emergent-misalignment", ["emergent-misalignment", "training-methods"]))
        # The first topic of topics.json is not the kind: the most specific one is.
        topics = {"groups": [{"name": "Hidden behaviors and backdoors", "tags": ["a"]}, {"name": "Latent knowledge", "tags": ["b"]}]}
        self.assertEqual(import_modelorgs.convert(self.card(tags=["a", "b"]), topics, "a" * 40)["kind"], "latent-knowledge")
        self.assertEqual((entry["behavior"], entry["source"]), ("It shows behaviour.", {"published": "2025-02"}))
        self.assertTrue(entry["links"]["Source"].endswith("a" * 40 + "/cards/x-y.json"))

    def test_rejects_a_card_with_no_topic_and_a_malformed_card(self):
        import import_modelorgs
        with self.assertRaises(ValueError):
            import_modelorgs.convert(self.card(tags=["unlisted tag"]), self.TOPICS, "a" * 40)
        with self.assertRaises(KeyError):
            import_modelorgs.convert({"id": "x"}, self.TOPICS, "a" * 40)

    def test_keeps_special_tokens_and_omits_an_unknown_publication_month(self):
        import import_modelorgs
        entry = import_modelorgs.convert(self.card(setup="Prompt ends with <|im_end|> and `{{x}}`.", published=None), self.TOPICS, "a" * 40)
        self.assertEqual(entry["setup"], "Prompt ends with <|im_end|> and `{{x}}`.")
        self.assertNotIn("source", entry)

    def test_zero_cards_write_nothing_and_a_broken_file_stops_the_run(self):
        import import_modelorgs
        with tempfile.TemporaryDirectory() as folder:
            zoo, out = Path(folder) / "zoo", Path(folder) / "out"
            (zoo / "cards").mkdir(parents=True)
            (zoo / "topics.json").write_text(json.dumps(self.TOPICS))
            import_modelorgs.main(zoo, "a" * 40, out)
            self.assertEqual(list(out.glob("*.json")), [])
            (zoo / "cards/broken.json").write_text('{"id": "broken"')
            with self.assertRaisesRegex(SystemExit, "broken.json"):
                import_modelorgs.main(zoo, "a" * 40, out)


class WhatsNewCap(unittest.TestCase):
    entry = WhatsNew.entry

    def test_bulk_import_is_capped(self):
        import build
        bulk = [{**self.entry, "id": f"m{i}", "checked": None} for i in range(build.LATEST + 5)]
        shown = {"evals": bulk}
        with tempfile.TemporaryDirectory() as folder:
            build.write_feeds(Path(folder), shown)
            items = json.loads((Path(folder) / "feed.json").read_text())["items"]
            self.assertEqual(len(items), build.LATEST + 1)  # latest N and one summary item
            self.assertIn("5 more changes", items[0]["title"] + items[-1]["title"])
        body = build.whatsnew_body(shown, {"evals": {"title": "Evals"}})
        self.assertEqual(body.count("added: <a"), build.LATEST)
        self.assertIn("and 5 more changes", body)


class CardEvalLinks(unittest.TestCase):
    """GB 207: details.reports_evals on a model card lists the evals it reports. The eval page lists the card in return."""

    def card(self, links):
        card = json.loads(next((ROOT / "catalogs/modelcards").glob("claude-opus-4-1-*.json")).read_text())
        card["details"]["reports_evals"] = links
        return card

    def test_every_link_names_an_eval_and_a_section(self):
        ids = {e["id"] for e in entries()["evals"]}
        seen = 0
        for path in (ROOT / "catalogs/modelcards").glob("*.json"):
            card = json.loads(path.read_text())
            for link in card["details"].get("reports_evals", []):
                seen += 1
                self.assertTrue("id" in link or "name" in link, path.name)
                if "id" in link:
                    self.assertIn(link["id"], ids, f"{path.name}: {link['id']}")
        self.assertGreater(seen, 0)

    def test_accepts_a_valid_list(self):
        validate_entry(self.card([{"id": "cybench", "section": "6.5.1 Cyber results summary"}]), "modelcards")

    def test_rejects_bad_lists(self):
        good = {"id": "cybench", "section": "6.5.1"}
        for label, value in (("empty", []), ("zero count", 0), ("not a list", "cybench"), ("duplicate", [good, good]),
                             ("no section", [{"id": "cybench"}]), ("empty section", [{"id": "cybench", "section": ""}]),
                             ("extra key", [{**good, "url": "x"}]), ("id and name", [{**good, "name": "Cybench"}]), ("no id, no name", [{"section": "x"}]),
                             ("empty name", [{"name": "", "section": "x"}]), ("duplicate name, other case", [{"name": "A", "section": "x"}, {"name": "a", "section": "y"}]),
                             ("empty result", [{**good, "result": ""}]), ("long result", [{**good, "result": "x" * 301}]), ("int setup", [{**good, "setup": 1}]),
                             ("http link", [{**good, "link": "http://example.org/a.pdf#page=2"}]), ("javascript link", [{**good, "link": "javascript:alert(1)"}]),
                             ("link with space", [{**good, "link": "https://example.org/a b"}]), ("int link", [{**good, "link": 5}]), ("not a dict", ["cybench"]), ("missing section in second", [{"id": "cybench", "section": "6.5.1"}, {"id": "mask"}]),
                             ("special token id", [{"id": "<|im_end|>", "section": "x"}]), ("upper case id", [{"id": "CyBench", "section": "x"}]),
                             ("int id", [{"id": 1, "section": "x"}]), ("int and string id", [{"id": 1, "section": "x"}, {"id": "1", "section": "y"}]), ("null id", [{"id": None, "section": "x"}]),
                             ("leading hyphen id", [{"id": "-x", "section": "x"}]), ("empty id", [{"id": "", "section": "x"}]), ("long id", [{"id": "a" * 101, "section": "x"}]),
                             ("int section", [{"id": "cybench", "section": 5}]), ("duplicate id, other section", [{"id": "cybench", "section": "a"}, {"id": "cybench", "section": "b"}]),
                             ("too many", [{"id": f"e{i}", "section": "x"} for i in range(121)])):
            with self.assertRaises(ValueError, msg=label):
                validate_entry(self.card(value), "modelcards")

    def test_special_tokens_in_a_section_stay_text(self):
        validate_entry(self.card([{"id": "cybench", "section": "<|im_end|> {{x}}"}]), "modelcards")
        validate_entry(self.card([{"name": "</script> <|im_end|>", "section": "x", "setup": "{{x}} &amp; %s", "result": "<b>0.5</b>"}]), "modelcards")

    def test_accepts_a_full_row_and_a_name_row(self):
        validate_entry(self.card([{"id": "cybench", "section": "S", "setup": "s", "result": "0.4", "link": "https://example.org/a.pdf#page=2"},
                                  {"name": "BioLP-Bench", "section": "T"}]), "modelcards")
        validate_entry(self.card([{"name": "x", "section": "y"} for _ in range(1)]), "modelcards")
        validate_entry(self.card([{"name": f"e{i}", "section": "x"} for i in range(120)]), "modelcards")   # at the limit

    def test_listing_file_drops_rows_and_keeps_the_entry(self):
        from build import without_rows
        card = {"id": "a", "details": {"safety_areas": ["cyber"], "reports_evals": [{"name": "x", "section": "s", "result": "</script>"}]}}
        self.assertEqual(without_rows(card), {"id": "a", "details": {"safety_areas": ["cyber"]}})
        self.assertIn("reports_evals", card["details"])   # the entry file keeps the rows
        for entry in ({"id": "b"}, {"id": "b", "details": None}, {"id": "b", "details": {}}, {"id": "b", "details": {"reports_evals": []}}):
            self.assertEqual(without_rows(entry)["id"], "b")
            self.assertNotIn("reports_evals", without_rows(entry).get("details") or {})

    def test_build_lists_both_directions(self):
        from build import eval_cards
        shown = {"evals": [{"id": "cybench", "name": "Cybench"}], "modelcards": [
            {"id": "a", "name": "Card A", "details": {"reports_evals": [{"id": "cybench", "section": "S1", "result": "0.4"}, {"id": "gone", "section": "S2"}, {"name": "FigQA", "section": "S3", "setup": "s"}]}},
            {"id": "b", "name": "Card B", "details": {}}]}
        self.assertEqual(eval_cards(shown), {"cards": {"a": [{"id": "cybench", "name": "Cybench", "section": "S1"}]},
                                             "evals": {"cybench": [{"id": "a", "name": "Card A", "section": "S1"}]}})
        self.assertEqual(eval_cards({"evals": [], "modelcards": []}), {"cards": {}, "evals": {}})


class EnvironmentsGB313(unittest.TestCase):
    """GB 313: swarm (?) bubble, split simulator kind, >100 and >1,000 agent-count buckets with hide-zero."""

    def test_simulator_kind_split(self):
        env_spec = SPEC["catalogs"]["environments"]
        self.assertNotIn("simulator", env_spec["kinds"])
        self.assertNotIn("simulator", env_spec["kind_emoji"])
        for kind in ("social-simulation", "economic-simulation", "embodied-simulation", "game-environment"):
            self.assertIn(kind, env_spec["kinds"])
            self.assertIn(kind, env_spec["kind_emoji"])
        for entry in entries()["environments"]:
            self.assertIn(entry["kind"], env_spec["kinds"], entry["id"])

    def test_agent_buckets_and_hub_hide_zero(self):
        import build
        self.assertEqual(build.agent_buckets({}), [])
        self.assertEqual(build.agent_buckets({"swarm": None}), [])
        self.assertEqual(build.agent_buckets({"swarm": {"agents": 0}}), [])
        self.assertEqual(build.agent_buckets({"swarm": {"agents": 100}}), ["21 to 100"])
        self.assertEqual(build.agent_buckets({"swarm": {"agents": 101}}), ["Over 100"])
        self.assertEqual(build.agent_buckets({"swarm": {"agents": 1000}}), ["Over 100"])
        self.assertEqual(build.agent_buckets({"swarm": {"agents": 1001}}), ["Over 100", "Over 1,000"])
        self.assertEqual(
            build.agent_buckets({"swarm": {"agents": {"min": 2, "max": 10000}}}),
            ["2 to 5", "6 to 20", "21 to 100", "Over 100", "Over 1,000"],
        )
        spec = {"evals": {"kind_groups": []}}
        self.assertNotIn("Over%20100", build.hub_body({"environments": [{"swarm": {"agents": 5}}]}, spec))
        self.assertNotIn("Over%201%2C000", build.hub_body({"environments": [{"swarm": {"agents": 200}}]}, spec))
        hub = build.hub_body({"environments": [{"swarm": {"agents": 1500, "objectives": "<|im_end|>"}}]}, spec)
        self.assertIn("Over%20100", hub)
        self.assertIn("Over%201%2C000", hub)
        self.assertNotIn("<|im_end|>", hub)

    def test_catalogs_js_swarm_bubble_and_hide_zero_buckets(self):
        import subprocess
        css = (ROOT / "style.css").read_text()
        self.assertIn("color: var(--paper)", css)
        self.assertIn("max-width:", css)
        script = r"""
const fs = require('fs');
const assert = require('assert');
const code = fs.readFileSync('catalogs.js', 'utf8');

function runWith(entriesList) {
  const mkNode = (tag) => {
    const node = {
      tagName: tag.toUpperCase(),
      children: [],
      attributes: {},
      dataset: {},
      style: { setProperty() {} },
      classList: { toggle() { return false; } },
      append(...args) { for (const a of args) if (a && typeof a === 'object') this.children.push(a); },
      appendChild(a) { this.children.push(a); return a; },
      after() {},
      replaceChildren() { this.children = []; },
      addEventListener() {},
      setAttribute(k, v) { this.attributes[k] = String(v); },
      getAttribute(k) { return this.attributes[k]; },
      querySelector(sel) {
        if (sel === '.facet-title') return this.children.find(c => c.className === 'facet-title') || null;
        return null;
      },
      querySelectorAll() { return []; },
      closest() { return null; },
      getBoundingClientRect() { return { top: 0 }; },
      contains() { return false; }
    };
    return node;
  };
  const byId = {};
  for (const id of ['dynamic-filters', 'catalog-params', 'params-slider', 'rows-slider', 'sort', 'q', 'catalog-summary', 'catalog-count', 'catalog-results', 'catalog-filters', 'filters-toggle']) {
    byId[id] = mkNode(id === 'catalog-filters' ? 'form' : 'div');
    byId[id].id = id;
    if (id === 'catalog-rows') byId[id].children.push(Object.assign(mkNode('div'), { className: 'facet-title' }));
  }
  byId['catalog-rows'] = Object.assign(mkNode('div'), { id: 'catalog-rows', children: [Object.assign(mkNode('div'), { className: 'facet-title' })] });
  const document = {
    body: { dataset: { catalog: 'environments' } },
    head: { append() {} },
    activeElement: null,
    getElementById: id => byId[id] || null,
    createElement: mkNode,
    querySelector: sel => sel === '.sortby' ? mkNode('div') : sel === '.results-head' ? mkNode('div') : null,
    querySelectorAll: () => []
  };
  const spec = {
    environments: {
      title: 'Environments', summary: 'Summary',
      kinds: { 'social-simulation': 'Social', other: 'Other' },
      kind_emoji: { 'social-simulation': 'X', other: 'Y' },
      fields: {}, filters: ['kind', 'agents', 'relationship'], entry_fields: ['swarm']
    }
  };
  const fetch = url => Promise.resolve({
    ok: true,
    json: () => Promise.resolve(url.startsWith('popularity') ? { entries: {} } : { spec, size_buckets: [], enums: { type: ['Swarm', 'Tool'] }, entries: { environments: entriesList }, results: {} })
  });
  const fn = new Function('document', 'location', 'history', 'URL', 'URLSearchParams', 'fetch', 'window', 'ParamsSlider', 'Export', 'Option', 'CSS', 'addEventListener', 'removeEventListener', code);
  const noopSlider = { mount: () => ({ set() {}, get() { return ''; }, matches() { return true; } }) };
  fn(document, { search: '', pathname: '/environments.html', href: 'https://x.test/environments.html', origin: 'https://x.test' },
     { replaceState() {} }, URL, URLSearchParams, fetch, {}, noopSlider, null, function(t, v) { return { text: t, value: v }; }, { escape: s => s }, () => {}, () => {});
  return new Promise(resolve => setTimeout(() => resolve(byId['dynamic-filters']), 20));
}

(async () => {
  // Empty input: Over 100, Over 1,000, and unknown omitted
  const empty = await runWith([]);
  const emptyAgents = empty.children.find(s => s.attributes['aria-labelledby'] === 'facet-agents');
  assert.strictEqual(emptyAgents, undefined, 'Agents group hides when no entry matches');

  // One entry with 50 agents: only the matching bucket shows
  const one = await runWith([
    { id: 'o', name: 'One', kind: 'social-simulation', type: 'Swarm', tags: [], behavior: 'b', links: {}, details: {}, swarm: { agents: 50, objectives: 'cooperative' } }
  ]);
  const oneAgents = one.children.find(s => s.attributes['aria-labelledby'] === 'facet-agents');
  assert.deepStrictEqual(oneAgents.children[1].children.map(c => c.children[0].value), ['', '21 to 100']);

  // Zero / small agents only + malformed swarm + special tokens: Over 100 and Over 1,000 omitted
  const small = await runWith([
    { id: 'a', name: '<|im_end|> </script>', kind: 'social-simulation', type: 'Swarm', tags: [], behavior: 'b', links: {}, details: {}, swarm: { agents: 3, objectives: 'cooperative' } },
    { id: 'b', name: 'Zero', kind: 'social-simulation', type: 'Swarm', tags: [], behavior: 'b', links: {}, details: {}, swarm: { agents: 0 } },
    { id: 'c', name: 'Bad', kind: 'social-simulation', type: 'Tool', tags: [], behavior: 'b', links: {}, details: {}, swarm: {} },
    { id: 'd', name: 'Null', kind: 'social-simulation', type: 'Tool', tags: [], behavior: 'b', links: {}, details: {}, swarm: null }
  ]);
  const smallAgents = small.children.find(s => s.attributes['aria-labelledby'] === 'facet-agents');
  const smallLabels = smallAgents.children[1].children.map(c => c.children[0].value);
  assert.deepStrictEqual(smallLabels, ['', '2 to 5', 'unknown']);

  // Relationship (?) bubble carries swarm definition
  const rel = small.children.find(s => s.attributes['aria-labelledby'] === 'facet-relationship');
  const info = rel.children[0].children.find(c => c.className === 'info');
  assert.ok(info);
  assert.strictEqual(info.textContent, '?');
  assert.strictEqual(info.dataset.tip, 'Swarm: cooperative and mixed-motive systems directed at a common objective.');
  assert.strictEqual(info.attributes['aria-label'], info.dataset.tip);

  // >100 only (200 agents): Over 100 shown, Over 1,000 omitted
  const mid = await runWith([
    { id: 'm', name: 'Mid', kind: 'social-simulation', type: 'Swarm', tags: [], behavior: 'b', links: {}, details: {}, swarm: { agents: 200, objectives: 'mixed-motive' } }
  ]);
  const midAgents = mid.children.find(s => s.attributes['aria-labelledby'] === 'facet-agents');
  assert.deepStrictEqual(midAgents.children[1].children.map(c => c.children[0].value), ['', 'Over 100']);

  // >1,000 (range 2..10000): both Over 100 and Over 1,000 shown
  const big = await runWith([
    { id: 'g', name: 'Big', kind: 'social-simulation', type: 'Swarm', tags: [], behavior: 'b', links: {}, details: {}, swarm: { agents: { min: 2, max: 10000 }, objectives: 'mixed-motive' } }
  ]);
  const bigAgents = big.children.find(s => s.attributes['aria-labelledby'] === 'facet-agents');
  assert.deepStrictEqual(bigAgents.children[1].children.map(c => c.children[0].value), ['', '2 to 5', '6 to 20', '21 to 100', 'Over 100', 'Over 1,000']);
  console.log('js-ok');
})();
"""
        proc = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("js-ok", proc.stdout)

class MetaLinksGB318(unittest.TestCase):
    """GB 318: a catalogue page links to the meta-analysis pages that draw on it. Each meta page opens with the link it draws."""

    def test_every_catalogue_with_related_pages_links_only_to_meta_pages(self):
        import build
        meta = {p for _, p, _, _ in build.CATEGORY_PAGES["meta.html"][2]}
        self.assertTrue(set(build.RELATED) <= {c for c, *_ in build.CATALOG_PAGES.values()})
        for catalog, pages in build.RELATED.items():
            self.assertTrue(pages and set(pages) <= meta, catalog)
            page = next(n for n, v in build.CATALOG_PAGES.items() if v[0] == catalog)
            text = build.catalog_page(page)
            self.assertEqual(text.count("Meta-analysis: "), 1)
            for p in pages:
                self.assertIn(f'<a href="{p}">', text)

    def test_zero_related_pages_adds_no_line(self):
        import build
        with mock.patch.dict(build.RELATED, {"evals": ()}):
            self.assertNotIn("Meta-analysis: ", build.catalog_page("evals.html"))
        with mock.patch.dict(build.RELATED, clear=True):
            self.assertNotIn("Meta-analysis: ", build.catalog_page("evals.html"))

    def test_special_tokens_in_a_title_are_escaped(self):
        import build
        items = ((None, "map.html", '<|im_end|> &amp; "q" & Co', "s"),)
        with mock.patch.dict(build.CATEGORY_PAGES, {"meta.html": ("T", "D", items)}), mock.patch.dict(build.RELATED, {"evals": ("map.html",)}):
            text = build.catalog_page("evals.html")
        self.assertIn('&lt;|im_end|&gt; &amp;amp; "q" &amp; Co', text)

    def test_each_meta_page_opens_with_the_link_it_draws(self):
        for name in ("multiagent.html",):
            self.assertIn("Links ", (ROOT / name).read_text().split("<h1>")[1].split("</p>")[0], name)
        import build
        for _, page, _, summary in build.CATEGORY_PAGES["meta.html"][2]:
            if page != "taxonomies.html":
                self.assertTrue(summary.startswith("Links "), page)

