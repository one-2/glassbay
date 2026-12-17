"""Write catalogs/_candidates/descriptions.json from the glassriver candidate descriptions (GR 144, GB 237).

Usage: python3 scripts/add_descriptions.py <glassriver>/leads/research/candidate-descriptions.jsonl
Each row of the JSON Lines file holds catalog, id, description (or null) and model. The script keeps a row whose catalog/id has a candidate file
and a description that passes the entry check. It prints the counts. Run it again after import_candidates.py writes new candidates."""
import json
import sys
from pathlib import Path

import entries as E


def build(rows):
    """({catalog/id: sentence}, models, skipped) for the rows that have a candidate file and a valid sentence."""
    out, models, skipped = {}, set(), 0
    for row in rows:
        key = f"{row.get('catalog')}/{row.get('id')}"
        text = row.get("description")
        path = E.ROOT / "catalogs/_candidates" / str(row.get("catalog")) / f"{row.get('id')}.json"
        if not isinstance(text, str) or not text.strip() or "\n" in text or len(text) > 320 or E.us_spellings(text) or not path.exists():
            skipped += 1
            continue
        out[key] = text.strip()
        models.add(row.get("model") or "unknown")
    return out, sorted(models), skipped


def main(argv=None):
    path = Path((argv or sys.argv[1:])[0])
    rows = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a cut last line
        if isinstance(row, dict):
            rows.append(row)
    done, models, skipped = build(rows)
    target = E.ROOT / E.CANDIDATE_DESCRIPTIONS
    target.write_text(json.dumps({"note": "One sentence per candidate, written by a local language model from the lead's metadata. Not checked by a person.",
                                  "models": models, "descriptions": dict(sorted(done.items()))}, indent=0, ensure_ascii=False) + "\n")
    print(f"{len(done)} descriptions written, {skipped} rows skipped, models {models}")


if __name__ == "__main__":
    main()
