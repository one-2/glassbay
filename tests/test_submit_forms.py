"""GB 253: each catalogue page links to its own issue form, and each form labels its issue."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / ".github" / "ISSUE_TEMPLATE"


class SubmitForms(unittest.TestCase):
    def test_every_catalogue_page_has_a_form_and_link(self):
        self.assertEqual(len(build.CATALOG_PAGES), 9)
        for page, (key, title, _, _) in build.CATALOG_PAGES.items():
            form = (TEMPLATES / f"submit-{key}.yml").read_text()
            self.assertIn(f'labels: ["submission", "catalog:{key}"]', form)
            self.assertIn(f"name: Submit to {title}", form)
            self.assertEqual(len(re.findall(r"required: true", form)), 2)
            html = build.catalog_page(page)
            self.assertIn(f"issues/new?template=submit-{key}.yml", html)

    def test_no_stray_form(self):
        keys = {v[0] for v in build.CATALOG_PAGES.values()}
        found = {p.stem[len("submit-"):] for p in TEMPLATES.glob("submit-*.yml")}
        self.assertEqual(found, keys)   # zero extra forms, zero missing forms


if __name__ == "__main__":
    unittest.main()
