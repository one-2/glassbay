"""Write unchecked Evals candidates for multi-agent risk kinds (GB 269).

Usage: python3 scripts/import_multiagent_evals.py --added YYYY-MM-DD [--dry-run]
The rows are in scripts/multiagent_evals.json. A person searched arXiv, GitHub and Hugging Face on 2026-12-18 and opened each link. The paper date came from the arXiv API.
A row is a duplicate when a link of it equals or is the parent or child of a link of an entry or candidate (repo URL), or its name or id matches one. The script prints found, duplicate and added.
The kind is the closest kind of Hammond et al. 2025 (arXiv:2502.14143), not a reading of the whole paper.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import entries as E
from import_neuronpedia import existing_urls, related, url_key

ROOT = E.ROOT
ROWS = Path(__file__).with_name("multiagent_evals.json")
LIMIT = "Not checked by a person. Found by a search of arXiv, GitHub and Hugging Face on {added}. The kind is the closest multi-agent risk kind, not a reading of the whole paper. The licence is not read."


def name_key(name):
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def candidate(row, added):
    out = {"added": added, "behavior": row["behavior"], "catalog": "evals", "details": {"item_format": "multi-agent"}, "id": row["id"], "kind": row["kind"],
           "license": None, "limitation": LIMIT.format(added=added), "links": row["links"], "name": row["name"], "tags": row["tags"], "tier": "candidate"}
    if row.get("published"):
        out["source"] = {"published": row["published"]}
    return out


def split(rows, taken_urls, taken_names, taken_ids):
    """(new, duplicate). Takes the sets by reference and adds each new row, so a repeat inside the list is a duplicate too."""
    new, dup = [], []
    for r in rows:
        own = {url_key(u) for u in r["links"].values()}
        hit = r["id"] in taken_ids or name_key(r["name"]) in taken_names or any(related(a, b) for a in own for b in taken_urls)
        (dup if hit else new).append(r)
        if not hit:
            taken_urls |= own
            taken_names.add(name_key(r["name"]))
            taken_ids.add(r["id"])
    return new, dup


def taken(root):
    names, ids = set(), set()
    for path in list((root / "catalogs/evals").glob("*.json")) + list((root / "catalogs/_candidates/evals").glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except ValueError:
            continue
        ids.add(path.stem)
        if isinstance(data, dict) and isinstance(data.get("name"), str):
            names.add(name_key(data["name"]))
    return existing_urls(root), names, ids


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--added", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rows", default=str(ROWS))
    args = ap.parse_args(argv)
    rows = json.loads(Path(args.rows).read_text())
    new, dup = split(rows, *taken(ROOT))
    for r in new if not args.dry_run else []:
        (ROOT / "catalogs/_candidates/evals" / f"{r['id']}.json").write_text(json.dumps(candidate(r, args.added), indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print(f"found {len(rows)}, duplicate {len(dup)}, added {len(new)}")
    for r in dup:
        print("duplicate:", r["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
