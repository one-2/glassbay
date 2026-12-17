import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from entries import ROOT


class CommunityMock(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "community-mock.json").read_text())

    def test_marked_as_mock(self):
        self.assertIn("MOCK", self.data["_note"])
        self.assertIn("Mock / sample data", (ROOT / "community.js").read_text())

    def test_keys_name_real_entries_and_data_is_well_formed(self):
        for key, item in self.data.items():
            if key == "_note":
                continue
            catalog, entry_id = key.split("/")
            self.assertTrue((ROOT / "catalogs" / catalog / f"{entry_id}.json").exists(), key)
            self.assertTrue(item["comments"] or item["testimony"], key)  # an empty entry would show a bare label
            for c in item["comments"] + item["testimony"]:
                self.assertTrue(c["text"].strip() and c["who"].startswith("Sample"), (key, c))
            for t in item["testimony"]:  # agents must give a source for every quote
                self.assertTrue(t["source"].startswith("https://example.com/"), (key, t))

    def test_llms_txt_tells_agents_to_read_only_and_cite(self):
        text = (ROOT / "llms.txt").read_text()
        self.assertIn("## Testimony search", text)
        self.assertIn("Give a source link for every quote", text)
        self.assertIn("Post nothing, contact nobody", text)

    def test_build_ships_the_files(self):
        import build
        self.assertIn("community.js", build.PAGES)
        self.assertIn("community-mock.json", build.PAGES)


if __name__ == "__main__":
    unittest.main()
