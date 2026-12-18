"""Merge spellings of one model name ("Claude 4.5 Sonnet" and "Claude-Sonnet-4.5") at build time. Rule-based, no LLM.

Steps:
1. Split a name into letter runs and number runs (3.5, 0125). Lowercase it. Drop the vendor word "claude" when other words remain.
2. Key = the sorted letters of all letter runs, plus the number runs in order. This ignores case, punctuation and word order.
   Any other word ("Instruct", "+ CoT", "(Ours)") stays in the key, so a variant never merges with its base model.
3. Fuzzy step: two keys with equal numbers and a letter similarity of at least FUZZY merge.
4. ALIASES maps a key spelling to another name for leftovers that rules cannot join.
5. The review ledger (catalogs/model-name-merges.json, GB 263) holds one verdict and one source URL for each pair a reviewer checked on the web.
   confirmed: the variant joins the other name. rejected: the variant stays alone, even if the rules would join it.
   Looser pairs (PROPOSE) are proposals only. They apply after a confirmed verdict, never before.
The original string stays in model.name. model.canonical is the most frequent spelling of the group. It is set only when it differs from name.

Command line (the periodic job, docs/model-name-review.md):
  python3 scripts/model_names.py due                       exit 1 when 50 or more items arrived since the last review
  python3 scripts/model_names.py list                      print the proposals and the rule merges without a verdict, as JSON
  python3 scripts/model_names.py record VARIANT INTO confirmed|rejected SOURCE_URL
  python3 scripts/model_names.py done                      stamp the review (refuses while proposals remain)"""
import json
import re
import sys
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "catalogs/model-name-merges.json"
EVERY = 50  # items added since the last review that make the job due
PROPOSE = 0.88  # letter similarity (equal numbers) that makes a proposal. 26 pairs on the data at 2026-12-18; 4 of them are true spellings.

FUZZY = 0.98  # Measured on the current data: 0.92 and 0.96 joined "w/o" with "w/", "xsmall" with "small", "GPT-4" with "GPT-4o"; 0.98 joins nothing extra.
ALIASES = {}  # {"spelling": "other spelling"}; both are compared by key. Empty: the rules joined every pair that was checked.
TOKENS = re.compile(r"[a-z]+|\d+(?:\.\d+)*")


def parts(name):
    """Return (letters, numbers) for a name. Letters are sorted. Numbers keep their order."""
    words = TOKENS.findall(str(name).lower())
    letters = [w for w in words if w.isalpha()]
    if len(letters) > 1 and "claude" in letters:
        letters.remove("claude")
    return "".join(sorted("".join(letters))), tuple(w for w in words if not w.isalpha())


def canonical_map(counts, verdicts=()):
    """counts: {name: how often it occurs}. verdicts: ledger rows. Return {name: canonical name}."""
    rename = {parts(v["variant"]): parts(v["into"]) for v in verdicts if v["verdict"] == "confirmed"}  # a confirmed variant takes its spelling mates with it
    alone = {v["variant"] for v in verdicts if v["verdict"] == "rejected" and parts(v["variant"]) == parts(v["into"])}  # a rule merge that a reviewer rejected
    chosen = {v["into"] for v in verdicts if v["verdict"] == "confirmed"}  # a reviewer's spelling wins over the most frequent one
    vetoed = {frozenset((v["variant"], v["into"])) for v in verdicts if v["verdict"] == "rejected"}
    keys = {}
    for name in counts:
        key = parts(ALIASES.get(name, name))
        keys[name] = ("!" + name, ()) if name in alone else rename.get(key, key)  # "!" keeps that name out of every group
    groups = {}
    for name, key in keys.items():
        groups.setdefault(key, []).append(name)
    # Fuzzy step. Union keys that share numbers and have similar letters. Single-letter-difference typos only: the ratio is high for long strings.
    order = list(groups)
    root = {k: k for k in order}
    find = lambda k: k if root[k] == k else find(root[k])
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            if a[1] == b[1] and a[0] and b[0] and a[0] != b[0] and "!" not in a[0] + b[0] and SequenceMatcher(None, a[0], b[0]).ratio() >= FUZZY:
                if not any(frozenset((x, y)) in vetoed for x in groups[a] for y in groups[b]):
                    root[find(b)] = find(a)
    merged = {}
    for key, names in groups.items():
        merged.setdefault(find(key), []).extend(names)
    out = {}
    for names in merged.values():
        best = max(names, key=lambda n: (n in chosen, counts[n], -len(n), n))
        out.update({n: best for n in names})
    return out


def named(items):
    """Yield every dict in items that has a text name."""
    return (d for d in items if isinstance(d, dict) and isinstance(d.get("name"), str))


def annotate(scores, groups=None, verdicts=None):
    """Set canonical on each result's model, and on each entry subject in groups ({catalogue: [entry, ...]}), when it differs from name.
    Results and subjects share one name table. verdicts: ledger rows, default the ledger file. Return {name: canonical} for the merged names."""
    models = [r["model"] for records in scores.values() if isinstance(records, list) for r in records if isinstance(r, dict) and isinstance(r.get("model"), dict)]
    subjects = [s for items in (groups or {}).values() for e in items if isinstance(e, dict) and isinstance(e.get("subjects"), list) for s in e["subjects"]]
    both = [*named(models), *named(subjects)]
    mapping = canonical_map(Counter(d["name"] for d in both), load_ledger()["merges"] if verdicts is None else verdicts)
    for d in both:
        if mapping[d["name"]] != d["name"]:
            d["canonical"] = mapping[d["name"]]
    return {n: c for n, c in mapping.items() if n != c}


def load_ledger(path=LEDGER):
    """Return the review ledger: {"reviewed_items": int, "reviewed": date text, "merges": [row, ...]}. A missing file is an empty ledger.
    A row is {variant, into, verdict: confirmed|rejected, source: https URL, checked: date text}."""
    if not Path(path).exists():
        return {"reviewed_items": 0, "reviewed": "", "merges": []}
    return json.loads(Path(path).read_text())


def valid_row(row):
    """Return a list of problems with one ledger row. Empty: the row is valid."""
    if not isinstance(row, dict):
        return ["row is not an object"]
    bad = [f"{k} is not text" for k in ("variant", "into", "source", "checked") if not isinstance(row.get(k), str) or not row[k].strip()]
    if row.get("verdict") not in ("confirmed", "rejected"):
        bad.append("verdict is not confirmed or rejected")
    if isinstance(row.get("source"), str) and not row["source"].startswith("https://"):
        bad.append("source is not an https URL")
    if row.get("variant") == row.get("into"):
        bad.append("variant equals into")
    return bad


def proposals(counts, verdicts=()):
    """Return pairs the rules did not join but look alike: equal numbers (dots ignored: "3.1" and "3-1") and (equal letters or letter similarity >= PROPOSE). No pair with a verdict.
    Each item is {variant, into, score}. into is the more frequent name."""
    mapping = canonical_map(counts, verdicts)
    judged = {frozenset((mapping.get(v["variant"], v["variant"]), mapping.get(v["into"], v["into"]))) for v in verdicts}  # compare the groups, not the spellings
    names = sorted(set(mapping.values()))
    out = []
    for i, a in enumerate(names):
        pa = parts(a)
        for b in names[i + 1:]:
            pb = parts(b)
            if "".join(pa[1]).replace(".", "") != "".join(pb[1]).replace(".", "") or not (pa[0] and pb[0]) or frozenset((a, b)) in judged:
                continue
            score = SequenceMatcher(None, pa[0], pb[0]).ratio()
            if score >= PROPOSE:
                variant, into = sorted((a, b), key=lambda n: (counts[n], n))
                out.append({"variant": variant, "into": into, "score": round(score, 3)})
    return sorted(out, key=lambda p: (-p["score"], p["variant"]))


def rule_merges(counts, verdicts=()):
    """Return the merges the rules apply that have no verdict: [{variant, into}]. A reviewer may reject one, which splits it."""
    judged = {v["variant"] for v in verdicts}
    return [{"variant": n, "into": c} for n, c in sorted(canonical_map(counts, verdicts).items()) if n != c and n not in judged]


def build_counts():
    """Count every model name in the results and in the entry subjects of every catalogue, as build.py does."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build
    groups = build.entries()
    scores = build.results(groups)
    models = [r["model"] for records in scores.values() if isinstance(records, list) for r in records if isinstance(r, dict) and isinstance(r.get("model"), dict)]
    subjects = [s for items in groups.values() for e in items if isinstance(e, dict) and isinstance(e.get("subjects"), list) for s in e["subjects"]]
    return Counter(d["name"] for d in [*named(models), *named(subjects)])


def count_items(root=ROOT):
    """Count the entries and candidates in every catalogue."""
    return sum(1 for p in (Path(root) / "catalogs").glob("*/*.json") if not p.parent.name.startswith("_")) + sum(1 for _ in (Path(root) / "catalogs/_candidates").glob("*/*.json"))


def due(ledger, items):
    """True when EVERY or more items arrived since the last review."""
    return items - ledger.get("reviewed_items", 0) >= EVERY


def main(argv):
    ledger = load_ledger()
    cmd = argv[0] if argv else ""
    if cmd == "due":
        n = count_items() - ledger["reviewed_items"]
        print(f"{n} items since the last review (limit {EVERY}): {'DUE' if n >= EVERY else 'not due'}")
        return 1 if n >= EVERY else 0
    if cmd == "list":
        counts = build_counts()
        print(json.dumps({"proposed": proposals(counts, ledger["merges"]), "rule_merges": rule_merges(counts, ledger["merges"])}, indent=1, ensure_ascii=False))
        return 0
    if cmd == "record" and len(argv) == 5:
        row = {"variant": argv[1], "into": argv[2], "verdict": argv[3], "source": argv[4], "checked": date.today().isoformat()}
        if valid_row(row):
            print("; ".join(valid_row(row)), file=sys.stderr)
            return 2
        ledger["merges"] = [m for m in ledger["merges"] if (m["variant"], m["into"]) != (argv[1], argv[2])] + [row]
        LEDGER.write_text(json.dumps(ledger, indent=1, ensure_ascii=False) + "\n")
        return 0
    if cmd == "done":
        left = proposals(build_counts(), ledger["merges"])
        if left:
            print(f"{len(left)} proposals have no verdict", file=sys.stderr)
            return 1
        ledger.update(reviewed_items=count_items(), reviewed=date.today().isoformat())
        LEDGER.write_text(json.dumps(ledger, indent=1, ensure_ascii=False) + "\n")
        return 0
    print(__doc__.split("Command line", 1)[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
