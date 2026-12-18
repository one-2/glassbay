"""Check the build output, the results table fields and the MCP tool outputs against the shared contract.

The contract is contract/glassbay.schema.json in one-2/glassriver. glassriver/contract.py writes it.
Set GLASSBAY_CONTRACT to its path. The default is the file in ../glassriver. Without the file, the test skips.
It needs the jsonschema package (pip install 'jsonschema>=4,<5').
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CONTRACT = Path(os.environ.get("GLASSBAY_CONTRACT") or ROOT.parent / "glassriver/contract/glassbay.schema.json")
# The scripts of the results tables (Grid.js) and of their export. In both, `r` is one result record.
TABLE_SCRIPTS = ("results-viewer.js", "export.js")


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CONTRACT.is_file():
            raise unittest.SkipTest(f"No contract file at {CONTRACT}")
        try:
            import jsonschema
        except ImportError:
            if os.environ.get("CI"):
                raise
            raise unittest.SkipTest("Install jsonschema to run the contract check")
        import build
        import local_server
        import mcp_server
        cls.jsonschema, cls.mcp = jsonschema, mcp_server
        cls.schema = json.loads(CONTRACT.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            build.build(Path(tmp) / "site")
            cls.data = local_server.load(str(Path(tmp) / "site/catalogs.json"))

    def errors(self, value, name):
        checker = self.jsonschema.Draft202012Validator({"$ref": "#/$defs/" + name, "$defs": self.schema["$defs"]})
        return [f"{e.json_path}: {e.message[:200]}" for e in checker.iter_errors(value)]

    def matches(self, value, name, label=""):
        self.assertEqual(self.errors(value, name)[:10], [], label or name)

    def call(self, tool, **arguments):
        reply = self.mcp.handle(self.data, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                            "params": {"name": tool, "arguments": arguments}})["result"]
        out = json.loads(reply["content"][0]["text"])
        self.matches(out, "error_output" if reply["isError"] else self.schema["x-mcp-tools"][tool], f"MCP tool {tool}")
        return out, reply["isError"]

    def test_build_output(self):
        self.matches(self.data, "catalogs", "_site/catalogs.json")

    def test_check_rejects_a_renamed_field(self):
        entry = copy.deepcopy(self.data["entries"]["evals"][0])
        entry["title"] = entry.pop("name")
        self.assertTrue(self.errors(entry, "entry"))

    def test_entry_fields_are_in_the_contract(self):
        from entries import FIELDS, SPEC
        entry = self.schema["$defs"]["entry"]
        self.assertEqual(sorted((FIELDS | set(SPEC["shared"]["fields"])) - set(entry["properties"])), [], "fields that the contract lacks")
        self.assertEqual(sorted(set(entry["required"]) - FIELDS - {"inference", "inference_base"}), [], "fields that glassbay lacks")

    def test_contract_enums_are_in_the_spec(self):
        """Glassbay must accept every value that the contract lets glassriver write."""
        from entries import SPEC
        result = self.schema["$defs"]["result"]["properties"]
        for name, values in (("result_role", result["role"]["enum"]), ("higher_is", result["higher_is"]["enum"]),
                             ("spread_type", result["spread"]["properties"]["type"]["enum"])):
            self.assertEqual(sorted(set(values) - set(SPEC["shared_enums"][name])), [], name)

    def test_results_tables_read_only_contract_fields(self):
        fields = self.schema["$defs"]["result"]["properties"]
        # results.js and catalogs.js add `entry` ({key, name}) to each record.
        # scripts/results_norm.py (PR 199) adds `raw` and `flag` to data/results.json only, not to the contract. scripts/verified.py (GB 271) adds `verified` ({date}) to data/ files only.
        known = {**fields, "entry": {"properties": {"key": {}, "name": {}}},
                 "raw": {"properties": {"metric": {}, "value": {}, "unit": {}}}, "flag": {}, "verified": {"properties": {"date": {}}}}
        for script in TABLE_SCRIPTS:
            reads = re.findall(r"\br\.(\w+)(?:\.(\w+))?", (ROOT / script).read_text())
            self.assertTrue(reads, script)
            for field, part in reads:
                self.assertIn(field, known, f"{script} reads r.{field}")
                if part and "properties" in known[field]:
                    self.assertIn(part, known[field]["properties"], f"{script} reads r.{field}.{part}")

    def test_mcp_tool_list(self):
        reply = self.mcp.handle(self.data, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(sorted(t["name"] for t in reply["result"]["tools"]), sorted(self.schema["x-mcp-tools"]))

    def test_mcp_read_tools(self):
        for catalog, group in self.data["entries"].items():
            self.call("search", catalog=catalog, limit=100)
            self.call("list_tags", catalog=catalog)
            for entry in group:
                self.assertFalse(self.call("get_entry", catalog=catalog, id=entry["id"])[1])
        self.assertTrue(self.call("search", q="safety")[0])
        self.assertTrue(self.call("get_entry", catalog="evals", id="no-such-entry")[1])

    def test_mcp_draft_tools(self):
        draft = json.loads(next((ROOT / "catalogs/evals").glob("*.json")).read_text())
        for tool, extra in (("validate_entry", {}), ("propose_entry", {"dry_run": True})):
            self.assertTrue(self.call(tool, catalog="evals", entry=draft, **extra)[0]["valid"])
            self.assertFalse(self.call(tool, catalog="evals", entry={}, **extra)[0]["valid"])


if __name__ == "__main__":
    unittest.main()
