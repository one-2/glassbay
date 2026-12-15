# GlassBay

Four catalogues for AI safety research. The [home page](https://www.stelliott.online/glassbay/) shows entry counts, the most downloaded entries and the most cited sources, and searches all four catalogues.

| Page | Catalogue key | Holds |
| --- | --- | --- |
| [Evals](https://www.stelliott.online/glassbay/evals.html) | `evals` | Benchmarks and test suites that measure alignment-relevant behaviour |
| [Guardrails](https://www.stelliott.online/glassbay/guardrails.html) | `guardrails` | Models and rule sets that flag unsafe inputs, outputs or agent actions |
| [Interpretability](https://www.stelliott.online/glassbay/interp.html) | `interp` | Released SAEs, transcoders, crosscoders, probes, steering vectors and circuits |
| [Datasets](https://www.stelliott.online/glassbay/datasets.html) | `incidents` | Incident, transcript and audit datasets that involve models or agent swarms |

Models and agent swarms built to misbehave are in the [Model Organism Zoo](https://modelorganismzoo.com/). These catalogues started there and moved here on 2026-12-14.

## Data

Each entry is one JSON file at `catalogs/<catalog>/<id>.json`. The [specification](docs/catalogs.md) lists the fields, kinds, allowed values and sources. It is generated from `catalogs/spec.json` by `python3 scripts/catalog_docs.py`. Agents start at [llms.txt](llms.txt). The built site serves all entries as `catalogs.json`.

## Hugging Face cards

The build exports every entry as a Hugging Face style card, at `_site/cards/<catalog>/<id>/README.md`. Per-model results with a Hub model ID and a registered Hugging Face Benchmark also export as `.eval_results` files, at `_site/cards/models/<hf_id>/.eval_results/`. The [specification](docs/catalogs.md#hugging-face-cards) gives the mapping.

## Popularity

`popularity.json` holds the data for the home page's **Most popular** lists: all-time downloads from Hugging Face for each entry that links a Hub model or dataset, and citation counts from Semantic Scholar for each arXiv paper. The build copies the committed file. It does not refresh it. To refresh, run `python3 scripts/popularity.py` and commit the result. The script makes public API requests and needs no key.

## Run locally

You need Python 3.9 or later. The build uses only the standard library and makes no network calls. It reads the committed `inference.json` and `popularity.json` snapshots.

```bash
python3 scripts/build.py
python3 -m http.server --directory _site 8000
python3 -m unittest discover -s tests
```

## Discovery

The **Discover catalogue entries** workflow runs every 2 days. It collects leads from Hugging Face (datasets, models and collections), arXiv, OpenAlex, the ACL Anthology, NeurIPS proceedings, the Inspect registry, other eval harnesses, curated lists, GitHub and Wikipedia (see [docs/discovery-sources.md](docs/discovery-sources.md)), ranks them, and has a model on OpenRouter draft at most one entry per catalogue. Every draft passes a critic and an evidence check. The job opens a pull request. A person reviews every entry before merge. The job never merges. See [docs/discovery-evals.md](docs/discovery-evals.md) and its siblings.

Setup:

- Secret `OPENROUTER_API_KEY`. Set a credit limit on the key in OpenRouter.
- Optional variables: `GLASSBAY_OPENROUTER_MODEL` (default `anthropic/claude-haiku-5.5`) and `GLASSBAY_30_DAY_USD` (default 10).
- Each run is capped at USD 0.25. The script prices the worst case before every model turn and never sends a turn that could pass the cap.

Compare drafting models on the same leads with `scripts/draft_benchmark.py`.

## Publishing

**Check and deploy** builds the site and runs the tests on every push and pull request. On `main` it publishes `_site` to GitHub Pages. In the repository settings, set Pages to deploy from GitHub Actions.

## Hugging Face collections

**Hugging Face collections** keeps one public collection for each catalogue in the [GlassBay organisation](https://huggingface.co/GlassBay). It runs on each push to `main` that changes `catalogs/`, and on demand. Each collection holds the Hub models, datasets and spaces and the arXiv papers in the entries' `links`. Base models are not added. Items that no entry links to are removed. The workflow needs the `HF_TOKEN` secret: a token with write access to the organisation.

```sh
python3 scripts/hf_collections.py                     # print the plan
HF_TOKEN=... python3 scripts/hf_collections.py --apply
```

## Mass backfill

`scripts/catalog_mass.py` searches, gates and drafts entries in one run, with a hard budget for each stage. See the file header for flags.

1. **Search.** One agent for each catalogue finds new releases on the open web (OpenRouter web search and the approved-host fetch tool). The script drops any URL that does not exist. It needs at least USD 0.35 for each catalogue with Kimi, and USD 0.45 with Sonnet 5.5. With less, it stops before it spends.
2. **Gate.** Two judges read each lead's release page and paper page. Kimi K3.1 Pro goes first. Sonnet 5.5 confirms every lead the first one passes. Each judge answers four questions from the point of view of an AI safety researcher who wants something to use: is it usable now, is it useful for the catalogue's purpose, is it the authors' own release, and is it credible. All four must be yes. The rubric is scored against hand labels in `research/gate-labels.json` (workflow Score the gate judges). This is an automatic check, not a human review.
3. **Draft.** One agent for each lead that passed the gate drafts one entry.
4. **Apply.** With `--apply`, every draft goes into `catalogs/`. There is no critic or evidence check stage.

`scripts/gate_tune.py` scores the second judge against the hand labels in `research/gate-labels.json`.

```sh
OPENROUTER_API_KEY=... python3 scripts/catalog_mass.py work --search-usd 1.6 --gate-usd 1.5 --draft-usd 2 --apply --save-ledgers
```
