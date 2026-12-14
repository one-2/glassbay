"""Mass backfill: search, gate, draft and check catalog entries in one run, with a hard budget for each stage.

  OPENROUTER_API_KEY=... python3 scripts/catalog_mass.py WORK --search-usd 1 --gate-usd 3 --draft-usd 5 [--apply]

Stages run in this order. A stage with 0 USD does not run.
  search  One web-search agent per catalog adds leads to the ledgers.
  gate    Judges rule on the best unjudged leads for scope and reputability. See catalog_gate.py.
  draft   One agent per lead that passed the gate drafts one entry. Per-lead cap: --draft-lead-usd.
  check   The critic and the evidence check score every draft. --apply copies the drafts that pass into catalogs/.
WORK holds the ledgers, drafts and logs, so a run can resume. The ledgers go back to --ledgers when the run ends.
"""
import argparse
import datetime as dt
import json
import shutil
from pathlib import Path

import catalog_check
import catalog_discover
import catalog_gate
import catalog_search
import openrouter
from catalog_collect import rank
from entries import ROOT, SPEC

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
            cost, urls = catalog_search.search_catalog(catalog, ledger, day, days, count, model, usd / len(catalogs), focus)
            save(work, catalog, ledger)
            spent, added[catalog] = spent + cost, urls
            print(f"search {catalog}: {len(urls)} leads, USD {cost:.3f}", flush=True)
    finally:
        limits(**old)
    return spent, added


def gate_stage(work, catalogs, day, usd, count, models):
    spent, verdicts = 0.0, {}
    for catalog in catalogs:
        ledger = load(work, catalog)
        cost, rows = catalog_gate.gate_ledger(catalog, ledger, day, models, usd / len(catalogs), count)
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
    acc_path = work / "accumulated.json"
    acc = json.loads(acc_path.read_text()) if acc_path.exists() else {"citations": {}, "sources": []}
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
                    acc["citations"].update(json.loads((work / "citations.json").read_text()))
                    acc["sources"] += json.loads((work / "consulted.txt").read_text())
                    print(f"draft {catalog} {row['name']}: {stats['drafted'] or stats['invalid'] or 'none'}, USD {stats['cost_usd']:.3f}", flush=True)
                except (RuntimeError, ValueError) as error:
                    failed.append(f"{catalog}/{row['name']}: {str(error)[:200]}")
                    print(f"draft {catalog} {row['name']}: failed: {str(error)[:160]}", flush=True)
                acc_path.write_text(json.dumps(acc))
    finally:
        limits(**old)
    return spent, drafted, failed


def check_stage(work, apply=False):
    """Score every draft. Returns the list of scores. With apply, copy the drafts that pass into catalogs/."""
    acc_path = work / "accumulated.json"
    acc = json.loads(acc_path.read_text()) if acc_path.exists() else {"citations": {}, "sources": []}
    (work / "citations.json").write_text(json.dumps(acc["citations"]))
    (work / "consulted.txt").write_text(json.dumps(sorted(set(acc["sources"]))))
    scores = catalog_check.score_proposals(work)
    (work / "scores.json").write_text(json.dumps(scores, indent=1, ensure_ascii=False))
    for row in scores:
        print(("PASS " if row["passes"] else "FAIL ") + row["draft"], row["critic"] or "", row["evidence"] or "", flush=True)
        catalog, entry_id = row["draft"].split("/")
        if apply and row["passes"]:
            target = ROOT / "catalogs" / catalog / f"{entry_id}.json"
            target.parent.mkdir(exist_ok=True)
            shutil.copy(work / "proposals" / catalog / f"{entry_id}.json", target)
    return scores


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
    parser.add_argument("--apply", action="store_true", help="Copy the drafts that pass every check into catalogs/")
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
    costs = {}
    if args.search_usd:
        costs["search"], _ = search_stage(args.work, catalogs, day, args.search_usd, args.search_days, args.search_count, args.search_model, args.focus)
    if args.gate_usd:
        costs["gate"], _ = gate_stage(args.work, catalogs, day, args.gate_usd, args.gate_count, args.gate_model or GATE_MODELS)
    if args.draft_usd:
        costs["draft"], drafted, failed = draft_stage(args.work, catalogs, day, args.draft_usd, args.draft_lead_usd, args.draft_count, args.draft_model)
    scores = check_stage(args.work, args.apply)
    if args.save_ledgers:
        for catalog in catalogs:
            shutil.copy(args.work / "ledgers" / f"{catalog}.json", args.ledgers / f"{catalog}.json")
    costs["total"] = round(sum(costs.values()), 4)
    (args.work / "costs.json").write_text(json.dumps(costs))
    print(f"Cost USD {costs}. {sum(s['passes'] for s in scores)} of {len(scores)} drafts pass every check.")


if __name__ == "__main__":
    main()
