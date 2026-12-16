# Contributing

1. Search the catalogues and the open pull requests. Check that the entry is new.
2. Create `catalogs/<catalog>/<id>.json`. Follow the [specification](docs/catalogs.md). The filename must match the ID.
3. Use `null` for an unknown value. Do not guess.
4. Run `python3 scripts/build.py` and `python3 -m unittest discover -s tests`. Fix every error.
5. Open a pull request against the `staging` branch. Name the source section that supports each claim.

## Add per-model results

1. Find the evals entry. Its ID is the filename of `catalogs/evals/<id>.json`.
2. Create `catalogs/_results/<catalog>/<id>.json`, where `<catalog>` is the catalogue folder of the entry (for example `evals`). It is a JSON list of records. Follow the [results format](docs/catalogs.md#per-model-results).
3. Copy each value from the source. Give `n` and `n_unit` for every record. Give `spread` when the source gives one. Else use `null`.
4. Set `locator` to the table, figure or section that holds the value.
5. Set `model.hf_id` only when the model weights are on the Hugging Face Hub.
6. Run `python3 leads/catalog_check.py results` in [glassriver](https://github.com/one-2/glassriver), with `GLASSBAY_DIR` set to this checkout. It reads each source page and checks that the value and `n` appear. Check a page it cannot read by hand at its locator.

Reviewers check every claim against its source and every link. Automated drafts get the same review.
