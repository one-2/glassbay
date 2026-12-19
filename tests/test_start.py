import re
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build

ROOT = Path(__file__).resolve().parent.parent


class StartPage(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "start.html").read_text()
        self.rows = re.findall(r"<li><span class=\"label\">.*?</li>", self.text, re.S)

    def test_built_and_linked(self):
        self.assertIn("start.html", build.PAGES)
        self.assertIn('href="start.html"', (ROOT / "about.html").read_text())

    def test_rows(self):
        self.assertGreaterEqual(len(self.rows), 1)  # zero rows would fail
        for row in self.rows:
            self.assertRegex(row, r'href="https://[^"\s<>{}|]+"')  # well-formed absolute link
            self.assertIn("not vetted", row)  # demo mark on every list
            self.assertNotIn("{{", row)
            self.assertNotIn("<|", row)

    def test_balanced_and_demo_warning(self):
        for tag in ("ul", "li", "a"):
            self.assertEqual(len(re.findall(rf"<{tag}[ >]", self.text)), len(re.findall(rf"</{tag}>", self.text)), tag)
        self.assertIn("This is a demo", self.text)


if __name__ == "__main__":
    unittest.main()
