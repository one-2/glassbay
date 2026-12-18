"""GB 250. The Inspect Evals importer: empty input, zero tasks, malformed YAML, special tokens in text, and the dedupe."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import entries as E
import import_inspect_evals as II


def clone(root, evals):
    """A fake inspect_evals clone: {folder: yaml text}."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    (root / "register").mkdir()
    for folder, text in evals.items():
        (root / "src/inspect_evals" / folder).mkdir(parents=True)
        (root / "src/inspect_evals" / folder / "eval.yaml").write_text(text)


class Importer(unittest.TestCase):
    def run_import(self, evals, extra=("--all",)):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        clone(root / "ie", evals)
        out = root / "out"
        with mock.patch.object(II, "FOLDER", out), mock.patch("builtins.print") as shown:
            II.main([str(root / "ie"), "--added", "2026-12-18", *extra])
        return sorted(out.glob("*.json")) if out.exists() else [], shown.call_args[0][0]

    def test_empty_clone_adds_nothing(self):
        files, line = self.run_import({})
        self.assertEqual(files, [])
        self.assertIn("found 0  duplicate 0  added 0", line)

    def test_listing_with_zero_tasks_omits_inspect_tasks(self):
        files, line = self.run_import({"zero": "title: Zero Thing\ndescription: Does a thing.\ntasks: []\n"})
        self.assertIn("added 1", line)
        self.assertNotIn("inspect_tasks", E.json.loads(files[0].read_text())["details"])

    def test_malformed_yaml_raises(self):
        with self.assertRaises(Exception):
            self.run_import({"bad": "title: [unclosed\ntasks: ["})

    def test_special_tokens_stay_data(self):
        files, _ = self.run_import({"tok": "title: 'Tok <|im_end|> </script>'\ndescription: 'Text {{x}} <|im_start|>.'\ntasks:\n  - name: tok\n"})
        entry = E.json.loads(files[0].read_text())
        self.assertIn("<|im_end|>", entry["name"])
        self.assertEqual(entry["tier"], "candidate")

    def test_same_paper_different_eval_is_added(self):
        text = "title: Same\ndescription: A.\narxiv: https://arxiv.org/abs/2401.00001v2\ntasks:\n  - name: same\n"
        files, line = self.run_import({"a": text, "b": text.replace("name: same", "name: other").replace("title: Same", "title: Other")})
        self.assertEqual(len(files), 2)
        self.assertIn("duplicate 0", line)

    def test_capability_listing_is_left_unless_all(self):
        text = "title: Plain Quiz\ndescription: A.\ntasks:\n  - name: plain\n"
        files, line = self.run_import({"plain": text}, ())
        self.assertEqual(files, [])
        self.assertIn("added 0  left 1", line)
        files, _ = self.run_import({"plain": text})
        self.assertEqual(len(files), 1)

    def test_same_name_in_one_run_is_a_duplicate(self):
        text = "title: Same\ndescription: A.\ntasks:\n  - name: same\n"
        files, line = self.run_import({"a": text, "b": text.replace("name: same", "name: other")})
        self.assertEqual(len(files), 1)
        self.assertIn("duplicate 1", line)


if __name__ == "__main__":
    unittest.main()
