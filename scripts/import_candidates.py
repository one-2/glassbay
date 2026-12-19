"""Write candidate files from the gate output in glassriver (GB 161).

A candidate is a lead that passed the automatic gate and has no entry yet. See `tier` in catalogs/spec.json.
Usage: python3 scripts/import_candidates.py <glassriver>/leads/research/catalog-ledgers --added YYYY-MM-DD [--queue <gpu/queue-gr66>]
Sources: the ledgers (verdict in, reason candidate), and with --queue the GR 66 queue results (items/<job>.json and results/<job>.jsonl).
A queue lead that the audit-rejected job lets in after an earlier "out" gets tier uncertain: the judges disagree.
The script only reads these files. It writes catalogs/_candidates/<catalog>/<id>.json and skips a lead whose URL an entry or a candidate already has,
a lead with no name, and a lead with no usable source link. It prints the counts for each source and catalogue.
"""
import argparse
import html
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


def clean_name(name):
    """The collector can store a raw awesome-list table row (`<tr><td>Name</td><td>text</td>...`) as a name. Keep the first cell, as plain text."""
    if not isinstance(name, str):
        return ""
    cells = re.findall(r"<td[^>]*>(.*?)</td>", name, re.S) if name.lstrip().startswith("<tr") else []
    text = html.unescape(re.sub(r"<[^>]*>", " ", cells[0] if cells else name)).replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def slug(name, taken):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80].strip("-") or "candidate"
    out, n = base, 1
    while out in taken:
        n += 1
        out = f"{base}-{n}"
    return out


# GR 66 queue jobs that hold gate verdicts. audit-rejected re-judges leads that an earlier gate rejected.
QUEUE_JOBS = ("gb23-paper-release", "gb23-rest", "bf-mitigations", "bf-modelcards", "bf-taxonomies", "env-gate")
FLIP_JOB = "audit-rejected"


def jsonl(path):
    """The rows of a JSON Lines file. A cut last line is skipped, because the queue may be writing it."""
    rows = []
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def queue_leads(folder):
    """Yield (source, catalog, key, lead, tier) for each queue lead with verdict in. The lead holds the gate verdict in `gate`."""
    for job in (*QUEUE_JOBS, FLIP_JOB):
        path = folder / "items" / f"{job}.json"
        items = {i["id"]: i for i in json.loads(path.read_text())} if path.exists() else {}
        for row in jsonl(folder / "results" / f"{job}.jsonl"):
            item = items.get(row.get("id"))
            if item is None or row.get("verdict") != "in" or row.get("reason") == "unread":
                continue
            if (item["lead"].get("gate") or {}).get("verdict") == "out" and job != FLIP_JOB:
                continue  # an earlier verdict out stands. Only the audit-rejected job may overturn it.
            gate = {"verdict": "in", "why": row.get("why") or "", "day": str(row.get("at", ""))[:10], "judges": [row.get("model") or "unknown"]}
            yield job, item["catalog"], item["lead"]["key"], {**item["lead"], "gate": gate}, ("uncertain" if job == FLIP_JOB else "candidate")


def paper_note(lead):
    """The Hub lists every arXiv paper that a README cites as a tag arxiv:<id>, and the collector turns the tag into the Paper link.
    The paper can be one that the release only uses (GB 161: a training-data paper on two SAEs). Say so when the link comes from a tag."""
    match = re.fullmatch(r"https://arxiv\.org/abs/(\d{4}\.\d{4,5})", lead["links"].get("Paper", ""))
    others = [k for k in lead["links"] if k != "Paper"]
    if match and others and f"arxiv:{match[1]}" in (lead.get("tags") or []):
        return " The Paper link comes from a Hugging Face arXiv tag, which lists every paper the README cites. It may be a paper that the release only uses."
    return ""


def candidate(lead, catalog, added, taken, tier="candidate"):
    """One candidate file, as a dict, from a lead that passed the gate. lead[\"links\"] holds only links that the catalogue allows."""
    spec, gate = E.SPEC["catalogs"][catalog], lead["gate"]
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
    why = gate["why"].strip() or "Passed the automatic gate. The gate recorded no reason."
    if len(why) >= 300 and not why.endswith((".", "!", "?")):  # the ledger cuts long reasons at 300 characters
        why = why.rsplit(" ", 1)[0].rstrip(",;:") + "…"
    out = {"catalog": catalog, "id": slug(lead["name"], taken), "name": lead["name"], "tier": tier, "added": added,
           "license": licence if isinstance(licence, str) else None, "tags": tags, "links": lead["links"], "details": details,
           "behavior": E.australian(why),
           "limitation": f"Not checked by a person. Passed the automatic gate on {gate['day']} (judges: {', '.join(gate['judges'])})."
                         + (" An earlier gate run rejected it, so the judges disagree." if tier == "uncertain" else "") + paper_note(lead)}
    if lead.get("kind") in spec.get("kinds", {}):  # GB 260: an incident-report lead says so. No kind, or an unknown one, keeps the default "other".
        out["kind"] = lead["kind"]
    if isinstance(lead.get("params"), int) and lead["params"] > 0:
        out["params"] = lead["params"]
    if E.is_date(lead.get("released")):
        out["source"] = {"published": lead["released"]}
    return out


def ledger_leads(folder, catalogs):
    """Yield (source, catalog, key, lead, tier) for each ledger lead that passed the gate and is still a candidate."""
    for catalog in catalogs:
        path = folder / f"{catalog}.json"
        if not path.exists():
            continue
        try:
            leads = json.loads(path.read_text())["candidates"]
        except (ValueError, KeyError, TypeError) as error:
            sys.exit(f"{path}: not a ledger ({error})")
        for key, lead in leads.items():
            if lead.get("reason") == "candidate" and (lead.get("gate") or {}).get("verdict") == "in":
                yield "ledger", catalog, key, lead, "candidate"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("ledgers", type=Path)
    parser.add_argument("--added", required=True, help="Date of the import, YYYY-MM-DD")
    parser.add_argument("--queue", type=Path, help="The GR 66 queue folder (gpu/queue-gr66)")
    args = parser.parse_args(argv)
    groups = E.entries()
    # A lead is covered when an entry has its key or a link but Paper, or an entry cites its paper. Two candidates can cite one paper.
    papers = {url_key(e["links"]["Paper"]) for g in groups.values() for e in g if "Paper" in e["links"]}
    seen = {url_key(u) for g in groups.values() for e in g for u in e["links"].values()}
    seen |= {u for g in E.candidates(groups).values() for e in g for u in own_urls(e["links"])}
    taken = {c: {e["id"] for e in groups[c]} | {p.stem for p in (ROOT / "catalogs/_candidates" / c).glob("*.json")} for c in groups}
    stream = list(ledger_leads(args.ledgers, groups))
    if args.queue:
        stream += list(queue_leads(args.queue))
    stats = {}
    for source, catalog, key, lead, tier in stream:
        if (lead.get("gate") or {}).get("verdict") == "out":
            continue  # never import a lead that the gate rejected, in any mode
        count = stats.setdefault((source, catalog), dict.fromkeys(("in", "covered", "no name", "no link", "written"), 0))
        count["in"] += 1
        spec = E.SPEC["catalogs"].get(catalog)
        allowed = (set(E.SPEC["common_links"]) | set(spec["extra_links"])) if spec else set()
        links = {k: v for k, v in (lead.get("links") or {}).items() if k in allowed and urlsplit(v).scheme == "https"}
        urls = {url_key(key)} | own_urls(links)
        lead = {**lead, "name": clean_name(lead.get("name"))}
        if not lead["name"]:
            count["no name"] += 1
        elif not set(links) & set(E.SPEC["primary_links"]):
            count["no link"] += 1
        elif urls & seen or url_key(links.get("Paper", "")) in papers:
            count["covered"] += 1
        else:
            made = candidate({**lead, "links": links}, catalog, args.added, taken[catalog], tier)
            E.validate_entry({**E.CANDIDATE_DEFAULTS, **made}, catalog, candidate=True)
            folder = ROOT / "catalogs/_candidates" / catalog
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{made['id']}.json").write_text(json.dumps(made, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
            taken[catalog].add(made["id"])
            seen |= urls
            count["written"] += 1
    for (source, catalog), count in sorted(stats.items()):
        print(f"{source:20} {catalog:13} " + "  ".join(f"{k} {v}" for k, v in count.items()))
    print(f"Candidates written: {sum(c['written'] for c in stats.values())} of {sum(c['in'] for c in stats.values())} leads with verdict in")


if __name__ == "__main__":
    main()
