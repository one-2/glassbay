# Contributing

1. Search the catalogs and the open pull requests. Check that the entry is new.
2. Create `catalogs/<catalog>/<id>.json`. Follow the [specification](docs/catalogs.md). The filename must match the ID.
3. Use `null` for an unknown value. Do not guess.
4. Run `python3 scripts/build.py` and `python3 -m unittest discover -s tests`. Fix every error.
5. Open a pull request. Name the source section that supports each claim.

Reviewers check every claim against its source and every link. Automated drafts get the same review.
