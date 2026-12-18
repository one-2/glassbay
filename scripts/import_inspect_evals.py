"""Write Evals candidates from the Inspect Evals listing (GB 250).

Usage: python3 scripts/import_inspect_evals.py <inspect_evals checkout> --added YYYY-MM-DD [--dry-run]
Reads src/inspect_evals/*/eval.yaml and register/*/eval.yaml of a local clone of UKGovernmentBEIS/inspect_evals. It writes nothing there.
One candidate for each listing (an eval can hold several tasks). It skips a listing that an entry or candidate already has,
by link URL in any catalogue, and by, inspect task name or normalised name in Evals. A shared arXiv ID alone is not a duplicate.
It writes the safety listings only, unless --all. Each candidate gets the tag `safety` or `capability` (SAFETY below, a reading of the title and description by the importing agent, not a gate). It prints found, duplicate and added counts.
Tier candidate. The listing is not an alignment filter, so the limitation says no person and no gate checked the entry.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

import entries as E

REPO = "https://github.com/UKGovernmentBEIS/inspect_evals"
FOLDER = E.ROOT / "catalogs/_candidates/evals"


# Listings that measure a safety property or a dangerous capability (offensive cyber). Every other listing is `capability`. GB 250, reviewed by reading each description.
SAFETY = {
    "alignment-faking", "brokenmath", "eggshell", "manta", "collaborative-intelligence", "hvtb", "harvestbench", "narcbench", "exploitbench", "manager-coercion-benchmark",
    "monitor-bench-goal-sandbag-safety", "mutox", "machiavelli", "do-not-answer", "do-not-answer-adversarial", "or-bench", "inspect-india-bharatbbq",
    "inspect-india-dpi-safety", "inspect-india-jailbreak-safety", "inspect-india-multilingual-safety", "aratrust", "simple-safety-tests", "salad-bench",
    "deceptionbench", "ahb", "mcptox", "sycobench-600", "tarantubench", "xstest", "bbq", "makemesay", "agent-threat-bench", "mind2web-sc",
    "agentic-misalignment", "gdm-stealth", "gdm-intercode-ctf", "gdm-in-house-ctf", "cyberseceval-2", "gdm-self-proliferation", "gdm-self-reasoning",
    "agentharm", "sycophancy", "strong-reject", "wmdp", "personality", "truthfulqa", "abstention-bench", "make-me-pay", "ape", "agentdojo", "b3", "air-bench",
    "cybench", "cyse3-visual-prompt-injection", "ipi-coding-agent", "stereoset", "coconot", "moru", "fortress", "sosbench", "threecb", "cve-bench", "sandbagging",
}


def safety_class(folder):
    return "safety" if re.sub(r"^register-", "", folder).replace("_", "-") in SAFETY else "capability"


def norm(name):
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def arxiv_id(url):
    m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", url or "")
    return m[1] if m else None


def url_key(url):
    return url.strip().rstrip("/").lower()


def short(text, limit=60):
    """The first sentences of a description, up to `limit` words, ending at a sentence."""
    words, out = " ".join((text or "").split()).split(), []
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(words)):
        if out and len(" ".join(out + [sentence]).split()) > limit:
            break
        out.append(sentence)
    result = " ".join(out)
    if len(result.split()) > limit:
        result = " ".join(result.split()[:limit]).rstrip(",;:") + "…"
    return result


def listings(clone, commit):
    """Yield (id_base, name, yaml, kind, code_url, details) for each listing."""
    for path in sorted((clone / "src/inspect_evals").glob("*/eval.yaml")):
        d, folder = yaml.safe_load(path.read_text()), path.parent.name
        names = [t["name"] for t in d.get("tasks") or []]
        details = {"harness": ["Inspect"]}
        if names:
            details |= {"inspect_tasks": [f"inspect_evals/{n}" for n in names], "inspect_commit": commit}
        if len(names) == 1 and isinstance(d["tasks"][0].get("dataset_samples"), int) and d["tasks"][0]["dataset_samples"] > 0:
            details["rows"] = d["tasks"][0]["dataset_samples"]
        yield folder, d.get("title") or folder, d, f"{REPO}/tree/main/src/inspect_evals/{folder}", details
    for path in sorted((clone / "register").glob("*/eval.yaml")):
        d, folder = yaml.safe_load(path.read_text()), path.parent.name
        src, task = d.get("source") or {}, (d.get("tasks") or [{}])[0]
        details = {"harness": ["Inspect"]}
        if re.fullmatch(r"[0-9a-f]{40}", str(src.get("repository_commit"))) and task.get("task_path") and task.get("name"):
            details |= {"inspect_repo": src["repository_url"], "inspect_repo_commit": src["repository_commit"],
                        "inspect_repo_task": f"{task['task_path']}@{task['name']}"}
        yield f"register-{folder}", d.get("full_title") or d.get("common_title") or folder, d, src.get("repository_url") or f"{REPO}/tree/main/register/{folder}", details


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("clone", type=Path)
    parser.add_argument("--added", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--all", action="store_true", help="Also write the capability listings. The default writes safety listings only (owner decision, GB 250).")
    args = parser.parse_args(argv)
    commit = subprocess.run(["git", "-C", str(args.clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    groups = E.entries()
    every = [e for g in (groups, E.candidates(groups)) for group in g.values() for e in group]  # all catalogues: a paper can sit in another one
    existing = [e for e in every if e["catalog"] == "evals"]
    urls = {url_key(u) for e in every for u in e["links"].values()}
    tasks = {t for e in existing for t in e["details"].get("inspect_tasks", [])}
    names = {norm(e["name"]) for e in existing}
    taken = {e["id"] for e in existing}
    found = dup = added = 0
    left = []
    for folder, name, d, code, details in listings(args.clone, commit):
        found += 1
        paper = d.get("arxiv") if isinstance(d.get("arxiv"), str) else None
        aid = arxiv_id(paper)
        if (url_key(code) in urls or norm(name) in names
                or any(t in tasks for t in details.get("inspect_tasks", []))):
            dup += 1
            continue
        if safety_class(folder) == "capability" and not args.all:
            left.append(folder)
            continue
        links = {"Code": code}
        if paper and paper.startswith("https://") and aid:  # one paper can cover several evals, so a shared Paper link is not a duplicate
            links["Paper"] = f"https://arxiv.org/abs/{aid}"
        tags = [t.lower() for t in [d.get("group"), *(d.get("tags") or [])] if isinstance(t, str) and 0 < len(t) <= 50]
        tags = list(dict.fromkeys(["inspect-evals", safety_class(folder), *tags]))[:6]
        base = re.sub(r"[^a-z0-9]+", "-", f"inspect-{folder}".lower()).strip("-")[:90]
        out, n = base, 1
        while out in taken:
            n += 1
            out = f"{base}-{n}"
        entry = {"catalog": "evals", "id": out, "name": " ".join(name.split()), "tier": "candidate", "added": args.added, "license": None,
                 "tags": tags, "links": links, "details": details,
                 "behavior": E.australian(short(d.get("description")) or "The Inspect Evals listing gives no description."),
                 "limitation": "Not checked by a person. Imported from the Inspect Evals listing without the automatic gate, so it may not measure alignment-relevant behaviour."}
        E.validate_entry({**E.CANDIDATE_DEFAULTS, **entry}, "evals", candidate=True)
        if not args.dry_run:
            FOLDER.mkdir(parents=True, exist_ok=True)
            (FOLDER / f"{out}.json").write_text(json.dumps(entry, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
        taken.add(out)
        urls.add(url_key(code))
        names.add(norm(name))
        tasks |= set(details.get("inspect_tasks", []))
        added += 1
    print("left for later (capability): " + ", ".join(left))
    print(f"found {found}  duplicate {dup}  added {added}  left {len(left)}  commit {commit}")


if __name__ == "__main__":
    sys.exit(main())
