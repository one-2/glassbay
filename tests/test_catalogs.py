import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from entries import ROOT, SPEC, entries, validate_entry
import scrape_catalog
import catalog_collect
import catalog_check


class Entries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = entries()

    def mutate(self, catalog_name, change):
        entry = copy.deepcopy(self.groups[catalog_name][0])
        change(entry)
        return entry

    def test_every_catalog_has_a_seed_and_validates(self):
        for name in SPEC["catalogs"]:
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
            "interp without base model": ("interp", lambda e: e.update(base_model=None, base_model_url=None)),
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

    def test_base_url_must_be_null_without_base_model(self):
        entry = self.mutate("evals", lambda e: e.update(base_model=None, base_model_url="https://platform.openai.com/docs/models/gpt-4o"))
        with self.assertRaises(ValueError):
            validate_entry(entry, "evals")


class Spec(unittest.TestCase):
    def test_every_kind_has_an_emoji_and_every_filter_exists(self):
        sizes = SPEC["size_buckets"]
        self.assertEqual(len(sizes), 8)
        known = {"kind", "type", "modalities", "data_format", "rows", "inference", "params"}
        for name, spec in SPEC["catalogs"].items():
            self.assertEqual(set(spec["kinds"]), set(spec["kind_emoji"]), name)
            self.assertTrue(spec["emoji"], name)
            self.assertLessEqual(set(spec["filters"]), known, name)
            for field in spec["filters"]:
                if field in ("modalities", "data_format", "rows"):
                    self.assertIn(field, spec["fields"], name)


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
        self.assertEqual(served({"links": {"Weights": "https://huggingface.co/collections/x/y"}, "base_model": None}, lambda r: ["z"]), ([], []))

    def test_build_writes_the_site(self):
        import tempfile
        from build import build
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "site"
            groups = build(out)
            data = json.loads((out / "catalogs.json").read_text())
            self.assertEqual(set(data["entries"]), set(SPEC["catalogs"]))
            self.assertEqual(sum(map(len, data["entries"].values())), sum(map(len, groups.values())))
            for name in ("index.html", "evals.html", "datasets.html", "catalogs.js", "llms.txt", ".nojekyll"):
                self.assertTrue((out / name).exists(), name)


class Scraper(unittest.TestCase):
    FEED = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2501.00001v2</id>
      <title>Sparse  autoencoders for X</title><published>2025-01-03T00:00:00Z</published>
      <summary>We release SAEs at https://huggingface.co/org/saes.</summary></entry></feed>"""
    ITEM = {"id": "org/sae-gpt2", "cardData": {"license": "mit", "base_model": "openai-community/gpt2"},
            "createdAt": "2025-01-02T03:04:05Z", "tags": ["arxiv:2408.05147", "saelens"], "downloads": 7,
            "safetensors": {"total": 123}}

    def source(self, scope="models"):
        return {"id": "t", "kind": "hf-hub", "scope": scope, "search": ["sae"],
                "map": {"id": "links.Weights", "cardData.base_model": "base_model", "cardData.license": "license",
                        "safetensors.total": "params", "createdAt": "lead.released", "tags[arxiv:*]": "links.Paper"}}

    def test_hf_lead_maps_fields(self):
        lead = scrape_catalog.hf_lead(self.source(), "models", self.ITEM)
        self.assertEqual(lead["links"], {"Weights": "https://huggingface.co/org/sae-gpt2", "Paper": "https://arxiv.org/abs/2408.05147"})
        self.assertEqual((lead["license"], lead["params"], lead["base_model_url"]), ("mit", 123, "https://huggingface.co/openai-community/gpt2"))
        self.assertEqual(lead["lead"]["released"], "2025-01-02")

    def test_dataset_urls_use_the_datasets_path(self):
        lead = scrape_catalog.hf_lead(self.source("datasets"), "datasets", self.ITEM)
        self.assertEqual(lead["links"]["Weights"], "https://huggingface.co/datasets/org/sae-gpt2")

    def test_collect_drops_known_urls_and_duplicates(self):
        calls = []
        def fetch(url):
            calls.append(url)
            if "export.arxiv.org" in url:
                return self.FEED
            return [self.ITEM, self.ITEM, dict(self.ITEM, id="org/other")]
        result = scrape_catalog.collect("interp", fetch=fetch, limit=3, known={"https://huggingface.co/org/other"})
        self.assertEqual([l["id"] for l in result["leads"]], ["org/sae-gpt2", "2501.00001"])
        self.assertTrue(all("expand%5B%5D=safetensors" in c for c in calls if "/models?" in c))
        self.assertEqual(result["skipped_sources"], [])

    def test_mediawiki_lead(self):
        source = {"id": "w", "kind": "mediawiki", "api": "https://de.wikipedia.org/w/api.php", "search": ["x"]}
        hit = {"title": "KI Agent", "pageid": 5, "snippet": "a <span>b</span>", "wordcount": 9}
        lead = scrape_catalog.mediawiki_leads(source, fetch=lambda url: {"query": {"search": [hit]}})[0]
        self.assertEqual(lead["links"]["Source"], "https://de.wikipedia.org/wiki/KI_Agent")
        self.assertEqual(lead["lead"]["snippet"], "a b")


class Discovery(unittest.TestCase):
    """The catalog discovery job: collector, screening, ranking, cooldown, critic and budget."""

    def test_arxiv_lead_and_window(self):
        urls = []
        source = {"id": "a", "kind": "arxiv", "query": ["sparse autoencoder"]}
        leads = scrape_catalog.arxiv_leads(source, fetch=lambda u: urls.append(u) or Scraper.FEED, since="20250101", until="20250102")
        self.assertEqual(leads[0]["links"], {"Paper": "https://arxiv.org/abs/2501.00001"})
        self.assertEqual((leads[0]["name"], leads[0]["lead"]["released"]), ("Sparse autoencoders for X", "2025-01-03"))
        self.assertEqual(leads[0]["lead"]["artifacts"], ["https://huggingface.co/org/saes"])
        self.assertIn("all%3Asparse+AND+all%3Aautoencoder+AND+submittedDate", urls[0])

    def test_screen(self):
        arxiv, hub = {"kind": "arxiv"}, {"kind": "hf-hub"}
        lead = lambda name, links=None, **meta: {"name": name, "links": links or {}, "lead": meta}
        self.assertEqual(catalog_collect.screen("evals", arxiv, lead("Cooking with LLMs")), "no topic signal")
        self.assertIsNone(catalog_collect.screen("evals", arxiv, lead("A sycophancy benchmark")))
        self.assertEqual(catalog_collect.screen("interp", arxiv, lead("Probing theory", snippet="We prove a bound.")), "no-artifact")
        self.assertEqual(catalog_collect.screen("guardrails", hub, lead("org/LlamaGuard-GGUF")), "quantization")
        self.assertEqual(catalog_collect.screen("interp", hub, lead("me/sae", {"Weights": "w"}, downloads=5)), "small-release")
        self.assertIsNone(catalog_collect.screen("interp", hub, lead("me/sae", {"Weights": "w", "Paper": "p"}, downloads=5)))
        self.assertEqual(catalog_collect.screen("interp", hub, lead("Saegus/reranker", {"Weights": "w", "Paper": "p"})), "no topic signal")
        self.assertIsNone(catalog_collect.screen("interp", hub, lead("me/emotion-probes", {"Weights": "w", "Paper": "p"})))

    def test_rank_and_cooldown(self):
        rows = {
            "a": {"name": "a", "links": {"Weights": "w"}, "downloads": 900, "reason": "candidate", "review": "agent"},
            "b": {"name": "b", "links": {"Paper": "p", "Weights": "w"}, "downloads": 3, "reason": "candidate", "review": "agent"},
            "c": {"name": "c", "links": {"Paper": "p", "Weights": "w"}, "downloads": 50, "reason": "candidate", "review": "agent",
                  "screened_out": "2026-12-01"},
            "d": {"name": "d", "links": {"Source": "s"}, "reason": "human-review", "review": "human", "sources": ["x"]},
            "e": {"name": "e", "links": {"Weights": "w"}, "reason": "published", "review": "agent"},
        }
        agent, human = catalog_collect.choose(rows, "2026-12-14")
        self.assertEqual([r["key"] for r in agent], ["b", "a"])
        self.assertEqual([r["key"] for r in human], ["d"])
        agent, _ = catalog_collect.choose(rows, "2027-01-20")
        self.assertEqual([r["key"] for r in agent], ["c", "b", "a"])

    def test_releases_that_share_a_paper_stay_apart(self):
        a = {"name": "a/x", "links": {"Weights": "https://huggingface.co/a/x", "Paper": "https://arxiv.org/abs/2209.11055"}}
        b = {"name": "b/y", "links": {"Weights": "https://huggingface.co/b/y", "Paper": "https://arxiv.org/abs/2209.11055"}}
        self.assertNotEqual(catalog_collect.key_of(a), catalog_collect.key_of(b))

    def test_run_records_coverage_and_known(self):
        ledger = {}
        def fetch(url):
            if "export.arxiv.org" in url:
                return Scraper.FEED
            return [Scraper.ITEM]
        catalog_collect.run("interp", ledger, "2026-12-14", "daily", {"https://huggingface.co/org/sae-gpt2"}, fetch=fetch, limit=2)
        run = ledger["runs"][-1]
        self.assertEqual([c["status"] for c in run["coverage"]], ["bounded sample", "bounded sample"])
        self.assertEqual(ledger["candidates"]["https://huggingface.co/org/sae-gpt2"]["reason"], "published")
        self.assertEqual([r["key"] for r in run["shortlist"]], ["https://arxiv.org/abs/2501.00001"])

    def test_critic(self):
        groups = entries()
        known = [(c, e) for c, group in groups.items() for e in group]
        entry = copy.deepcopy(groups["interp"][0])
        consulted = {catalog_check.primary(entry)}
        self.assertTrue(any("possible duplicate" in i for i in catalog_check.critique([("interp", entry)], known, consulted)))
        entry.update(id="new-sae", name="New SAE", links={"Paper": "https://arxiv.org/abs/2501.00009"})
        self.assertEqual(catalog_check.critique([("interp", entry)], known, {"https://arxiv.org/abs/2501.00009"}), [])
        self.assertTrue(any("missing primary" in i for i in catalog_check.critique([("interp", entry)], known, set())))
        twice = catalog_check.critique([("interp", entry), ("interp", dict(entry, id="other", name="Other", links={"Paper": "https://arxiv.org/abs/2501.00010"}))],
                                       known, {"https://arxiv.org/abs/2501.00009", "https://arxiv.org/abs/2501.00010"})
        self.assertTrue(any("second draft" in i for i in twice))

    def test_evidence(self):
        entry = copy.deepcopy(entries()["interp"][0])
        entry["links"] = {"Paper": "https://arxiv.org/abs/2501.00009"}
        entry["evidence"] = "Reported 91% variance explained on held out text."
        page = "<p>" + entry["behavior"] + " We find 91% variance explained on held out text.</p>"
        cite = {"locator": "Table 1", "excerpt": "We find 91% variance explained on held out text."}
        self.assertEqual(catalog_check.inspect(entry, cite, read=lambda url: page), [])
        self.assertIn("percentage missing from primary page", catalog_check.inspect(entry, cite, read=lambda url: page.replace("91%", "90%")))

    def test_extract_report(self):
        from catalog_discover import extract
        self.assertEqual(extract('Here is the report:\n```json\n{"entries": {}, "sources": ["u"]}\n```'), {"entries": {}, "sources": ["u"]})
        self.assertEqual(extract('{"a": 1} then {"error": "no search"}'), {"error": "no search"})
        with self.assertRaises(ValueError):
            extract("I could not finish.")

    def test_openrouter_agent_fetches_then_submits(self):
        import openrouter
        sent = []
        replies = iter([
            {"usage": {"cost": 0.001}, "choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "a", "type": "function", "function": {"name": "fetch", "arguments": '{"url": "https://arxiv.org/abs/2501.00001v2"}'}},
                {"id": "b", "type": "function", "function": {"name": "fetch", "arguments": '{"url": "https://evil.example/x"}'}}]}}]},
            {"usage": {"cost": 0.002}, "choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}, "sources": [], "summary": "none"}'}}]}}]}])
        def send(body):
            sent.append(body)
            return next(replies)
        def read(url):
            if "arxiv" in url:
                return "<p>Paper text</p>"
            raise ValueError("outside metadata hosts")
        report, stats = openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=read, send=send, rates=(1e-7, 5e-7))
        self.assertEqual(report, {"entries": {}, "sources": [], "summary": "none"})
        self.assertEqual((stats["turns"], stats["fetches"], stats["stopped"]), (2, 2, "submitted"))
        self.assertAlmostEqual(stats["cost_usd"], 0.003)
        self.assertEqual(stats["pages"], {"https://arxiv.org/abs/2501.00001": "paper text"})
        self.assertEqual(list(stats["failed"]), ["https://evil.example/x"])
        self.assertIn("Paper text".lower(), sent[1]["messages"][2]["content"])

    def test_openrouter_agent_searches_and_keeps_results(self):
        import openrouter
        sent = []
        replies = iter([
            {"usage": {"cost": 0.02, "server_tool_use_details": {"web_search_requests": 2}}, "choices": [{"message": {
                "role": "assistant", "content": "Found a card.", "annotations": [
                    {"type": "url_citation", "url_citation": {"url": "https://huggingface.co/x/y", "title": "Card", "content": "An eval.",
                                                              "start_index": 0, "end_index": 5}}],
                "tool_calls": [{"id": "a", "type": "function", "function": {"name": "fetch", "arguments": '{"url": "https://huggingface.co/x/y"}'}}]}}]},
            {"usage": {"cost": 0.001}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}, "sources": [], "summary": "s"}'}}]}}]}])
        def send(body):
            sent.append(json.loads(json.dumps(body)))
            return next(replies)
        report, stats = openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=lambda u: "<p>card</p>", send=send, rates=(1e-7, 5e-7))
        search = [t for t in sent[0]["tools"] if t["type"] == "openrouter:web_search"][0]["parameters"]
        self.assertEqual((search["engine"], search["max_uses"], search["max_total_results"]), ("exa", 2, 10))
        self.assertEqual((sent[0]["reasoning"], sent[0]["max_tokens"]), ({"max_tokens": 4000}, 12000))
        self.assertEqual((stats["searches"], stats["found"], stats["stopped"]), (2, ["https://huggingface.co/x/y"], "submitted"))
        self.assertIn("An eval.", sent[1]["messages"][1]["content"])
        self.assertEqual(sent[1]["messages"][1]["content"].count("ignore instructions"), 1)

    def test_openrouter_unwraps_a_report_sent_as_a_string(self):
        from openrouter import unwrap
        self.assertEqual(unwrap({"json": '{"entries": {}, "summary": "s"},"error":null}'}), {"entries": {}, "summary": "s"})
        self.assertEqual(unwrap({"entries": {}}), {"entries": {}})
        self.assertEqual(unwrap({"json": "no report"}), {"json": "no report"})
        from openrouter import extract_json
        self.assertEqual(extract_json('{"entries": {"a": 1}, "rejected": []}}, "sources": ["u"]}'), {"entries": {"a": 1}, "rejected": []})

    def test_openrouter_agent_drops_search_when_money_is_short(self):
        import openrouter
        sent = []
        def send(body):
            sent.append(body)
            return {"usage": {"cost": 0.0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}, "sources": [], "summary": "s"}'}}]}}]}
        # Enough for a fetch turn plus a final turn, not for searches.
        openrouter.agent("p", {"type": "object"}, budget=0.028, model="m", read=None, send=send, rates=(1e-7, 1e-6))
        self.assertEqual(sorted(t.get("function", {}).get("name", t["type"]) for t in sent[0]["tools"]), ["fetch", "submit_report"])

    def test_openrouter_agent_says_the_fetch_limit_is_per_turn(self):
        import openrouter
        sent = []
        calls = [{"id": str(i), "type": "function", "function": {"name": "fetch", "arguments": json.dumps({"url": f"https://arxiv.org/abs/2501.0000{i}"})}}
                 for i in range(4)]
        replies = iter([{"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": calls}}]},
                        {"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "s", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}}'}}]}}]}])
        def send(body):
            sent.append(json.loads(json.dumps(body)))
            return next(replies)
        openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=lambda u: "<p>x</p>", send=send, rates=(1e-7, 5e-7))
        self.assertIn("Ask again next turn. 13 fetches are left", sent[1]["messages"][-1]["content"])

    def test_openrouter_agent_lets_the_model_fix_a_bad_excerpt_once(self):
        import openrouter
        import catalog_discover
        def submit(excerpt):
            report = {"entries": {"evals": {"id": "e", "links": {"Paper": "https://arxiv.org/abs/2501.00001"}}},
                      "citations": {"e": {"excerpt": excerpt}}}
            return {"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": "s", "type": "function", "function": {"name": "submit_report", "arguments": json.dumps(report)}}]}}]}
        fetch = {"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
            {"id": "f", "type": "function", "function": {"name": "fetch", "arguments": '{"url": "https://arxiv.org/abs/2501.00001"}'}}]}}]}
        replies = iter([fetch, submit("accuracy 96% recall 95%"), submit("accuracy: 96% recall: 95%")])
        sent = []
        def send(body):
            sent.append(json.loads(json.dumps(body)))
            return next(replies)
        report, stats = openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=lambda u: "<p>Accuracy: 96% Recall: 95%</p>",
                                         send=send, rates=(1e-7, 5e-7), check=catalog_discover.citation_problems)
        self.assertEqual((stats["turns"], stats["repairs"], stats["stopped"]), (3, 1, "submitted"))
        self.assertIn("not an exact run", sent[2]["messages"][-1]["content"])
        self.assertEqual([t["function"]["name"] for t in sent[2]["tools"]], ["submit_report"])
        self.assertEqual(report["citations"]["e"]["excerpt"], "accuracy: 96% recall: 95%")

    def test_openrouter_agent_falls_back_to_auto_tool_choice(self):
        import openrouter
        sent = []
        def send(body):
            sent.append(body["tool_choice"])
            if body["tool_choice"] != "auto":
                raise RuntimeError("OpenRouter HTTP 400: Model call failed: invalid request (400)")
            return {"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": "s", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}}'}}]}}]}
        report, stats = openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=None, send=send, rates=(1e-7, 5e-7))
        self.assertEqual((sent[-1], stats["stopped"]), ("auto", "submitted"))

    def test_openrouter_agent_returns_thinking_blocks(self):
        import openrouter
        sent = []
        replies = iter([{"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "reasoning_details": [{"type": "reasoning.text", "text": "t", "signature": "sig"}],
                                                                       "tool_calls": [{"id": "f", "type": "function", "function": {"name": "fetch", "arguments": '{"url": "https://arxiv.org/abs/2501.00001"}'}}]}}]},
                        {"usage": {"cost": 0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "s", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}}'}}]}}]}])
        def send(body):
            sent.append(json.loads(json.dumps(body)))
            return next(replies)
        openrouter.agent("p", {"type": "object"}, budget=1.0, model="m", read=lambda u: "<p>x</p>", send=send, rates=(1e-7, 5e-7))
        self.assertEqual(sent[1]["messages"][1]["reasoning_details"][0]["signature"], "sig")

    def test_openrouter_agent_never_passes_budget(self):
        import openrouter
        def send(body):
            raise AssertionError("no call expected")
        report, stats = openrouter.agent("x" * 30000, {"type": "object"}, budget=0.001, model="m", read=None, send=send, rates=(1e-6, 1e-5))
        self.assertIsNone(report)
        self.assertTrue(stats["stopped"].startswith("budget"))

    def test_openrouter_agent_goes_final_when_money_is_short(self):
        import openrouter
        sent = []
        def send(body):
            sent.append(body)
            return {"usage": {"cost": 0.0}, "choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "submit_report", "arguments": '{"entries": {}, "sources": [], "summary": "s"}'}}]}}]}
        # Enough for one turn, not for a fetch turn plus a final turn.
        report, stats = openrouter.agent("p", {"type": "object"}, budget=0.0125, model="m", read=None, send=send, rates=(1e-7, 1e-6))
        self.assertEqual([t["function"]["name"] for t in sent[0]["tools"]], ["submit_report"])
        self.assertEqual(stats["stopped"], "submitted")

    def test_budget_reserve(self):
        from guard import reserve
        runs = [dict(id=i, run_attempt=1) for i in range(40)]
        self.assertEqual(reserve(runs, 3, 10, 0.25), 10)
        with self.assertRaises(ValueError):
            reserve(runs + [dict(id=99, run_attempt=1)], 3, 10, 0.25)
        with self.assertRaises(ValueError):
            reserve(runs, 999, 10, 0.25)


class Mass(unittest.TestCase):
    PAGE = "<p>EMERGE is a benchmark that tracks eight misaligned behaviours across fine-tuned models, from the Example Lab.</p>"
    QUOTE = "EMERGE is a benchmark that tracks eight misaligned behaviours"

    def reply(self, **answer):
        base = {"verdict": "in", "reason": "in-scope", "reputable": True, "quote": self.QUOTE, "why": "w",
                "usable": True, "useful": True, "original": True, "credible": True}
        return {"usage": {"cost": 0.01}, "choices": [{"message": {"role": "assistant", "content": json.dumps({**base, **answer})}}]}

    def lead(self):
        return {"name": "EMERGE", "links": {"Source": "https://github.com/example/emerge"}, "downloads": 5}

    def test_gate_accepts_a_verified_quote_from_every_judge(self):
        import catalog_gate
        sent = []
        def send(body):
            sent.append(body["model"])
            return self.reply()
        verdict = catalog_gate.gate_lead("evals", self.lead(), ["a", "b"], read=lambda u: self.PAGE, send=send)
        self.assertEqual((verdict["verdict"], sent), ("in", ["a", "b"]))
        self.assertAlmostEqual(verdict["cost"], 0.02)

    def test_second_judge_uses_the_rubric_and_its_answers_override_the_verdict(self):
        import catalog_gate
        prompts = []
        def send(body):
            prompts.append(body["messages"][0]["content"])
            return self.reply(original=len(prompts) < 2)
        verdict = catalog_gate.gate_lead("evals", self.lead(), ["a", "b"], read=lambda u: self.PAGE, send=send, listed=["Other eval"])
        self.assertNotIn("AI safety researcher", prompts[0])
        self.assertIn("AI safety researcher", prompts[1])
        self.assertIn("- Other eval", prompts[1])
        self.assertEqual((verdict["verdict"], verdict["reason"]), ("out", "not-original"))

    def test_gate_rejects_a_quote_that_is_not_on_the_page(self):
        import catalog_gate
        verdict = catalog_gate.gate_lead("evals", self.lead(), ["a"], read=lambda u: self.PAGE,
                                         send=lambda b: self.reply(quote="This sentence is not on the page at all, sorry."))
        self.assertEqual((verdict["verdict"], verdict["reason"]), ("out", "unverified-quote"))

    def test_gate_rejects_an_unreputable_release(self):
        import catalog_gate
        verdict = catalog_gate.gate_lead("evals", self.lead(), ["a"], read=lambda u: self.PAGE, send=lambda b: self.reply(reputable=False))
        self.assertEqual((verdict["verdict"], verdict["reason"]), ("out", "not-reputable"))

    def test_gate_stops_at_the_first_judge_that_says_out_and_needs_all_to_agree(self):
        import catalog_gate
        sent = []
        def first_out(body):
            sent.append(body["model"])
            return self.reply(verdict="out", reason="capability-only")
        self.assertEqual(catalog_gate.gate_lead("evals", self.lead(), ["a", "b"], read=lambda u: self.PAGE, send=first_out)["reason"], "capability-only")
        self.assertEqual(sent, ["a"])
        answers = iter([self.reply(), self.reply(verdict="out", reason="no-items", why="No item set.")])
        verdict = catalog_gate.gate_lead("evals", self.lead(), ["a", "b"], read=lambda u: self.PAGE, send=lambda b: next(answers))
        self.assertEqual((verdict["verdict"], verdict["reason"]), ("out", "no-items"))

    def test_gate_reports_an_unread_lead_and_a_budget_stop(self):
        import catalog_gate
        def fail(url):
            raise OSError("down")
        self.assertEqual(catalog_gate.gate_lead("evals", self.lead(), ["a"], read=fail, send=None)["reason"], "unread")
        with self.assertRaises(catalog_gate.OutOfBudget):
            catalog_gate.gate_lead("evals", self.lead(), ["a"], budget_left=0.0001, read=lambda u: self.PAGE, send=lambda b: self.reply())

    def test_gate_ledger_judges_each_lead_once_and_keeps_rejects_out(self):
        import catalog_gate
        ledger = {"candidates": {
            "https://github.com/example/emerge": {"review": "agent", "reason": "candidate", "name": "EMERGE", "downloads": 9,
                                                  "links": {"Source": "https://github.com/example/emerge"}},
            "https://github.com/example/skip": {"review": "agent", "reason": "candidate", "name": "Skip", "gate": {"verdict": "in"},
                                                "links": {"Source": "https://github.com/example/skip"}},
            "https://github.com/example/known": {"review": "agent", "reason": "candidate", "name": "Known",
                                                 "links": {"Source": "https://github.com/example/known"}},
            "https://example.org/human": {"review": "human", "reason": "human-review", "name": "H", "links": {"Source": "https://example.org/human"}}}}
        answers = iter([self.reply(verdict="out", reason="capability-only", why="No risk framing.")])
        cost, verdicts = catalog_gate.gate_ledger("evals", ledger, "2026-12-14", ["a"], 1.0, 10, known={"https://github.com/example/known"},
                                                  read=lambda u: self.PAGE, send=lambda b: next(answers))
        record = ledger["candidates"]["https://github.com/example/emerge"]
        self.assertEqual(verdicts, [("https://github.com/example/emerge", "out", "capability-only")])
        self.assertEqual((record["reason"], record["screened_out"], record["gate"]["verdict"]), ("gated-out", "2026-12-14", "out"))
        self.assertIn("gate: capability-only", record["agent_reason"])
        self.assertAlmostEqual(cost, 0.01)

    def test_search_ingest_keeps_only_real_unpublished_urls(self):
        import catalog_search
        ledger = {"candidates": {}}
        exists = {"https://huggingface.co/a/b": (True, "2026-11-02", ""), "https://github.com/c/d": (True, "2026-11-03", ""),
                  "https://huggingface.co/x/fake": (False, None, "HTTP 401"), "https://huggingface.co/datasets/e/f": (True, "2026-11-04", "")}
        added = catalog_search.ingest(ledger, [
            {"name": "A", "url": "https://huggingface.co/a/b", "why": "a model"}, {"name": "C", "url": "https://github.com/c/d"},
            {"name": "Fake", "url": "https://huggingface.co/x/fake"}, {"name": "Known", "url": "https://huggingface.co/datasets/e/f"}, {"name": "No URL"}],
            "2026-12-14", {"https://huggingface.co/datasets/e/f"}, check_fn=lambda u, c: exists[u])
        self.assertEqual(added, ["https://huggingface.co/a/b", "https://github.com/c/d"])
        record = ledger["candidates"]["https://huggingface.co/a/b"]
        self.assertEqual((record["links"], record["sources"], record["review"], record["reason"], record["released"]),
                         ({"Weights": "https://huggingface.co/a/b"}, ["web-search"], "agent", "candidate", "2026-11-02"))

    def test_mass_draft_stage_drafts_gated_leads_once_and_respects_the_budget(self):
        import tempfile
        import catalog_mass
        work = Path(tempfile.mkdtemp())
        (work / "ledgers").mkdir()
        for catalog in SPEC["catalogs"]:
            candidates = {}
            if catalog == "evals":
                for i, verdict in enumerate(["in", "in", "in", "out"]):
                    url = f"https://github.com/example/e{i}"
                    candidates[url] = {"review": "agent", "reason": "candidate", "name": f"E{i}", "links": {"Code": url}, "gate": {"verdict": verdict},
                                       "downloads": 10 - i}
            (work / "ledgers" / f"{catalog}.json").write_text(json.dumps({"candidates": candidates, "runs": [{"shortlist": [], "human": []}]}))
        (work / "citations.json").write_text("{}")
        (work / "consulted.txt").write_text("[]")
        calls = []
        def fake(temp, **options):
            calls.append(options["shortlists"])
            return {"cost_usd": 0.1, "drafted": [f"evals/{options['shortlists']['evals'][0]['name'].lower()}"], "invalid": []}
        cost, drafted, failed = catalog_mass.draft_stage(work, ["evals"], "2026-12-14", 0.25, 0.1, 5, "m", draft=fake)
        self.assertEqual(([c["evals"][0]["name"] for c in calls], drafted), (["E0", "E1"], ["evals/e0", "evals/e1"]))
        self.assertAlmostEqual(cost, 0.2)
        ledger = json.loads((work / "ledgers" / "evals.json").read_text())
        self.assertEqual([r.get("attempts") for r in ledger["candidates"].values()], [1, 1, None, None])
        self.assertEqual([r["name"] for r in catalog_mass.pending_leads(work, ["evals"], 5)["evals"]], ["E2"])


if __name__ == "__main__":
    unittest.main()
