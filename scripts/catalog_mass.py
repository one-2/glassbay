"""Mass backfill: search, gate and draft catalog entries in one run, with a hard budget for each stage.

  OPENROUTER_API_KEY=... python3 scripts/catalog_mass.py WORK --search-usd 1.6 --gate-usd 3 --draft-usd 5 [--apply]

Stages run in this order. A stage with 0 USD does not run.
  search  One web-search agent per catalog adds leads to the ledgers.
  gate    Judges rule on the best unjudged leads for scope and reputability. See catalog_gate.py.
  draft   One agent per lead that passed the gate drafts one entry. Per-lead cap: --draft-lead-usd.
          The drafter validates each entry against the schema. --apply copies every draft into catalogs/.
There is no critic or evidence check stage: the gate decides what is listed.
WORK holds the ledgers, drafts and logs, so a run can resume. The ledgers go back to --ledgers when the run ends.
"""
import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import catalog_discover
import catalog_gate
import catalog_search
import openrouter
from catalog_collect import rank
from entries import PROSE, ROOT, SPEC, australian

SEARCH_MODEL = "moonshotai/kimi-k3.1-pro"
GATE_MODELS = ["moonshotai/kimi-k3.1-pro", "anthropic/claude-sonnet-5.5"]
DRAFT_MODEL = "moonshotai/kimi-k3.1-pro"


def load(work, catalog):
    return json.loads((work / "ledgers" / f"{catalog}.json").read_text())


def save(work, catalog, ledger):
    (work / "ledgers" / f"{catalog}.json").write_text(json.dumps(ledger, indent=1, ensure_ascii=False) + "\n")


def limits(**values):
    """Set the OpenRouter loop limits for one stage. Returns the old values."""
    old = {k: getattr(openrouter, k) for k in values}
    for key, value in values.items():
        setattr(openrouter, key, value)
    return old


def search_stage(work, catalogs, day, usd, days, count, model, focus):
    spent, added = 0.0, {}
    old = limits(MAX_FETCHES=24, MAX_TURNS=18)
    try:
        for catalog in catalogs:
            ledger = load(work, catalog)
            cost, urls = catalog_search.search_catalog(catalog, ledger, day, days, count, model, usd / len(catalogs), focus,
                                                       log_path=work / f"search-{catalog}.json")
            save(work, catalog, ledger)
            spent, added[catalog] = spent + cost, urls
            print(f"search {catalog}: {len(urls)} leads, USD {cost:.3f}", flush=True)
    finally:
        limits(**old)
    return spent, added


def gate_stage(work, catalogs, day, usd, count, models, workers=1):
    spent, verdicts = 0.0, {}
    for catalog in catalogs:
        ledger = load(work, catalog)
        try:
            cost, rows = catalog_gate.gate_ledger(catalog, ledger, day, models, usd / len(catalogs), count, workers=workers)
        except catalog_gate.StageStopped as stopped:
            save(work, catalog, ledger)
            raise catalog_gate.StageStopped(f"gate {catalog}: {stopped}", spent + stopped.spent) from None
        save(work, catalog, ledger)
        spent, verdicts[catalog] = spent + cost, rows
        print(f"gate {catalog}: {sum(v == 'in' for _, v, _ in rows)} in, {sum(v == 'out' for _, v, _ in rows)} out, USD {cost:.3f}", flush=True)
    return spent, verdicts


def pending_leads(work, catalogs, count):
    """The best leads that passed the gate and have no draft attempt yet, per catalog."""
    out = {}
    for catalog in catalogs:
        rows = [{"key": key, **record} for key, record in load(work, catalog)["candidates"].items()
                if record.get("gate", {}).get("verdict") == "in" and record.get("reason") == "candidate" and not record.get("attempts")]
        rows.sort(key=rank)
        out[catalog] = rows[:count]
    return out


def draft_stage(work, catalogs, day, usd, lead_usd, count, model, draft=catalog_discover.draft):
    """One agent per lead. Returns (cost, drafted IDs, failures)."""
    spent, drafted, failed = 0.0, [], []
    old = limits(MAX_FETCHES=6, MAX_TURNS=8, MAX_SEARCHES=2, OUTPUT_TOKENS=7000)
    try:
        for catalog, rows in pending_leads(work, catalogs, count).items():
            for row in rows:
                if spent + lead_usd > usd:
                    print("draft: budget reached", flush=True)
                    return spent, drafted, failed
                ledger = load(work, catalog)
                ledger["candidates"][row["key"]]["attempts"] = 1
                save(work, catalog, ledger)
                lead = {k: v for k, v in row.items() if k not in ("gate", "reason", "first", "last", "queries", "review", "attempts")}
                try:
                    stats = draft(work, backend="openrouter", model=model, budget=lead_usd, today=day, shortlists={catalog: [lead]})
                    spent += stats["cost_usd"] or 0.0
                    drafted += stats["drafted"]
                    failed += stats["invalid"]
                    print(f"draft {catalog} {row['name']}: {stats['drafted'] or stats['invalid'] or 'none'}, USD {stats['cost_usd']:.3f}", flush=True)
                except openrouter.KeyRefused as error:
                    ledger = load(work, catalog)
                    ledger["candidates"][row["key"]].pop("attempts", None)  # The lead was not judged, so it keeps its place.
                    save(work, catalog, ledger)
                    raise catalog_gate.StageStopped(f"draft {catalog} {row['name']}: {str(error)[:300]}", spent) from None
                except (RuntimeError, ValueError) as error:
                    failed.append(f"{catalog}/{row['name']}: {str(error)[:200]}")
                    print(f"draft {catalog} {row['name']}: failed: {str(error)[:160]}", flush=True)
    finally:
        limits(**old)
    return spent, drafted, failed


def apply_drafts(work):
    """Copy every draft in WORK/proposals into catalogs/, with its prose in Australian English. Returns the draft IDs."""
    applied = []
    for path in sorted((work / "proposals").glob("*/*.json")):
        target = ROOT / "catalogs" / path.parent.name / path.name
        target.parent.mkdir(exist_ok=True)
        entry = json.loads(path.read_text())
        for field in PROSE:
            if isinstance(entry.get(field), str):
                entry[field] = australian(entry[field])
        target.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n")
        applied.append(f"{path.parent.name}/{path.stem}")
    return applied


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=Path)
    parser.add_argument("--ledgers", type=Path, default=ROOT / "research" / "catalog-ledgers")
    parser.add_argument("--catalog", action="append", choices=list(SPEC["catalogs"]))
    parser.add_argument("--search-usd", type=float, default=0)
    parser.add_argument("--search-days", type=int, default=90)
    parser.add_argument("--search-count", type=int, default=8, help="Candidates asked for per catalog")
    parser.add_argument("--focus", default="")
    parser.add_argument("--gate-usd", type=float, default=0)
    parser.add_argument("--gate-count", type=int, default=30, help="Leads judged per catalog")
    parser.add_argument("--draft-usd", type=float, default=0)
    parser.add_argument("--draft-lead-usd", type=float, default=0.20)
    parser.add_argument("--draft-count", type=int, default=6, help="Drafts per catalog")
    parser.add_argument("--search-model", default=SEARCH_MODEL)
    parser.add_argument("--gate-model", action="append", help="Judges in order. Default: Kimi K3.1 Pro, then Sonnet 5.5")
    parser.add_argument("--draft-model", default=DRAFT_MODEL)
    parser.add_argument("--gate-workers", type=int, default=1, help="Leads judged at the same time in each catalog")
    parser.add_argument("--apply", action="store_true", help="Copy every draft into catalogs/")
    parser.add_argument("--save-ledgers", action="store_true", help="Write the updated ledgers back to --ledgers")
    args = parser.parse_args()
    catalogs = args.catalog or list(SPEC["catalogs"])
    day = dt.date.today().isoformat()
    (args.work / "ledgers").mkdir(parents=True, exist_ok=True)
    for catalog in SPEC["catalogs"]:  # The drafter loads every ledger, so the work folder holds all four.
        if not (args.work / "ledgers" / f"{catalog}.json").exists():
            shutil.copy(args.ledgers / f"{catalog}.json", args.work / "ledgers" / f"{catalog}.json")
    (args.work / "pending-entries.json").write_text("[]")
    (args.work / "proposals").mkdir(exist_ok=True)
    costs, stopped = {}, None
    try:
        if args.search_usd:
            costs["search"], _ = search_stage(args.work, catalogs, day, args.search_usd, args.search_days, args.search_count, args.search_model, args.focus)
        if args.gate_usd:
            costs["gate"] = 0.0
            costs["gate"], _ = gate_stage(args.work, catalogs, day, args.gate_usd, args.gate_count, args.gate_model or GATE_MODELS, args.gate_workers)
        if args.draft_usd:
            costs["draft"] = 0.0
            costs["draft"], drafted, failed = draft_stage(args.work, catalogs, day, args.draft_usd, args.draft_lead_usd, args.draft_count, args.draft_model)
    except catalog_gate.StageStopped as error:
        # Keep everything done so far: ledgers, drafts and costs. Then exit with an error.
        stopped = error
        stage = str(error).split()[0]
        costs[stage] = costs.get(stage, 0.0) + error.spent
    drafts = sorted(f"{p.parent.name}/{p.stem}" for p in (args.work / "proposals").glob("*/*.json"))
    if args.apply:
        apply_drafts(args.work)
    if args.save_ledgers:
        for catalog in catalogs:
            shutil.copy(args.work / "ledgers" / f"{catalog}.json", args.ledgers / f"{catalog}.json")
    costs["total"] = round(sum(v for k, v in costs.items() if k != "total"), 4)
    (args.work / "costs.json").write_text(json.dumps({**costs, "stopped": str(stopped) if stopped else None}))
    print(f"Cost USD {costs}. {len(drafts)} drafts{', applied' if args.apply else ''}: {', '.join(drafts)}")
    if stopped:
        print(f"::error::Stopped early, work kept. {stopped}. Raise the OpenRouter key limit, then run again; judged leads are skipped.")
        sys.exit(1)


if __name__ == "__main__":
    main()
