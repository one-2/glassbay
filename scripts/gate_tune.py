"""Score the second gate judge (RUBRIC) against hand labels in research/gate-labels.json.

  OPENROUTER_API_KEY=... python3 scripts/gate_tune.py --usd 0.6 [--model anthropic/claude-sonnet-5.5] [--cache DIR]

Prints each lead's label and verdict, the disagreements, and the cost. Leads labelled "either" run but are not scored.
"""
import argparse
import hashlib
import json
from pathlib import Path

import catalog_gate
from common import get
from entries import ROOT


def cached_get(folder):
    folder.mkdir(parents=True, exist_ok=True)

    def read(url):
        path = folder / hashlib.sha1(url.encode()).hexdigest()
        if not path.exists():
            path.write_text(get(url))
        return path.read_text()
    return read


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--usd", type=float, required=True)
    parser.add_argument("--model", default="anthropic/claude-sonnet-5.5")
    parser.add_argument("--cache", type=Path, default=Path(".gate-pages"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--set", default="labels", choices=["labels", "heldout"])
    args = parser.parse_args()
    labels = json.loads((ROOT / "research" / "gate-labels.json").read_text())[args.set]
    read = cached_get(args.cache)
    spent, rows = 0.0, []
    for catalog, leads in labels.items():
        ledger = json.loads((ROOT / "research" / "catalog-ledgers" / f"{catalog}.json").read_text())["candidates"]
        for key, label in leads.items():
            lead = ledger[key]
            pages = catalog_gate.read_pages(lead, read)
            try:
                answer = catalog_gate.judge(args.model, catalog, lead, pages, args.usd - spent, rubric=True)
            except catalog_gate.OutOfBudget as error:
                print("stop:", error)
                break
            spent += answer["cost"]
            ok = label == "either" or label == answer["verdict"]
            rows.append({"catalog": catalog, "key": key, "label": label, **answer, "ok": ok})
            print(f"{'  ' if ok else 'XX'} {label:6} {answer['verdict']:3} {answer['reason']:14} {key.split('/', 3)[-1][:60]:60} {answer['why'][:140]}", flush=True)
    scored = [r for r in rows if r["label"] != "either"]
    tp = sum(r["label"] == "in" and r["verdict"] == "in" for r in scored)
    fp = sum(r["label"] == "out" and r["verdict"] == "in" for r in scored)
    fn = sum(r["label"] == "in" and r["verdict"] == "out" for r in scored)
    print(f"scored {len(scored)}: agree {sum(r['ok'] for r in scored)}, true in {tp}, false in {fp}, missed in {fn}. USD {spent:.3f}")
    if args.out:
        args.out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
