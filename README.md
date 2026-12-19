# GlassBay

Nine catalogues for AI safety research. Each has a page on the site. The [home page](https://www.stelliott.online/glassbay/) shows entry counts, the most downloaded entries and the most cited sources, and searches all catalogues.

| Page | Catalogue key | Holds |
| --- | --- | --- |
| [Evaluations](https://www.stelliott.online/glassbay/evals.html) | `evals` | Benchmarks and test suites that measure alignment-relevant behaviour |
| [Control](https://www.stelliott.online/glassbay/control.html) | `control` | Guardrails, monitors, protocols and runtime limits that flag or limit unsafe inputs, outputs or agent actions |
| [Interpretability](https://www.stelliott.online/glassbay/interp.html) | `interp` | Released SAEs, transcoders, crosscoders, probes, steering vectors and circuits |
| [Datasets](https://www.stelliott.online/glassbay/datasets.html) | `incidents` | Incident, transcript and audit datasets that involve models or agent swarms |
| [Environments](https://www.stelliott.online/glassbay/environments.html) | `environments` | Environments and simulators that run several AI agents together, for example games, markets and social simulations. |
| [Training](https://www.stelliott.online/glassbay/training.html) | `training` | Methods that change a model during training so that it resists or avoids bad behaviour. |
| [Taxonomies](https://www.stelliott.online/glassbay/taxonomies.html) | `taxonomies` | Threat models and risk taxonomies for AI systems. |
| [Model cards](https://www.stelliott.online/glassbay/modelcards.html) | `modelcards` | Model cards and system cards that developers publish, with the safety evaluations that each card reports. |
| [Model organisms](https://www.stelliott.online/glassbay/modelorgs.html) | `modelorgs` | Models and agent swarms that researchers built or prompted to show a misaligned behaviour. Taken from the Model Organism Zoo. |

The [gap analysis](https://www.stelliott.online/glassbay/map.html) starts from the risk categories (Evals kinds, grouped by MIT AI Risk Repository subdomain) and lists the linked entries from the other catalogues. `scripts/safety_map.py` derives the links from existing fields and marks inferred links.

The [Model Organism Zoo](https://modelorganismzoo.com/) is the source of the `modelorgs` catalogue. The other catalogues started there and moved here on 2026-12-14.

## Data

Each entry is one JSON file at `catalogs/<catalog>/<id>.json`. The [specification](docs/catalogs.md) lists the fields, kinds, allowed values and sources. It is generated from `catalogs/spec.json` by `python3 scripts/catalog_docs.py`. Agents start at [llms.txt](llms.txt). The built site serves all entries as `catalogs.json`.

Results come from papers. A parser reads most of them and nobody has checked those. `catalogs/_verified/results.json` lists the rows that two independent labellers matched to the paper text, each with the date and the paper line. The build adds `verified: {date}` to those rows in `data/` files, not in `catalogs.json`. The Results export has a `verified` column. The saturation line uses verified rows only. `tests/test_verified.py` fails when a record names no row, so a changed number loses its mark.

## Hugging Face cards

The build exports every entry as a Hugging Face style card, at `_site/cards/<catalog>/<id>/README.md`. Per-model results with a Hub model ID and a registered Hugging Face Benchmark also export as `.eval_results` files, at `_site/cards/models/<hf_id>/.eval_results/`. The [specification](docs/catalogs.md#hugging-face-cards) gives the mapping.

## Popularity

`popularity.json` holds the data for the home page's **Most popular** lists: all-time downloads from Hugging Face for each entry that links a Hub model or dataset, and citation counts from Semantic Scholar for each arXiv paper. The build copies the committed file. It does not refresh it. To refresh, run `python3 leads/popularity.py` in [glassriver](https://github.com/one-2/glassriver) with `GLASSBAY_DIR` set to this checkout, and commit the result here. The script makes public API requests and needs no key.

## Run locally

You need Python 3.9 or later. The build uses only the standard library and makes no network calls. It reads the committed `inference.json` and `popularity.json` snapshots. GlassBay holds the site and the catalogue data. It does no collection or processing.

```bash
python3 scripts/build.py
python3 -m http.server --directory _site 8000
python3 -m unittest discover -s tests
```

The 9 catalogue pages (`evals.html` and the others) have no source file. `scripts/build.py` renders each one from `catalog.html` and the `CATALOG_PAGES` table. Edit the template for a layout change. The build output lands in `_site/`, so preview from there.

## Data collection

[glassriver](https://github.com/one-2/glassriver) finds, judges and drafts the entries (folder `leads/`): lead collection from public sources, the two-judge gate, the drafter, the lead ledgers, the gate labels, the discovery guides, the popularity and inference snapshots and the Hugging Face collections sync. Its Discover workflow opens a pull request here with new entries. A person reviews every entry before merge. Nothing in this repository calls a model.

## Local server for agents

`scripts/local_server.py` runs a read-only JSON server on `127.0.0.1`. It uses only the standard library. It loads the published `catalogs.json`, or a local file with `--source`. It serves `/search`, `/entry/<catalog>/<id>`, `/tags` and `POST /validate` (a draft check, in a checkout only). It does not write to the catalogue. Changes go through a pull request.

```bash
python3 scripts/local_server.py --port 8765
curl 'http://127.0.0.1:8765/search?q=sparse+autoencoder&limit=5'
```

## MCP server for agents

`scripts/mcp_server.py` is an MCP server over stdio. It uses only the standard library, so it has no dependency. It runs on the agent's computer and costs nothing to run. It exposes `search`, `get_entry`, `list_tags`, `validate_entry` and `propose_entry`. The first three read the catalogue. `validate_entry` and `propose_entry` need a checkout. `propose_entry` pushes a branch and opens a pull request to `staging` with `git` and `gh`, using your own credentials. A person reviews every entry. `propose_entry` with `dry_run` only validates.

```json
{"mcpServers": {"glassbay": {"command": "python3", "args": ["/path/to/glassbay/scripts/mcp_server.py"]}}}
```

Add `"--source", "_site/catalogs.json"` to the args to use a local build.

## Publishing

**Check and deploy** builds the site and runs the tests on every push and pull request. On a pull request, `tests/test_contract.py` also checks `catalogs.json`, the fields that the results tables read and the MCP tool outputs against the [shared contract](https://github.com/one-2/glassriver/blob/main/contract/glassbay.schema.json). glassriver owns that file. For a new field or role, follow the order in `glassriver/contract.py`. On `main` it publishes `_site` to GitHub Pages. In the repository settings, set Pages to deploy from GitHub Actions.
