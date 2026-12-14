# Safety Zoo

Four catalogs for AI safety research:

| Page | Catalog key | Holds |
| --- | --- | --- |
| [Evals](https://one-2.github.io/safetyzoo/evals.html) | `evals` | Benchmarks and test suites that measure alignment-relevant behavior |
| [Guardrails](https://one-2.github.io/safetyzoo/guardrails.html) | `guardrails` | Models and rule sets that flag unsafe inputs, outputs or agent actions |
| [Interpretability](https://one-2.github.io/safetyzoo/interp.html) | `interp` | Released SAEs, transcoders, crosscoders, probes, steering vectors and circuits |
| [Datasets](https://one-2.github.io/safetyzoo/datasets.html) | `incidents` | Incident, transcript and audit datasets that involve models or agent swarms |

Models and agent swarms built to misbehave are in the [Model Organism Zoo](https://modelorganismzoo.com/). These catalogs started there and moved here on 2026-12-14.

## Data

Each entry is one JSON file at `catalogs/<catalog>/<id>.json`. The [specification](docs/catalogs.md) lists the fields, kinds, allowed values and sources. It is generated from `catalogs/spec.json` by `python3 scripts/catalog_docs.py`. Agents start at [llms.txt](llms.txt). The built site serves all entries as `catalogs.json`.

## Run locally

You need Python 3.9 or later. The build uses only the standard library and makes no network calls.

```bash
python3 scripts/build.py
python3 -m http.server --directory _site 8000
python3 -m unittest discover -s tests
```

## Discovery

The **Discover catalog entries** workflow runs every 2 days. It collects leads from Hugging Face, arXiv, GitHub and Wikipedia, ranks them, and has a model on OpenRouter draft at most one entry per catalog. Every draft passes a critic and an evidence check. The job opens a pull request. A person reviews every entry before merge. The job never merges. See [docs/discovery-evals.md](docs/discovery-evals.md) and its siblings.

Setup:

- Secret `OPENROUTER_API_KEY`. Set a credit limit on the key in OpenRouter.
- Optional variables: `SAFETYZOO_OPENROUTER_MODEL` (default `anthropic/claude-haiku-5.5`) and `SAFETYZOO_30_DAY_USD` (default 10).
- Each run is capped at USD 0.25. The script prices the worst case before every model turn and never sends a turn that could pass the cap.

Compare drafting models on the same leads with `scripts/draft_benchmark.py`.

## Publishing

**Check and deploy** builds the site and runs the tests on every push and pull request. On `main` it publishes `_site` to GitHub Pages. In the repository settings, set Pages to deploy from GitHub Actions.

## Mass backfill

`scripts/catalog_mass.py` searches, gates, drafts and checks entries in one run, with a hard budget for each stage. See the file header for flags.

1. **Search.** One agent for each catalog finds new releases on the open web (OpenRouter web search and the approved-host fetch tool). The script drops any URL that does not exist.
2. **Gate.** A cheap judge reads each lead's release page and paper page and rules on scope and reputability. A stronger judge confirms every lead the first one passes. Each judge must quote the pages exactly, and the script checks the quote. This is an automatic check, not a human review.
3. **Draft.** One agent for each lead that passed the gate drafts one entry.
4. **Check.** The critic and the evidence check score every draft. With `--apply`, the drafts that pass go into `catalogs/`.

```sh
OPENROUTER_API_KEY=... python3 scripts/catalog_mass.py work --search-usd 0.8 --gate-usd 1.5 --draft-usd 2 --apply --save-ledgers
```
