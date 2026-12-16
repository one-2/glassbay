import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mcp_server
from entries import entries

DATA = {"entries": entries()}


def rpc(method, params=None, ident=1):
    return mcp_server.handle(DATA, {"jsonrpc": "2.0", "id": ident, "method": method, "params": params or {}})


def tool(name, **args):
    reply = rpc("tools/call", {"name": name, "arguments": args})["result"]
    return json.loads(reply["content"][0]["text"]), reply["isError"]


class Mcp(unittest.TestCase):
    def test_initialize_and_list(self):
        self.assertEqual(rpc("initialize")["result"]["serverInfo"]["name"], "glassbay")
        names = {t["name"] for t in rpc("tools/list")["result"]["tools"]}
        self.assertEqual(names, {"search", "get_entry", "list_tags", "validate_entry", "propose_entry"})

    def test_notification_has_no_reply(self):
        self.assertIsNone(mcp_server.handle(DATA, {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_read_tools(self):
        hit, bad = tool("search", q="actbench", limit=3)
        self.assertFalse(bad)
        self.assertEqual(hit[0]["id"], "actbench")
        self.assertEqual(tool("get_entry", catalog="evals", id="actbench")[0]["name"], "ActBench")
        self.assertGreater(tool("list_tags")[0][0]["count"], 1)
        self.assertTrue(tool("get_entry", catalog="evals", id="nope")[1])

    def test_validate_and_dry_run(self):
        entry = DATA["entries"]["evals"][0]
        self.assertEqual(tool("validate_entry", catalog="evals", entry=entry)[0], {"valid": True})
        bad = tool("validate_entry", catalog="evals", entry={})[0]
        self.assertFalse(bad["valid"])
        self.assertEqual(tool("propose_entry", catalog="evals", entry=entry, dry_run=True)[0], {"valid": True, "dry_run": True})
        self.assertFalse(tool("propose_entry", catalog="evals", entry={}, dry_run=True)[0]["valid"])

    def test_unknown(self):
        self.assertIn("error", rpc("tools/call", {"name": "x"}))
        self.assertIn("error", rpc("nope"))


if __name__ == "__main__":
    unittest.main()
