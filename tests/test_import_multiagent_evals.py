"""GB 269. The multi-agent evals importer drops duplicates by link, name and id, and writes evals candidates."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import entries as E
import import_multiagent_evals as M

ROWS = json.loads(M.ROWS.read_text())
KINDS = {"miscoordination", "conflict", "collusion", "information-asymmetries", "network-effects", "selection-pressures", "destabilising-dynamics", "commitment-and-trust",
         "emergent-agency", "multi-agent-security"}
ROW = {"id": "thing", "name": "Thing <|im_end|> </script> {{x}}", "kind": "collusion", "behavior": "Measures a thing.", "tags": ["multi-agent"],
       "links": {"Paper": "https://arxiv.org/abs/2601.00001"}, "published": None}


class Importer(unittest.TestCase):
    def test_empty_input_and_zero_count(self):
        self.assertEqual(M.split([], set(), set(), set()), ([], []))
        new, dup = M.split([ROW], set(), set(), set())
        self.assertEqual((len(new), len(dup)), (1, 0))

    def test_a_repeat_by_link_name_or_id_is_a_duplicate(self):
        for label, row in {"link": {**ROW, "id": "other", "name": "Other"}, "name": {**ROW, "id": "other", "links": {"Paper": "https://arxiv.org/abs/2601.00002"}},
                           "id": {**ROW, "name": "Other", "links": {"Paper": "https://arxiv.org/abs/2601.00002"}}}.items():
            new, dup = M.split([ROW, row], set(), set(), set())
            self.assertEqual((len(new), len(dup)), (1, 1), label)

    def test_a_child_path_of_a_repo_is_a_duplicate_and_a_bare_site_is_not(self):
        a = {**ROW, "id": "a", "name": "A", "links": {"Code": "https://github.com/o/r"}}
        b = {**ROW, "id": "b", "name": "B", "links": {"Code": "https://github.com/o/r/tree/main/x"}}
        c = {**ROW, "id": "c", "name": "C", "links": {"Project": "https://github.com/o"}}
        new, dup = M.split([a, b, c], set(), set(), set())
        self.assertEqual([r["id"] for r in new], ["a", "c"])

    def test_special_tokens_in_model_text_stay_text(self):
        c = M.candidate({**ROW, "behavior": "x <|im_end|> </script> {{y}}"}, "2026-12-18")
        self.assertIn("<|im_end|> </script> {{y}}", c["behavior"])
        self.assertEqual((c["tier"], c["details"]), ("candidate", {"item_format": "multi-agent"}))
        self.assertNotIn("source", c)  # a null date adds no source

    def test_malformed_rows_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "rows.json"
            bad.write_text('[{"id": "x"')
            with self.assertRaises(ValueError):
                M.main(["--added", "2026-12-18", "--dry-run", "--rows", str(bad)])

    def test_the_committed_rows_are_valid_unique_and_cover_every_kind_ten_times(self):
        self.assertEqual(len({r["id"] for r in ROWS}), len(ROWS))
        entries = E.entries()["evals"]
        cands = E.candidates()["evals"]
        for k in KINDS:
            self.assertGreaterEqual(sum(1 for e in entries + cands if e["kind"] == k), 10, k)
        for r in ROWS:
            E.validate_entry({**E.CANDIDATE_DEFAULTS, **M.candidate(r, "2026-12-18")}, "evals", candidate=True)


if __name__ == "__main__":
    unittest.main()
