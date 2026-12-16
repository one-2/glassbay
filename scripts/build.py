"""Validate every entry and build the static site into _site/ for GitHub Pages.

The build makes no network calls. It reads catalogs/, catalogs/spec.json, inference.json and popularity.json.
Usage: python3 scripts/build.py, then python3 -m http.server --directory _site 8000
"""
import json
import re
import shutil

import hf_cards
from entries import ROOT, SPEC, entries, results

PAGES = ("index.html", "evals.html", "guardrails.html", "interp.html", "datasets.html", "environments.html", "mitigations.html", "taxonomies.html", "modelcards.html", "entry.html", "results.html", "catalogs.js", "results-viewer.js", "results.js", "search.js", "params-slider.js",
         "style.css", "llms.txt", "popularity.json")
HF_REPO = re.compile(r"https://huggingface\.co/(?!collections/|datasets/|spaces/)([^/]+/[^/#?]+)")


def providers():
    """Read inference.json, the snapshot made by leads/inference.py in glassriver. Return a function from a repository ID to its providers."""
    path = ROOT / "inference.json"
    snapshot = json.loads(path.read_text()) if path.exists() else {"providers": {}}
    return lambda repo: snapshot["providers"].get(repo) or []


def served(item, lookup):
    """Providers that serve the weights repository of an item, and providers that serve its base model or any of its other_models."""
    match = HF_REPO.match(item["links"].get("Weights", ""))
    models = [item["base_model"]] if item.get("base_model") else []
    models += (item.get("details") or {}).get("other_models") or []
    base = list(dict.fromkeys(p for m in models for p in lookup(m)))
    return (lookup(match[1]) if match else []), base


def build(out=ROOT / "_site"):
    groups = entries()
    scores = results(groups)
    lookup = providers()
    for group in groups.values():
        for entry in group:
            entry["inference"], entry["inference_base"] = served(entry, lookup)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    header = (ROOT / "header.html").read_text().rstrip("\n").lstrip()
    for name in PAGES:
        if name.endswith(".html"):
            # One header for every page. The page's own nav link gets aria-current.
            current = header.replace(f'<a href="{name}">', f'<a href="{name}" aria-current="page">') if name != "entry.html" else header
            text = (ROOT / name).read_text()
            assert "<!--HEADER-->" in text, name + " has no header marker"
            (out / name).write_text(text.replace("<!--HEADER-->", current))
        else:
            shutil.copy(ROOT / name, out / name)
    shutil.copytree(ROOT / "assets", out / "assets")
    shutil.copytree(ROOT / "vendor", out / "vendor")
    (out / "catalogs.json").write_text(json.dumps({"spec": SPEC["catalogs"], "size_buckets": SPEC["size_buckets"], "enums": SPEC["shared_enums"], "entries": groups,
                                                  "results": scores},
                                                  ensure_ascii=False, separators=(",", ":")))
    shutil.copy(ROOT / "catalogs/spec.json", out / "catalogs-spec.json")
    hf_cards.write(groups, scores, out)
    (out / ".nojekyll").write_text("")
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    return groups


if __name__ == "__main__":
    groups = build()
    print(f"Built {sum(map(len, groups.values()))} entries: " + ", ".join(f"{c} {len(g)}" for c, g in groups.items()))
