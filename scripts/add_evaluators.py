"""GB 246. Write catalogs/evaluators.json from glassriver eval/evaluator_rows.json (GR 149).
Usage: python3 scripts/add_evaluators.py <glassriver>/eval/evaluator_rows.json [--out <path>]
A row sets source.evaluator of one entry file. This keeps a row whose file is an entry or candidate of this site and whose value is third-party, developer or government."""
import argparse
import json
import re
import sys
from pathlib import Path

import entries as E

FORBIDDEN_ROOT = Path("/home/stephen/glassland/glassbay").resolve()
FILE = re.compile(r"catalogs/(?:_candidates/)?([a-z]+)/([a-z0-9-]+)\.json")


def build(data):
    """Return ({"<catalog>/<id>": value}, skipped count, model)."""
    out, skipped = {}, 0
    rows = data.get("rows") if isinstance(data, dict) else None
    for row in rows if isinstance(rows, list) else []:
        match = FILE.fullmatch(str(row.get("file"))) if isinstance(row, dict) else None
        value = (row.get("set") or {}).get("source.evaluator") if match else None
        if not match or value not in ("third-party", "developer", "government") or not (E.ROOT / row["file"]).exists():
            skipped += 1
            continue
        out[f"{match[1]}/{match[2]}"] = value
    return out, skipped, (data.get("model") if isinstance(data, dict) else None) or "unknown"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--out", help="Output path (not inside the glassbay working tree). Default: stdout.")
    args = parser.parse_args(argv)
    if args.out:
        resolved = Path(args.out).resolve()
        if resolved == FORBIDDEN_ROOT or FORBIDDEN_ROOT in resolved.parents:
            raise SystemExit(f"Refusing to write inside {FORBIDDEN_ROOT}")
    done, skipped, model = build(json.loads(Path(args.source).read_text()))
    payload = json.dumps({"note": "source.evaluator for entries that have none, written by a local language model from the source text. Not checked by a person. A person's value wins.",
                          "model": model, "evaluators": dict(sorted(done.items()))}, indent=1, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).write_text(payload)
    else:
        sys.stdout.write(payload)
    print(f"{len(done)} evaluators written, {skipped} rows skipped, model {model}", file=sys.stderr)


if __name__ == "__main__":
    main()
