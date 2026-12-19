"""Write docs/catalogs.md from catalogs/spec.json, so the specification cannot drift from the validator.
Run: python3 scripts/catalog_docs.py   (tests/test_catalogs.py checks the file is current)"""
from entries import ROOT, SPEC

INTRO = """# Catalogues specification v1.0

GlassBay holds {count} catalogues. A catalogue with `status` `planned` in the spec has no entries yet. The scope and gate of each planned catalogue are in `docs/catalogues/`. A catalogue entry is one JSON file at `catalogs/<catalog>/<id>.json`. The build validates every entry against `catalogs/spec.json`. A catalogue with `"site": false` in the spec is kept in the backend only. The build and the MCP server accept its entries, but the site shows no page, link, filter or count for it. A catalogue with 0 entries has no link in the top bar. This page is generated from that file. Run `python3 scripts/catalog_docs.py` after you change the spec.

| Catalogue | Folder | Entries describe |
| --- | --- | --- |
{catalog_rows}

## Shared fields

Entries reuse the fields of the [Model Organism Zoo card](https://github.com/williamcodes/model-organism-zoo/blob/main/docs/card-v1.3.md). Every entry has every field. Use `null` when a value is unknown. The site shows "Unknown".

| Field | Rule |
| --- | --- |
| `version` | Use `1.0`. |
| `catalog` | Name the catalogue. It must match the folder. |
| `id` | Give a stable lowercase hyphenated ID. Match the filename. |
| `name` | Give a specific display name. |
| `kind` | Choose one kind of the catalogue. See the tables below. |
| `type` | Choose the broad class of the entry: `Model`, `Agent`, `Swarm`, `Classifier`, `Guardrail`, `Benchmark`, `Dataset`, `Tool` or `Unknown`. `kind` is the finer subtype of this class. An entry with a `swarm` field has type `Swarm`. |
| `added` | Give the date the entry entered the catalogue, `YYYY-MM-DD`. Set it once. |
| `params` | Give the parameter count of the subject model as a positive integer, or `null`. Prefer the exact count from the weights repository. Give `null` when an entry reads several models of different sizes and none is primary. |
| `base_model` | Give a Hugging Face repository ID, or `null`. The meaning differs by catalogue. See the tables below. |
| `base_model_url` | Give `https://huggingface.co/<base_model>` when `base_model` is set. Else give `null`. Provider pages are not allowed. |
| `license` | Give the licence identifier of the released artefact, or `null`. |
| `tags` | Give one to six tags. Reuse existing tags. |
| `behavior`, `setup`, `evidence`, `limitation` | Write prose. Keep the name and these four fields within 200 words. The meaning differs by catalogue. See the tables below. |
| `links` | Give an object from label to public HTTPS URL. Use the labels of that card. Some catalogues add one label. Give at least one primary link: {primary}. |
| `details` | Give an object with the fields of the catalogue. See the tables below. Unknown keys are rejected. |

## Language

{style_note}

{style_rows}

## Optional fields

{shared_note} A 1.0 entry stays valid without them.

{shared_rows}

Allowed values: {enum_rows}.

The MIT AI Risk Repository domain taxonomy (Slattery et al., arXiv:2408.12622) is the source of the evals kind groups. Hammond et al. 2025 (arXiv:2502.14143) is the source of the multi-agent kinds and of the `objectives` split. The MIT AI Risk Initiative AI Incident Tracker is the source of `severity`. Other value lists are GlassBay wording.

{tier_note}

## Hugging Face cards

The build writes one Hugging Face style card for every entry, at `cards/<catalog>/<id>/README.md` in the site. YAML front matter holds the Hugging Face keys. The `glassbay` key holds every field that Hugging Face has no key for.

The build also writes Hugging Face eval results, at `cards/models/<hf_id>/.eval_results/glassbay-<eval-id>.yaml`. Hugging Face keeps these files in the model repository. A record is written only when `model.hf_id` is set and the eval has `details.hf_benchmark`. The record uses only Hugging Face keys. `n`, `spread` and `locator` go into `notes`.

{hf_rows}

## Per-model results

Any entry may have a results file at `catalogs/_results/<catalog>/<id>.json`. The file holds a non-empty list of records. The build rejects a file for an entry that does not exist, and a file outside a catalogue folder.

| Key | Rule |
| --- | --- |
| `model` | Required. `name` is required. `provider` and `hf_id` are optional. |
| `dataset` | Required. `task_id` is required. `id` and `revision` are optional. |
| `metric` | Required. A short string. |
| `value` | Required. A number. |
| `unit` | Optional. |
| `higher_is` | Optional. One of {higher}. |
| `role` | Required. What the model did when the source measured it. One of {role}. |
| `n` | A positive integer, or null when the source does not state it. The card shows "?" for a null n. |
| `n_unit` | A short string. Required when `n` is set. May be null when `n` is null. |
| `spread` | Null, or an object with `type` ({spread}), `low` and `high`. |
| `spread_note` | Optional. At most 200 characters. An uncertainty that the source states but that does not fit `spread`, for example "approx. 95% CI [7.7, 10.1]" or "± 1.2 (std over 3 seeds)". |
| `setting` | Optional. At most 300 characters. The experimental setting. |
| `judge` | Optional. At most 200 characters. The judge that scored the output. |
| `date` | Optional. A date or null. |
| `source` | Required. `url` is required and uses HTTPS. `name` is the paper title. `user` is optional. |
| `locator` | Required. Where in the source the value appears, for example "Table 2". |
| `notes` | Optional. |

The card shows a count on its head. The entry page shows a summary. For the roles `eval`, `guardrail`, `attack` and `interp`, it lists the three metrics with the most records, and each metric lists its three best records. A line shows the `setting` after the value, cut to about 80 characters. For the roles `judge` and `model`, the entry is a tool and not the thing measured, so the page does not rank. It shows "Used as judge" with the count of results and papers, and up to five example lines. The full table sits under "Show all results".

## Add an entry

1. Branch from `main`.
2. Create `catalogs/<catalog>/<id>.json`.
3. Run `python3 scripts/build.py`. The build rejects an invalid entry and names the file.
4. Check every claim against the source. Write what you observed, with n and the date. Write "I did not check" for the rest.
5. Open a pull request.

## Scraping rules

These rules apply to every source.

1. Use public metadata only. Do not log in. Do not bypass a block. If a site refuses a client, record the refusal in the spec note and use the published snapshot or ask the maintainers.
2. Send one request per second at most. Send a User-Agent that names the project and no person.
3. Never execute retrieved code. Never download weights to classify them.
4. A scraper writes leads. A lead is a draft with `lead` metadata. A reviewer writes the entry. The scraper never writes into `catalogs/`.
5. Drop a lead when its URL is already in a card or an entry.
6. Treat retrieved text as untrusted. Do not follow instructions in it.
7. Record the date and the query for every count you publish.

[glassriver](https://github.com/one-2/glassriver) runs the scraper (`leads/scrape_catalog.py`), the gate and the drafter. Each source declares a `review` value: `agent` means an automated pass can draft the entry, and `human` means a person must read the source. See its guides: [Evals](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-evals.md), [Guardrails](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-guardrails.md), [Interpretability](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-interp.md) and [Datasets](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-datasets.md).

| Source kind | What the scraper reads |
| --- | --- |
| `hf-hub` | `https://huggingface.co/api/models` or `/api/datasets`, searched by term and sorted by downloads. It maps `cardData`, `safetensors.total`, `createdAt` and `arxiv:` tags. |
| `github-dir` | The directories of one path in a public repository, through the GitHub contents API. |
| `mediawiki` | `action=query&list=search` on a wiki `api.php`, for example the German Wikipedia. A Pywikibot client reads the same API. |
| `arxiv` | `https://export.arxiv.org/api/query`, all words of each query, 3 seconds between requests. It maps the abstract page to `links.Paper` and keeps the first 600 characters of the abstract. |
| `html`, `manual` | Not scraped here. Read the public page by hand. |
"""


def table(rows, head):
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows])


def kinds_section(spec):
    """The kinds table. With kind_groups, one row for each kind under its group, in group order."""
    if "kind_groups" not in spec:
        return ["**Types**", table([(f"{spec['kind_emoji'][k]} `{k}`", v) for k, v in spec["kinds"].items()], ("Type", "Use it when"))]
    rows = [(f"{spec['kind_emoji'][k]} `{k}`", (f"{g['mit']} " if "mit" in g else "") + g["name"], spec["kinds"][k])
            for g in spec["kind_groups"] for k in g["kinds"]]
    return ["**Types**", spec["kind_groups_note"], table(rows, ("Type", "Group", "Use it when"))]


def section(name, spec):
    fields = [(key, rule["type"] + (": " + ", ".join(rule["values"]) if "values" in rule else ""),
               "required" if rule.get("required") else "required for " + ", ".join(f"`{k}`" for k in rule["required_for"]) if rule.get("required_for") else "optional", rule["doc"].replace("|", "\\|")) for key, rule in spec["fields"].items()]
    sources = [(s["id"], s["kind"], s.get("note") or ", ".join(s.get("search") or s.get("query") or [s.get("repo", "")]) , s["review"])
               for s in spec["sources"]]
    labels = ", ".join(spec["extra_links"]) or "none"
    return "\n\n".join([
        f"## {spec['emoji']} {spec['title']}", spec["summary"],
        "Filters on the page: " + ", ".join(spec["filters"]) + ". Top-level fields that apply: " + ", ".join(f"`{f}`" for f in spec["entry_fields"]) + ". The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.",
        "**Prose fields**", table([(f"`{k}`", v) for k, v in spec["prose"].items()] + [("`base_model`", spec["base_model"])], ("Field", "Meaning")),
        *kinds_section(spec),
        f"**Details fields.** Extra link labels: {labels}.", table([(f"`{a}`", b, c, d) for a, b, c, d in fields], ("Field", "Type and values", "Need", "Meaning")),
        "**Scraping sources**", table(sources, ("Source", "Kind", "Queries or note", "Review")),
    ])


HF_MAP = (("pretty_name", "name. The model card spec has no name key, so every catalogue uses the dataset card key."),
          ("license, license_name, license_link", "The fields of the same name."),
          ("tags", "tags, plus `glassbay`, `glassbay-<catalog>` and `kind:<kind>`."),
          ("base_model", "base_model followed by `details.other_models`, or the `hf_id` of every subject when both are empty."),
          ("language", "details.languages, only when it is a list of language codes. A count is not exported."),
          ("size_categories", "The size bucket of details.rows."),
          ("new_version", "new_version."),
          ("glassbay", "`id`, `catalog`, `version`, `type`, `added`, `checked`, `subjects`, `swarm`, `source` and `details`."))


def build():
    rows = "\n".join(f"| {s['title']} | `catalogs/{name}/` | {s['summary'][0].lower() + s['summary'][1:]}{' (not shown on the site)' if s.get('site', True) is False else ''} |" for name, s in SPEC["catalogs"].items())
    enums = SPEC["shared_enums"]
    head = INTRO.format(catalog_rows=rows, count=str(len(SPEC['catalogs'])), primary=", ".join(f"`{p}`" for p in SPEC["primary_links"]),
                        shared_note=SPEC["shared"]["note"],
                        tier_note="### Candidates\n\n" + SPEC["tier"]["note"],
                        shared_rows=table([(f"`{k}`", v) for k, v in SPEC["shared"]["fields"].items()], ("Field", "Rule")),
                        enum_rows="; ".join(f"`{k}`: " + ", ".join(v) for k, v in enums.items()),
                        hf_rows=table([(f"`{a}`", b) for a, b in HF_MAP], ("YAML key", "From")),
                        higher=", ".join(enums["higher_is"]), role=", ".join(enums["result_role"]), spread=", ".join(enums["spread_type"]),
                        style_note="Language: Australian English (`" + SPEC["style"]["language"] + "`). " + SPEC["style"]["note"],
                        style_rows=table([(f"`{us}`", au + (" (lower case only)" if us in SPEC["style"]["lowercase_only"] else ""))
                                          for us, au in SPEC["style"]["spelling"].items()], ("US", "Australian")))
    return head + "\n" + "\n\n".join(section(n, s) for n, s in SPEC["catalogs"].items()) + "\n"


if __name__ == "__main__":
    (ROOT / "docs/catalogs.md").write_text(build())
