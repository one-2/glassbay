"""Write candidate files from the gate output in glassriver (GB 161).

A candidate is a lead that passed the automatic gate and has no entry yet. See `tier` in catalogs/spec.json.
Usage: python3 scripts/import_candidates.py <glassriver>/leads/research/catalog-ledgers --added YYYY-MM-DD
The script only reads the ledgers. It writes catalogs/_candidates/<catalog>/<id>.json and skips a lead whose URL an entry or a candidate already has.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

import entries as E

ROOT = E.ROOT


def url_key(url):
    return url.strip().rstrip("/").lower()


def own_urls(links):
    """The URLs that identify a release: every link but Paper, since two releases can cite one paper. A paper-only release is identified by its paper."""
    return {url_key(u) for k, u in links.items() if k != "Paper"} or {url_key(u) for u in links.values()}


def slug(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80].strip("-") or "candidate"
    out, n = base, 1
    while out in taken:
        n += 1
        out = f"{base}-{n}"
    return out


def candidate(lead, catalog, added, taken):
    """One candidate file, as a dict, from a ledger lead that passed the gate."""
    spec, gate = E.SPEC["catalogs"][catalog], lead["gate"]
    allowed = set(E.SPEC["common_links"]) | set(spec["extra_links"])
    links = {k: v for k, v in lead["links"].items() if k in allowed and urlsplit(v).scheme == "https"}
    # Tags with a colon are Hub metadata (license:, size_categories:, arxiv:). The page shows the other tags.
    tags = [t for t in lead.get("tags") or [] if isinstance(t, str) and ":" not in t and 0 < len(t) <= 50][:6] or ["auto-extracted"]
    licence = lead.get("license")
    details = {}
    for key, value in (lead.get("details") or {}).items():
        try:
            E.check_detail(key, spec["fields"][key], value)
            details[key] = value
        except (KeyError, ValueError):
            pass
    why = gate["why"].strip()
    if len(why) >= 300 and not why.endswith((".", "!", "?")):  # the ledger cuts long reasons at 300 characters
        why = why.rsplit(" ", 1)[0].rstrip(",;:") + "…"
    out = {"catalog": catalog, "id": slug(lead["name"], taken), "name": lead["name"], "tier": "candidate", "added": added,
           "license": licence if isinstance(licence, str) else None, "tags": tags, "links": links, "details": details,
           "behavior": E.australian(why),
           "limitation": f"Not checked by a person. Passed the automatic gate on {gate['day']} (judges: {', '.join(gate['judges'])})."}
    if isinstance(lead.get("params"), int) and lead["params"] > 0:
        out["params"] = lead["params"]
    if E.is_date(lead.get("released")):
        out["source"] = {"published": lead["released"]}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("ledgers", type=Path)
    parser.add_argument("--added", required=True, help="Date of the import, YYYY-MM-DD")
    args = parser.parse_args(argv)
    groups = E.entries()
    # A lead is covered when an entry has its key or a link but Paper, or an entry cites its paper. Two candidates can cite one paper.
    papers = {url_key(e["links"]["Paper"]) for g in groups.values() for e in g if "Paper" in e["links"]}
    seen = {url_key(u) for g in groups.values() for e in g for u in e["links"].values()}
    seen |= {u for g in E.candidates(groups).values() for e in g for u in own_urls(e["links"])}
    taken = {c: {e["id"] for e in groups[c]} | {p.stem for p in (ROOT / "catalogs/_candidates" / c).glob("*.json")} for c in groups}
    counts = {}
    for catalog in groups:
        path = args.ledgers / f"{catalog}.json"
        if not path.exists():
            continue
        try:
            leads = json.loads(path.read_text())["candidates"]
        except (ValueError, KeyError, TypeError) as error:
            sys.exit(f"{path}: not a ledger ({error})")
        counts[catalog] = 0
        for key, lead in leads.items():
            if lead.get("reason") != "candidate" or (lead.get("gate") or {}).get("verdict") != "in":
                continue
            urls = {url_key(key)} | own_urls(lead["links"])
            if urls & seen or url_key(lead["links"].get("Paper", "")) in papers:
                continue
            made = candidate(lead, catalog, args.added, taken[catalog])
            E.validate_entry({**E.CANDIDATE_DEFAULTS, **made}, catalog, candidate=True)
            folder = ROOT / "catalogs/_candidates" / catalog
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{made['id']}.json").write_text(json.dumps(made, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
            taken[catalog].add(made["id"])
            seen |= urls
            counts[catalog] += 1
    print("Candidates written: " + (", ".join(f"{c} {n}" for c, n in counts.items()) or "none") + f" (total {sum(counts.values())})")


if __name__ == "__main__":
    main()
