"""GB 162: the gap analysis links risk categories to entries, and marks every inferred link."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from entries import SPEC  # noqa: E402
from safety_map import GAP_MAX, KIND_MAP, UNMAPPED_SHOWN, build_map  # noqa: E402

CATALOGS = SPEC["catalogs"]


def entry(id, kind="other", tags=(), details=None, name=None):
    return {"id": id, "name": name or id, "kind": kind, "tags": tags if tags is None or isinstance(tags, str) else list(tags), "details": details}


def risk(data, kind):
    return next(r for g in data["groups"] for r in g["risks"] if r["kind"] == kind)


class SafetyMap(unittest.TestCase):
    def test_empty_input_gives_every_group_and_no_links(self):
        data = build_map({}, CATALOGS)
        self.assertEqual(len(data["groups"]), len(CATALOGS["evals"]["kind_groups"]))
        self.assertEqual(data["catalogues"], {})
        self.assertTrue(all(not r["links"] for g in data["groups"] for r in g["risks"]))

    def test_zero_entries_in_a_catalogue_counts_zero(self):
        data = build_map({"evals": [], "guardrails": []}, CATALOGS)
        self.assertEqual(data["catalogues"]["guardrails"], {"title": "Guardrails", "page": None, "total": 0, "field": 0, "reached": 0, "unmapped_n": 0, "unmapped": []})

    def test_field_match_beats_a_keyword_match_and_unmatched_entries_stay_visible(self):
        entries = {"evals": [entry("e", kind="collusion")],
                   "mitigations": [entry("m", tags=["Sabotage", "AI control"], details={"threat": ["collusion"]}), entry("x", tags=["unrelated"])]}
        data = build_map(entries, CATALOGS)
        self.assertEqual([(l["id"], l["basis"]) for l in risk(data, "collusion")["links"]["mitigations"]], [("m", "field")])
        self.assertEqual([(l["id"], l["basis"]) for l in risk(data, "scheming")["links"]["mitigations"]], [("m", "keyword")])
        self.assertEqual(data["catalogues"]["mitigations"]["unmapped"], [{"id": "x", "name": "x"}])
        self.assertEqual(data["catalogues"]["mitigations"]["reached"], 1)
        self.assertEqual(data["catalogues"]["mitigations"]["field"], 1)

    def test_model_organisms_are_counted_by_kind_not_listed(self):
        orgs = [entry("o", kind="multi-agent-collusion"), entry("m", kind="markets-and-competition"), entry("n", kind="markets-and-competition"),
                entry("b", kind="baselines"), entry("z", kind="not-a-kind")]
        data = build_map({"modelorgs": orgs}, CATALOGS, {"modelorgs": "modelorgs.html"})
        self.assertEqual(risk(data, "collusion")["counts"]["modelorgs"], [{"kind": "multi-agent-collusion", "n": 1}])
        group = {g["key"]: g for g in data["groups"]}
        self.assertEqual(group["7.6"]["counts"]["modelorgs"], [{"kind": "markets-and-competition", "n": 2}])
        self.assertEqual(group["Other"]["counts"]["modelorgs"], [{"kind": "baselines", "n": 1}])
        self.assertFalse(any("modelorgs" in h["links"] for g in data["groups"] for h in [g, *g["risks"]]))
        summary = data["catalogues"]["modelorgs"]
        self.assertEqual((summary["reached"], summary["unmapped_n"], summary["page"]), (4, 1, "modelorgs.html"))

    def test_every_model_organism_kind_in_the_spec_is_mapped_and_unmapped_list_is_capped(self):
        self.assertEqual(set(KIND_MAP["modelorgs"]), set(CATALOGS["modelorgs"]["kinds"]))
        holders = {g.get("mit", "Other") for g in CATALOGS["evals"]["kind_groups"]} | set(CATALOGS["evals"]["kinds"])
        self.assertLessEqual(set(KIND_MAP["modelorgs"].values()), holders)
        data = build_map({"guardrails": [entry(f"u{i}") for i in range(UNMAPPED_SHOWN + 5)]}, CATALOGS)
        summary = data["catalogues"]["guardrails"]
        self.assertEqual((summary["unmapped_n"], len(summary["unmapped"])), (UNMAPPED_SHOWN + 5, UNMAPPED_SHOWN))

    def test_malformed_fields_do_not_raise(self):
        bad = [entry("a", tags=None, details="text"), {"id": "b", "name": "b"}, entry("c", tags="collusion", details={"threat": 5, "scope": "all"}),
               entry("d", details={"threat": "collusion", "scope": [3, None]})]
        data = build_map({"incidents": bad, "taxonomies": bad}, CATALOGS)
        self.assertEqual(data["catalogues"]["incidents"]["total"], 4)
        self.assertEqual([l["id"] for l in risk(data, "collusion")["links"]["incidents"]], ["c", "d"])

    def test_scope_links_a_taxonomy_to_its_group_and_all_to_every_group(self):
        tax = [entry("t", details={"scope": ["multi-agent"]}), entry("u", details={"scope": ["all"]})]
        data = build_map({"taxonomies": tax}, CATALOGS)
        by_group = {g["key"]: [(l["id"], l["basis"]) for l in g["links"].get("taxonomies", [])] for g in data["groups"]}
        self.assertEqual(by_group["7.6"], [("t", "scope"), ("u", "scope")])
        self.assertEqual(by_group["7.1"], [("u", "scope")])

    def test_special_tokens_in_names_pass_through_as_data(self):
        name = "<|im_end|></script><b>{{x}} \" 'q'"
        data = build_map({"evals": [entry("a<b>", kind="deception", name=name)]}, CATALOGS)
        link = risk(data, "deception")["links"]["evals"][0]
        self.assertEqual(link["name"], name)
        self.assertEqual(json.loads(json.dumps(data, ensure_ascii=False)), data)

    def test_real_catalogues_every_eval_is_on_the_map_and_counts_add_up(self):
        from entries import entries
        groups = entries()
        data = build_map(groups, CATALOGS)
        for catalog, summary in data["catalogues"].items():
            self.assertEqual(summary["total"], len(groups[catalog]), catalog)
            self.assertEqual(summary["reached"] + summary["unmapped_n"], summary["total"], catalog)
            self.assertLessEqual(len(summary["unmapped"]), UNMAPPED_SHOWN, catalog)
            self.assertLessEqual(summary["field"], summary["reached"], catalog)
        self.assertEqual(data["catalogues"]["evals"]["reached"], len(groups["evals"]))
        for g in data["groups"]:
            for holder in [g, *g["risks"]]:
                for links in holder["links"].values():
                    self.assertTrue(all(l["basis"] in ("field", "scope", "keyword") and l["why"] for l in links))

    def test_build_writes_the_map_data_and_page(self):
        import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "_site"
            build.build(out)
            self.assertTrue(json.loads((out / "data" / "map.json").read_text())["groups"])
            page = (out / "map.html").read_text()
            self.assertIn('src="map.js?v=', page)
            self.assertIn("'__BUILD__'", (ROOT / "map.js").read_text())
            self.assertNotIn("__BUILD__", (out / "map.js").read_text())
            self.assertIn("map.html", (out / "sitemap.xml").read_text())


if __name__ == "__main__":
    unittest.main()


class MapPageGB216(unittest.TestCase):
    """GB 216 items 10 and 16. Source checks only. The 390 and 1280 px browser checks are in the PR."""

    def test_every_risk_kind_is_an_evaluations_kind(self):
        # The count link is evals.html?kind=<risk kind>. A kind that the spec lacks would open an empty list.
        data = build_map({}, CATALOGS)
        kinds = CATALOGS["evals"]["kinds"]
        self.assertEqual([r["kind"] for g in data["groups"] for r in g["risks"] if r["kind"] not in kinds], [])

    def test_map_script_has_one_gap_list_and_no_per_list_none_line(self):
        text = (ROOT / "map.js").read_text()
        self.assertNotIn("None catalogued", text)
        self.assertIn("'Gaps'", text)
        self.assertIn("'?kind=' + kind", text)


class GapSplitGB268(unittest.TestCase):
    """GB 268: a risk with no checked entry is "not catalogued yet" when candidates link to it, else a real gap."""

    def test_pending_counts_candidates_per_risk_and_catalogue(self):
        cands = {"mitigations": [entry("c1", tags=["Collusion"]), entry("c2", tags=["collusion"]), entry("c3", tags=["x"])]}
        data = build_map({"mitigations": []}, CATALOGS, None, cands)
        self.assertEqual(risk(data, "collusion")["pending"], {"mitigations": 2})
        self.assertEqual(risk(data, "scheming")["pending"], {})
        self.assertFalse(risk(data, "collusion")["links"])

    def test_empty_zero_and_malformed_candidates(self):
        self.assertNotIn("pending", risk(build_map({}, CATALOGS), "collusion"))
        self.assertNotIn("pending", risk(build_map({}, CATALOGS, None, {}), "collusion"))
        self.assertEqual(risk(build_map({}, CATALOGS, None, {"evals": []}), "collusion").get("pending", {}), {})
        bad = {"guardrails": [entry("a", tags=None, details="text"), entry("b", tags="collusion", details={"threat": 5})]}
        self.assertEqual(risk(build_map({}, CATALOGS, None, bad), "collusion")["pending"], {"guardrails": 1})

    def test_special_tokens_in_candidate_text_stay_data(self):
        cands = {"mitigations": [entry("t", name='</script>"\n,x', tags=["collusion"])]}
        data = build_map({}, CATALOGS, None, cands)
        self.assertEqual(json.loads(json.dumps(data))["groups"], data["groups"])

    def test_page_exports_with_a_status_column(self):
        text = (ROOT / "map.js").read_text()
        self.assertIn("'not catalogued yet'", text)
        self.assertIn("'real gap'", text)
        self.assertIn('src="export.js"', (ROOT / "map.html").read_text())


class MatrixAndGapsGB319(unittest.TestCase):
    """GB 319: the matrix reads risk["n"]. The gap list holds only risks with at most GAP_MAX checked evaluations."""

    def test_empty_input_has_no_gaps_and_zero_counts(self):
        data = build_map({}, CATALOGS)
        self.assertEqual((data["gaps"], data["gap_max"]), ([], GAP_MAX))
        self.assertTrue(all(h["n"] == {} for g in data["groups"] for h in [g, *g["risks"]]))

    def test_zero_checked_evaluations_is_a_gap_and_two_is_not(self):
        evals = [entry("a", kind="collusion"), entry("b", kind="collusion"), entry("c", kind="conflict")]
        data = build_map({"evals": evals}, CATALOGS, None, {"evals": [entry("d", kind="network-effects")]})
        gaps = {g["kind"]: g for g in data["gaps"]}
        self.assertNotIn("collusion", gaps)
        self.assertEqual(gaps["conflict"], {"kind": "conflict", "n": 1, "pending": 0})
        self.assertEqual(gaps["network-effects"], {"kind": "network-effects", "n": 0, "pending": 1})
        self.assertNotIn("other", gaps)
        self.assertNotIn("suite", gaps)
        self.assertEqual([g["n"] for g in data["gaps"]], sorted(g["n"] for g in data["gaps"]))

    def test_n_adds_links_and_entry_kind_counts_and_ignores_malformed_fields(self):
        entries = {"evals": [entry("e", kind="collusion")], "modelorgs": [entry("o", kind="multi-agent-collusion"), entry("p", kind=None)],
                   "guardrails": [entry("g", tags=None, details="text"), entry("h", tags="collusion", details={"threat": 5})]}
        data = build_map(entries, CATALOGS)
        self.assertEqual(risk(data, "collusion")["n"], {"evals": 1, "modelorgs": 1, "guardrails": 1})

    def test_special_tokens_in_names_stay_data(self):
        data = build_map({"evals": [entry("t", kind="collusion", name='</script>"{{x}}\n')]}, CATALOGS)
        self.assertEqual(json.loads(json.dumps(data)), data)
        self.assertEqual(risk(data, "collusion")["links"]["evals"][0]["name"], '</script>"{{x}}\n')

    def test_page_draws_the_matrix_before_the_gaps_and_the_list(self):
        text = (ROOT / "map.js").read_text()
        self.assertLess(text.index("map-matrix"), text.index("'Gaps'"))
        self.assertLess(text.index("'Gaps'"), text.index("'Entries by risk category'"))
