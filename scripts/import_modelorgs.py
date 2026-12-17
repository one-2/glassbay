"""Convert the cards of the Model Organism Zoo to catalogs/modelorgs/<id>.json.
Usage: python3 scripts/import_modelorgs.py <zoo checkout> <commit>
Every claim stays as the source states it. Only US spellings in prose change, and the fields rename to the GlassBay shape.
The kind of an entry is its first topic in topics.json order. details.topics holds every topic of its tags."""
import json
import re
import sys
from pathlib import Path

from entries import ROOT, australian, validate_entry

ADDED = "2026-12-17"
REPO = "https://github.com/williamcodes/model-organism-zoo/blob/"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", australian(name).lower()).strip("-")


def convert(card, topics, commit):
    names = [g["name"] for g in topics["groups"] if set(g["tags"]) & set(card["tags"])]
    if not names:
        raise ValueError(f"{card['id']}: no tag of the card is in a topic of topics.json")
    entry = {
        "version": "1.0", "catalog": "modelorgs", "id": card["id"], "name": card["name"], "kind": slug(names[0]),
        "type": "Swarm" if card["type"] == "Swarm" else "Model", "added": ADDED,
        "params": card["params"], "base_model": card["base_model"], "base_model_url": card["base_model_url"], "license": card["license"],
        "tags": card["tags"],
        **{k: australian(card[k]) for k in ("behavior", "setup", "evidence", "limitation")},
        "links": {**card["links"], "Source": f"{REPO}{commit}/cards/{card['id']}.json"},
        "details": {"topics": [slug(n) for n in names]},
    }
    if card.get("published"):
        entry["source"] = {"published": card["published"]}
    return entry


def main(zoo, commit, out=ROOT / "catalogs/modelorgs"):
    topics = json.loads((Path(zoo) / "topics.json").read_text())
    out.mkdir(exist_ok=True)
    count = 0
    for path in sorted((Path(zoo) / "cards").glob("*.json")):
        try:
            entry = convert(json.loads(path.read_text()), topics, commit)
        except (ValueError, KeyError) as error:
            raise SystemExit(f"{path.name}: {error!r}") from None
        validate_entry(entry, "modelorgs")
        (out / f"{entry['id']}.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
        count += 1
    print(f"Wrote {count} entries")


if __name__ == "__main__":
    main(*sys.argv[1:3])
