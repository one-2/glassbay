import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_server
from entries import entries

GROUPS = entries()
DATA = {"entries": {name: [dict(e) for e in group] for name, group in GROUPS.items()}}


class Search(unittest.TestCase):
    def test_name_match_ranks_first(self):
        first = local_server.search(DATA, "llama guard 3")[0]
        self.assertIn("llama", first["name"].lower())

    def test_every_term_must_match(self):
        self.assertEqual(local_server.search(DATA, "llama zzzznotaword"), [])

    def test_filters_and_limit(self):
        hits = local_server.search(DATA, "", catalog="guardrails", tag="vLLM", limit=2)
        self.assertTrue(0 < len(hits) <= 2)
        self.assertTrue(all(h["catalog"] == "guardrails" and "vLLM" in h["tags"] for h in hits))

    def test_tags_are_counted(self):
        top = local_server.tags(DATA)[0]
        self.assertGreater(top["count"], 1)


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), local_server.make_handler(DATA))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as reply:
            return json.load(reply)

    def post(self, path, body):
        request = urllib.request.Request(self.base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as reply:
            return json.load(reply)

    def test_root_lists_counts(self):
        self.assertEqual(self.get("/")["counts"]["evals"], len(DATA["entries"]["evals"]))

    def test_entry_and_missing_entry(self):
        entry = DATA["entries"]["evals"][0]
        self.assertEqual(self.get(f"/entry/evals/{entry['id']}")["name"], entry["name"])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/entry/evals/nope")
        self.assertEqual(caught.exception.code, 404)

    def test_bad_limit_is_400(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get("/search?limit=x")
        self.assertEqual(caught.exception.code, 400)

    def test_validate(self):
        entry = GROUPS["evals"][0]
        self.assertTrue(self.post("/validate?catalog=evals", entry)["valid"])
        self.assertFalse(self.post("/validate?catalog=evals", {**entry, "kind": "nope"})["valid"])


if __name__ == "__main__":
    unittest.main()
