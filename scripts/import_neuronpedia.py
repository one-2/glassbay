"""Write interp candidates from the Neuronpedia home page (GB 251).

Neuronpedia embeds its model and source-set list in the home page. One GET of https://www.neuronpedia.org/ gives all of it. /api is disallowed in robots.txt, so this script never calls it.
Usage: python3 scripts/import_neuronpedia.py <saved home.html> --added YYYY-MM-DD [--dry-run]
The script reads the saved file and the entries and candidates already in the repo. It writes catalogs/_candidates/interp/<id>.json and prints the counts: found, duplicate, added.
A release is a set of source sets with one releaseName. Only PUBLIC source sets count. A release is a duplicate when one of its links is, or is the parent or child of, a link of an entry or a candidate.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import entries as E

ROOT = E.ROOT
BASE = "https://www.neuronpedia.org/"
# Neuronpedia tool pages that link a paper or code. Each is read once by hand (title and description); the home page lists no description for them.
TOOLS = {
    "assistant-axis": ("Assistant Axis (Neuronpedia demo)", "Demo of monitoring and capping language models, based on work by Lu et al.",
                       {"Paper": "https://arxiv.org/abs/2601.10387", "Code": "https://github.com/safety-research/assistant-axis"}),
    "jlens": ("Jacobian Lens (Neuronpedia)", "Revealing a Global Workspace in Language Models.", {"Paper": "https://transformer-circuits.pub/2026/workspace/index.html"}),
    "nla": ("Natural Language Autoencoders (Neuronpedia)", "Translate activation vectors from language models into natural language descriptions and back.",
            {"Paper": "https://www.anthropic.com/research/natural-language-autoencoders"}),
}
# Releases that an entry or a candidate already covers, found by hand (same creator and models). Candidate id -> existing id. A missing existing id is an error.
SAME_AS = {
    "gemma-scope-neuronpedia": "gemma-scope-2b-pt-res", "gemma-scope-2-neuronpedia": "google-gemma-scope-2-270m-pt", "gemma-4-saes-neuronpedia": "gemma-4-saes",
    "llama-scope-neuronpedia": "llama-scope", "olmo3-7b-sae-neuronpedia": "olmo-3-saes", "qwen3-5-saes-neuronpedia": "qwen-3-5-saes",
    "qwen-scope-neuronpedia": "qwen-scope-qwen3-1-7b-base-res-saes", "p70d-sm-neuronpedia": "pythia-70m-deduped-saes",
    "gpt2sm-oai-2023-neuronpedia": "openai-gpt2-small-saes", "gpt2sm-oai-2024-neuronpedia": "openai-gpt2-small-saes",
    "qwen2-5-7b-it-sae-neuronpedia": "andyrdt-saes-qwen2-5-7b-instruct",
    "gpt2sm-res-jb-neuronpedia": "gpt2-small-saes-reformatted", "transcoders-hp-neuronpedia": "mwhanna-qwen3-4b-transcoders",
}
# Not interpretability artefacts (reviewer, GB 257): a steering benchmark and raw neuron dashboards. They count as found and are excluded.
EXCLUDED = {"axbench-neuronpedia", "neurons-neuronpedia"}
PLATFORM = ("neuronpedia", "Neuronpedia", "Open source interpretability platform: browse SAE features, run steering and build attribution graphs.", {"Code": "https://github.com/hijohnnylin/neuronpedia"})


def page_models(html):
    """The `initialModels` object of the Next.js flight data in the home page."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html)
    text = "".join(json.loads(c) for c in chunks)
    start = text.find('"initialModels":')
    if start < 0:
        raise ValueError("no initialModels in the page")
    return json.JSONDecoder().raw_decode(text[start + len('"initialModels":'):])[0]


def page_releases(html):
    """{name: release object} for the release objects in the page. They carry the release-level source URLs and a title."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html)
    text = "".join(json.loads(c) for c in chunks)
    out = {}
    for m in re.finditer(r'\{"name":"[^"]+","visibility":"[A-Z]+","isNewUi"', text):
        try:
            obj = json.JSONDecoder().raw_decode(text[m.start():])[0]
        except ValueError:
            continue
        out[obj["name"]] = {k: v for k, v in obj.items() if k != "sourceSets"}
    return out


def releases(models):
    """{releaseName: [(model id, source set)]} for the PUBLIC source sets."""
    out = {}
    for model_id, model in (models or {}).items():
        for sset in model.get("sourceSets") or []:
            if sset.get("visibility") == "PUBLIC" and sset.get("releaseName"):
                out.setdefault(sset["releaseName"], []).append((model_id, sset))
    return out


def url_key(url):
    return url.strip().rstrip("/").lower().replace("://www.", "://")


def related(a, b):
    """Equal, or one is a parent path of the other. A bare site or an organisation page (fewer than 2 path parts) is no parent."""
    parts = lambda u: u.split("://", 1)[-1].split("/")
    return a == b or (a.startswith(b + "/") and len(parts(b)) > 2) or (b.startswith(a + "/") and len(parts(a)) > 2)


def label(url):
    host = url.split("/")[2] if url.count("/") >= 2 else ""
    return {"huggingface.co": "Hugging Face", "github.com": "Code", "arxiv.org": "Paper"}.get(host, "Project")


def kind(sets):
    words = " ".join(f"{s.get('type') or ''} {s.get('description') or ''}" for _, s in sets).lower()
    if re.search(r"transcoder|clt|lorsa", words):
        return "transcoder"
    return "sae" if re.search(r"resid|mlp|attention|sae|autoencoder", words) and "neuron" not in words else "other"


def candidate(name, text, links, added, organisation=None, knd="other"):
    only = all(u.startswith(BASE) for u in links.values())
    out = {"added": added, "behavior": text, "catalog": "interp", "details": {}, "id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
           "kind": knd, "license": None, "links": links, "name": name, "tags": ["Neuronpedia", "auto-extracted"], "tier": "candidate",
           "limitation": f"Not checked by a person. Read from the Neuronpedia home page on {added}. The page gives no licence, layers, width or metrics."
                         + (" Neuronpedia lists no paper, code or Hugging Face link for it, so the Project link is the Neuronpedia page." if only else "")}
    if organisation:
        out["source"] = {"organisation": organisation}
    return out


def build(models, added, rel=None):
    """The candidate dicts for every release and tool. Returns a list; the caller removes duplicates."""
    out = []
    for release, sets in sorted(releases(models).items()):
        first = sets[0][1]
        creators = sorted({s.get("creatorName") for _, s in sets if s.get("creatorName") and s["creatorName"] != "Unnamed"})
        model_ids = sorted({m for m, _ in sets})
        info = (rel or {}).get(release) or {}
        links = {}
        for url in dict.fromkeys([u for u in info.get("urls") or [] if u.startswith("https://")] + [u for _, s in sets for u in s.get("urls") or [] if u.startswith("https://")]):
            links.setdefault(label(url), url)  # the spec allows one link per label
        page = BASE + release
        links.setdefault("Project", page)  # a source that Neuronpedia lists comes first; the Neuronpedia page then goes in the text
        desc = (info.get("descriptionShort") or first.get("description") or first.get("type") or "").strip()
        text = (f"Neuronpedia hosts the public release {release}" + (f" ({desc})" if desc else "") + f" for {len(model_ids)} model(s): {', '.join(model_ids[:6])}"
                + (" and more" if len(model_ids) > 6 else "") + f". It lists {len(sets)} source set(s). Page: {page}.")
        out.append(candidate(f"{release} (Neuronpedia)", text, links, added, creators[0] if len(creators) == 1 else None, kind(sets)))
    for page, (name, text, links) in TOOLS.items():
        out.append(candidate(name, text, {"Project": BASE + page, **links}, added))
    out.append(candidate(PLATFORM[1] + " platform", PLATFORM[2], {"Project": BASE, **PLATFORM[3]}, added))
    return out


def existing_urls(root):
    urls = set()
    for path in list((root / "catalogs").glob("*/*.json")) + list((root / "catalogs/_candidates").glob("*/*.json")):
        try:
            links = json.loads(path.read_text()).get("links") or {}
        except (ValueError, AttributeError):
            continue
        urls |= {url_key(u) for u in links.values() if isinstance(u, str)}
    return urls


def split(cands, taken, ids):
    """(new, duplicate). A candidate is a duplicate when a link of it relates to a taken URL, or its id is taken."""
    new, dup = [], []
    for c in cands:
        own = {url_key(u) for k, u in c["links"].items() if k != "Project" or u != BASE}
        if c["id"] in SAME_AS and SAME_AS[c["id"]] not in ids:
            raise ValueError(f"{c['id']}: {SAME_AS[c['id']]} is not an entry or a candidate")
        hit = c["id"] in ids or c["id"] in SAME_AS or any(related(a, b) for a in own for b in taken)
        (dup if hit else new).append(c)
        if not hit:
            taken |= own
            ids.add(c["id"])
    return new, dup


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--added", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    html = Path(args.page).read_text()
    cands = build(page_models(html), args.added, page_releases(html))
    ids = {p.stem for p in (ROOT / "catalogs").glob("interp/*.json")} | {p.stem for p in (ROOT / "catalogs/_candidates/interp").glob("*.json")}
    new, dup = split(cands, existing_urls(ROOT), ids)
    new = [c for c in new if c["id"] not in EXCLUDED]
    for c in new if not args.dry_run else []:
        (ROOT / "catalogs/_candidates/interp" / f"{c['id']}.json").write_text(json.dumps(c, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print(f"found {len(cands)}, duplicate {len(dup)}, excluded {len(EXCLUDED & {c['id'] for c in cands})}, added {len(new)}")
    for c in dup:
        print("duplicate:", c["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
