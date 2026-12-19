"""Validate every entry and build the static site into _site/ for GitHub Pages.

The build makes no network calls. It reads catalogs/, catalogs/spec.json, inference.json and popularity.json.
Usage: python3 scripts/build.py, then python3 -m http.server --directory _site 8000
"""
import hashlib
import json
import re
import shutil
from collections import Counter
from datetime import date, timedelta
from urllib.parse import quote
from xml.sax.saxutils import escape

import agent_index
import eval_datasets
import hf_cards
import evals_field
import labs
import lineage
from entries import ROOT, SPEC, candidates, entries, fill_evaluators, results
from model_names import annotate
from results_norm import normalise
import results_export
from verified import mark as mark_verified
from safety_map import build_map

# Shown only when JavaScript is off. Every page loads its data with JavaScript.
NOSCRIPT = (
    '\n    <noscript><p class="note">This page needs JavaScript. Without it, read the raw data: '
    '<a href="catalogs.json">catalogs.json</a> or the <a href="https://github.com/one-2/glassbay/tree/main/catalogs">source files on GitHub</a>.</p></noscript>'
)
PAGES = ("index.html", "entry.html", "results.html", "whatsnew.html", "map.html", "multiagent.html", "lineage.html", "evals-field.html", "start.html", "eval-datasets.html", "about.html", "map.js", "catalogs.js", "export.js", "results-viewer.js", "search.js", "fuzzy.js", "params-slider.js",
         "style.css", "llms.txt", "popularity.json", "community.js", "community-mock.json")
# Catalogue key to the page that lists it. A catalogue with 0 entries has no link in the top bar.
PAGE_OF = {"evals": "evals.html", "guardrails": "guardrails.html", "interp": "interp.html", "incidents": "datasets.html", "environments": "environments.html",
           "mitigations": "mitigations.html", "taxonomies": "taxonomies.html", "modelcards": "modelcards.html", "modelorgs": "modelorgs.html"}
# The 9 catalogue pages come from catalog.html. Per page: catalogue key, title, description, noun in the h1 ("All <noun>").
CATALOG_PAGES = {
    "evals.html": ("evals", "Evaluations", "Benchmarks, test suites and harness tasks that measure alignment-relevant behaviour of a model or agent system.", "evaluations"),
    "guardrails.html": ("guardrails", "Guardrails", "Models and rule sets that detect, block or flag unsafe inputs, outputs or agent actions.", "guardrails"),
    "interp.html": ("interp", "Interpretability", "Released artefacts that decompose or read model internals: SAEs, transcoders, crosscoders, probes, steering vectors and circuits.", "interpretability"),
    "datasets.html": ("incidents", "Datasets", "Datasets of real-world or lab incidents, transcripts and audits that involve models or agent swarms.", "datasets"),
    "environments.html": ("environments", "Environments", "Environments and simulators that run several AI agents together, for example games, markets and social simulations.", "environments"),
    "mitigations.html": ("mitigations", "Mitigations", "Monitors, protocols and runtime controls that catch or limit bad actions by AI agents.", "mitigations"),
    "taxonomies.html": ("taxonomies", "Taxonomies", "Threat models and risk taxonomies for AI systems.", "taxonomies"),
    "modelcards.html": ("modelcards", "Model cards", "Model cards and system cards that developers publish, with the safety evaluations that each card reports.", "model cards"),
    "modelorgs.html": ("modelorgs", "Model organisms", "Models and agent swarms that researchers built or prompted to show a misaligned behaviour. Taken from the Model Organism Zoo.", "model organisms"),
}
# The 4 category landing pages come from category.html. Each item is (catalog_key_or_None, page, title, summary).
CATEGORY_PAGES = {
    "testbeds.html": (
        "Testbeds",
        "Benchmarks, interactive environments and misaligned model organisms used to test and study AI systems.",
        (
            ("evals", "evals.html", "Evaluations", CATALOG_PAGES["evals.html"][2]),
            ("environments", "environments.html", "Environments", CATALOG_PAGES["environments.html"][2]),
            ("modelorgs", "modelorgs.html", "Model organisms", CATALOG_PAGES["modelorgs.html"][2]),
        ),
    ),
    "defences.html": (
        "Defences and probes",
        "Guardrails, runtime mitigations and mechanistic interpretability artefacts for inspecting or protecting AI systems.",
        (
            ("guardrails", "guardrails.html", "Guardrails", CATALOG_PAGES["guardrails.html"][2]),
            ("mitigations", "mitigations.html", "Mitigations", CATALOG_PAGES["mitigations.html"][2]),
            ("interp", "interp.html", "Interpretability", CATALOG_PAGES["interp.html"][2]),
        ),
    ),
    "datasources.html": (
        "Data sources",
        "Incident and transcript datasets alongside published model cards and system cards.",
        (
            ("incidents", "datasets.html", "Datasets", CATALOG_PAGES["datasets.html"][2]),
            ("modelcards", "modelcards.html", "Model cards", CATALOG_PAGES["modelcards.html"][2]),
        ),
    ),
    "meta.html": (
        "Meta-analysis",
        "Pages that link entries of one catalogue to another: risks, multi-agent work, labs, evaluation lineage and results.",
        (
            (None, "map.html", "Safety map", "Links each risk category of the MIT AI Risk Repository to the evaluations, guardrails, mitigations, datasets and taxonomies that address it."),
            (None, "multiagent.html", "Multi-agent research", "Links the environments, datasets, evaluations and model organisms that involve several AI agents."),
            (None, "labs.html", "Labs", "Links each lab to its model cards, models, reported evaluations and safety framework."),
            (None, "lineage.html", "Eval lineage (demo)", "Links each evaluation to the evaluation it translates, extends or replaces, read from the entry text."),
            (None, "eval-datasets.html", "Eval datasets and licences (demo)", "Links each evaluation to the dataset it uses, with the licence of the entry."),
            (None, "evals-field.html", "Evaluations as a field (demo)", "Links evaluations to the model cards, verified results and lab frameworks that mention them: first reports, scores, publishers and risk areas."),
            ("taxonomies", "taxonomies.html", "Taxonomies", CATALOG_PAGES["taxonomies.html"][2]),
            (None, "results.html", "Results", "Links every per-model result to its entry and paper, as one file: CSV, JSON or Parquet, with a verified column."),
        ),
    ),
}
# GB 318: the meta-analysis pages that draw on each catalogue. A catalogue page links to them.
RELATED = {"evals": ("map.html", "lineage.html", "evals-field.html", "results.html", "multiagent.html"), "guardrails": ("map.html",), "interp": ("map.html",), "incidents": ("map.html", "multiagent.html"),
           "environments": ("multiagent.html",), "mitigations": ("map.html",), "taxonomies": ("map.html",), "modelcards": ("labs.html", "evals-field.html", "results.html"), "modelorgs": ("map.html", "multiagent.html")}
SITE = "https://www.stelliott.online/glassbay/"  # Canonical host. llms.txt and local_server.py use the same one.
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


def hidden():
    """Catalogues the spec marks "site": false. They stay in the repository and the spec. The site shows none of them."""
    return {c for c, spec in SPEC["catalogs"].items() if spec.get("site", True) is False}


def render_header(groups):
    """header.html without the links to catalogues that have 0 entries. Empty submenus drop their toggle and list."""
    text = (ROOT / "header.html").read_text().rstrip("\n").lstrip()
    for catalog, page in PAGE_OF.items():
        if not groups.get(catalog):
            text = re.sub(rf'^ *<a href="{page}">[^\n]*\n', "", text, flags=re.M)
    text = re.sub(r'<button type="button" class="menu-btn"[^>]*></button>\s*<div class="menu-list" hidden>\s*</div>', "", text)
    return text


def render_footer(spec_link=""):
    """footer.html with an optional per-catalogue spec link."""
    return (ROOT / "footer.html").read_text().rstrip("\n").replace("{{SPEC_LINK}}", spec_link)


SOURCE_KEYS = ("Paper", "Source", "Code", "Project", "Hugging Face", "Dataset", "Weights")


def changes(shown):
    """One change per entry date: "added" on the added date, "checked" on the checked date when it differs. Newest first."""
    out = []
    for catalog, group in shown.items():
        for e in group:
            link = next((e["links"][k] for k in SOURCE_KEYS if e["links"].get(k)), None)
            for kind in ("added", "checked"):
                if e.get(kind) and (kind == "added" or e[kind] != e.get("added")):
                    out.append({"date": e[kind], "kind": kind, "catalog": catalog, "id": e["id"], "name": e["name"], "source": link})
    return sorted(out, key=lambda c: (c["date"], c["kind"], c["catalog"], c["id"]), reverse=True)


BULK_DAY = 500  # A day with more changes than this reads as one bulk import line.
LATEST = 10  # Changes shown per catalogue on the page and in the feeds. A bulk import (2,475 model organisms) must not flood them.


def latest(log, catalog):
    """The newest LATEST changes of one catalogue, and the number of changes left out."""
    own = [c for c in log if c["catalog"] == catalog]
    return own[:LATEST], max(len(own) - LATEST, 0)


def digest_body(log, spec_of, heading="h3", today=None):
    """GB 287 demo: changes in the last 1, 7 and 30 days up to the build date. A day over BULK_DAY changes is one bulk line. Up to 5 newest entries per window."""
    today = today or date.today()
    days = Counter(c["date"] for c in log)
    rows = ""
    for label, n in (("Day", 1), ("Week", 7), ("Month", 30)):
        start = (today - timedelta(days=n - 1)).isoformat()
        win = [c for c in log if start <= c["date"] <= today.isoformat()]
        bulk = [c for c in win if days[c["date"]] > BULK_DAY]
        rest = [c for c in win if days[c["date"]] <= BULK_DAY]
        by = Counter(c["catalog"] for c in rest)
        counts = [f'<a href="{PAGE_OF[c]}?sort=added&amp;tier=all">{escape(spec_of[c]["title"])}</a> {k:,}' for c, k in by.most_common()]
        if bulk:
            top = ", ".join(escape(spec_of[c]["title"]) + f" {k:,}" for c, k in Counter(c["catalog"] for c in bulk).most_common(3))
            counts.append(f"bulk import: {len(bulk):,} changes ({top})")
        checked = rest[:5]  # newest first; checked dates mostly equal added dates, so this lists added and checked
        names = ", ".join(f'<a href="entry.html?c={c["catalog"]}&amp;id={escape(c["id"])}">{escape(c["name"])}</a>' for c in checked)
        rows += f'        <tr><td>{label} (from {start})</td><td>{", ".join(counts) or "no changes"}</td><td>{names or "none"}</td></tr>\n'
    return (f'    <{heading}>Digest (demo)</{heading}>\n    <p class="results-warning">Demo. Counts of entry added and checked dates up to the build date, {today}. Not reviewed.</p>\n'
            '    <div class="table-wrap">\n      <table class="grid">\n        <thead><tr><th>Window</th><th>Changes</th><th>Newest entries (up to 5)</th></tr></thead>\n      <tbody>\n' + rows + "      </tbody>\n      </table>\n    </div>\n")


def whatsnew_body(shown, spec_of, heading="h3"):
    """The body of What's new (on about.html#whats-new): changes per day, then the latest 10 changes of each catalogue. Every row links the entry page and its source."""
    row = lambda c: (f'<li>{c["date"]} {c["kind"]}: <a href="entry.html?c={c["catalog"]}&amp;id={escape(c["id"])}">{escape(c["name"])}</a>'
                     + (f' (<a href="{escape(c["source"], {chr(34): "&quot;"})}">source</a>)' if c["source"] else "") + "</li>")
    log = changes(shown)
    days = Counter(c["date"] for c in log)
    def day(d, n):
        if n <= BULK_DAY:
            return f"      <li>{d}: {n:,}</li>\n"
        by = Counter(c["catalog"] for c in log if c["date"] == d)
        top = ", ".join(spec_of[c]["title"] + f" {k:,}" for c, k in by.most_common(3))
        return f"      <li>{d}: bulk import, {n:,} changes ({top})</li>\n"
    html = digest_body(log, spec_of, heading) + f'    <{heading}>Changes per day</{heading}>\n    <ul>\n' + "".join(day(d, n) for d, n in sorted(days.items(), reverse=True)) + "    </ul>\n"
    for catalog in shown:
        top, more = latest(log, catalog)
        if top:
            html += (f'    <{heading}>{escape(spec_of[catalog]["title"])}</{heading}>\n    <ul>\n' + "".join(f"      {row(c)}\n" for c in top)
                     + (f'      <li>and {more:,} more changes. See <a href="{PAGE_OF[catalog]}?sort=added&amp;tier=all">the catalogue</a>.</li>\n' if more else "") + "    </ul>\n")
    return html


def category_body(name, shown, unchecked=None):
    """Subpage summary table and list for one category landing page (GB 243, GB 311)."""
    unchecked = unchecked or {}
    visible = [(c, p, t, s) for c, p, t, s in CATEGORY_PAGES[name][2] if c is None or c in shown]
    if not visible:
        return "    <p>No pages in this category.</p>\n"
    cats = [c for c, *_ in visible if c is not None]
    all_cats = len(cats) == len(visible)
    tot_n = sum(len(shown[c]) for c in cats)
    tot_u = sum(len(unchecked.get(c, [])) for c in cats)
    noun = ("catalogue" if len(cats) == 1 else "catalogues") if all_cats else "pages"
    counted = f"{tot_n:,} checked {'entry' if tot_n == 1 else 'entries'}" + (f" ({tot_u:,} unchecked)" if tot_u else "")
    head = f"{len(visible)} {noun}, {counted}." if all_cats else f"{len(visible)} pages. {counted} in {' and '.join(t for c, _, t, _ in visible if c)}."
    trows, cards = [], []
    for cat, page, title, summary in visible:
        href, label, extra = escape(page), escape(title), ""
        if cat is not None:
            group, u = shown[cat], len(unchecked.get(cat, []))
            n, kinds = len(group), Counter(e.get("kind") for e in group if e.get("kind"))
            trows.append(f'<tr><td><a href="{href}">{label}</a></td><td class="num">{n:,}</td><td class="num">{u:,}</td><td class="num">{len(kinds)}</td><td class="num">{f"{round(100 * n / tot_n)}%" if tot_n else "–"}</td></tr>')
            klist = "".join(f'<li><a href="{href}?kind={quote(str(k))}">{escape(str(k))}</a> <span class="map-why">{c:,}</span></li>' for k, c in sorted(kinds.items(), key=lambda x: (-x[1], str(x[0]))))
            extra = f'<div><span class="map-why"><a href="{href}">{n:,} checked</a></span>' + (f'<span class="map-why"><a href="{href}?tier=all">{u:,} unchecked</a></span>' if u else "") + (f'<details><summary>Types · {len(kinds)}</summary><ul>{klist}</ul></details>' if kinds else "") + "</div>"
        cards.append(f'<article class="entry full"><h3><a href="{href}">{label}</a></h3><p class="behavior">{escape(summary)}</p>{extra}</article>')
    table = (f'<div class="table-wrap"><table class="grid"><caption class="sr">Summary by catalogue</caption><thead><tr><th>Catalogue</th><th class="num">Checked (n)</th><th class="num">Unchecked</th><th class="num">Types</th><th class="num">Share</th></tr></thead><tbody>{"".join(trows)}</tbody></table></div>\n' if len(cats) > 1 else "")
    return f'    <p id="status">{head}</p>\n{table}    <section class="map-group"><h2>{"Catalogues" if all_cats else "Pages"}</h2><div class="map-cards">{"".join(cards)}</div></section>\n'


def category_page(name, shown, unchecked=None, fields=None):
    """One category landing page from category.html. fields: (title, description, body) of a lab page (GB 278)."""
    if fields:
        title, description, body = fields
        fields = {"TITLE": escape(title), "DESCRIPTION": escape(description), "BODY": body}
    else:
        title, description, _ = CATEGORY_PAGES[name]
        fields = {"TITLE": escape(title), "DESCRIPTION": escape(description), "BODY": category_body(name, shown, unchecked)}
    text = re.sub(r"\{\{(TITLE|DESCRIPTION|BODY)\}\}", lambda m: fields[m[1]], (ROOT / "category.html").read_text())
    for key in fields:
        assert "{{" + key + "}}" not in text, "unfilled placeholder in " + name
    return text


AGENT_BUCKETS = (("2 to 5", 2, 5), ("6 to 20", 6, 20), ("21 to 100", 21, 100), ("Over 100", 101, float("inf")), ("Over 1,000", 1001, float("inf")))  # Same buckets as catalogs.js (GB 206, GB 313)
RELATIONSHIPS = ("cooperative", "competitive", "mixed-motive")
SWARM_OBJECTIVES = ("cooperative", "mixed-motive")  # GB 269, owner definition: cooperative or mixed-motive agents with a common objective


def agent_buckets(entry):
    """The Agents filter buckets of an entry: each bucket that its agent count or range overlaps."""
    a = (entry.get("swarm") or {}).get("agents")
    if a is None:
        return []
    lo, hi = (a, a) if isinstance(a, (int, float)) else (a["min"], a["max"])
    return [name for name, start, end in AGENT_BUCKETS if hi >= start and lo <= end]


def hub_body(shown, spec_of, unchecked=None):
    """The body of multiagent.html (GB 218): one link and one count per existing filtered view. No new data field.
    GB 269: the toggle `Swarm only` shows what the owner defines as a swarm: cooperative or mixed-motive agents with a common objective. A row that is not about environments sets `class="nonswarm"`, and the page script hides it."""
    unchecked = unchecked or {}
    unchecked_of = lambda k: [e for e in unchecked.get("evals", []) if e.get("kind") == k]
    kinds = next((g["kinds"] for g in spec_of["evals"].get("kind_groups", []) if g["name"] == "Multi-agent risks"), [])
    count = lambda catalog, test: sum(1 for e in shown.get(catalog, []) if test(e))
    views = [  # (catalogue, link text, query, test)
        ("environments", "Environments of type Swarm", "type=Swarm", lambda e: e.get("type") == "Swarm"),
        ("incidents", "Datasets of type Swarm", "type=Swarm", lambda e: e.get("type") == "Swarm"),
        ("modelorgs", "Model organisms of kind Multi agent collusion", "kind=multi-agent-collusion", lambda e: e.get("kind") == "multi-agent-collusion"),
    ]
    label = lambda n, u=0: f"{n:,} {'entry' if n == 1 else 'entries'}" + (f" + {u:,} unchecked" if u else "")
    rows = ""
    for catalog, text, query, test in views:
        if catalog in shown and shown[catalog]:
            rows += f'      <li class="nonswarm"><a href="{PAGE_OF[catalog]}?{query}">{escape(text)}</a><span>{label(count(catalog, test))}</span></li>\n'
    # GB 322: lead with the cross-catalogue link and featured work; the gap view follows the evaluation rows.
    sections = '    <section><h2>Across catalogues</h2><ul>\n      <li><a href="map.html#group-7-6">Safety map: multi-agent risks (7.6)</a></li>\n    </ul></section>\n' if kinds and shown.get("evals") else ''
    featured = [e for e in shown.get("environments", []) if e.get("type") == "Swarm" and e.get("id") and e.get("name")][:4]
    if featured:
        items = "".join(f'      <li><a href="entry.html?c=environments&amp;id={quote(e["id"])}">{escape(e["name"])}</a></li>\n' for e in featured)
        sections += f'    <section><h2>Featured environments</h2><ul>\n{items}    </ul></section>\n'
    if rows:
        sections += f'    <section class="nonswarm"><h2>Catalogues</h2><ul>{rows}    </ul></section>\n'
    # Environments: the Relationship and Agents filters of GB 206. Each count matches the list the link opens.
    envs = shown.get("environments", [])
    swarm = lambda e: (e.get("swarm") or {}).get("objectives")
    in_swarm = lambda e: swarm(e) in SWARM_OBJECTIVES
    cls = lambda r: ' class="nonswarm"' if r not in SWARM_OBJECTIVES else ""
    rel = "".join(f'        <li{cls(r)}><a href="environments.html?relationship={r}">{r.capitalize()}</a><span>{label(n)}</span></li>\n' for r in RELATIONSHIPS if (n := sum(1 for e in envs if swarm(e) == r)))
    # The Agents rows carry the swarm count and link, which the page script swaps in. A bucket with no swarm environment hides in swarm mode.
    ag = ""
    for b, *_ in AGENT_BUCKETS:
        if n := sum(1 for e in envs if b in agent_buckets(e)):
            s = sum(1 for e in envs if b in agent_buckets(e) and in_swarm(e))
            ag += (f'        <li{"" if s else " class=nonswarm"}><a href="environments.html?agents={quote(b)}" data-swarm="environments.html?agents={quote(b)}&amp;relationship=swarm">{b} agents</a>'
                   f'<span data-swarm="{label(s)}">{label(n)}</span></li>\n')
    for title, items in (("Environments by relationship", rel), ("Environments by number of agents", ag)):
        if items:
            sections += f'    <section><h2>{title}</h2><ul>\n{items}    </ul></section>\n'
    # Evaluations: one link per multi-agent risk kind. The page filters on one kind at a time, so each count matches the list it opens.
    per_kind = "".join(f'        <li class="nonswarm"><a href="evals.html?kind={k}{"&amp;tier=all" if unchecked_of(k) else ""}">{escape(k.replace("-", " ").capitalize())}</a><span>{f"{n:,} + {len(unchecked_of(k)):,} unchecked" if unchecked_of(k) else label(n)}</span></li>\n'
                       for k in kinds if (n := count("evals", lambda e: e.get("kind") == k)) or unchecked_of(k))
    if per_kind:
        sections += '    <section class="nonswarm"><h2>Evaluations by multi-agent risk type</h2><ul>\n' + per_kind + '    </ul></section>\n'
    gaps = [k for k in kinds if shown.get("evals") and not count("evals", lambda e: e.get("kind") == k) and not unchecked_of(k)]
    if gaps:
        sections += '    <section class="nonswarm"><h2>Gaps: no evaluation yet</h2><ul>\n' + "".join(f'      <li>{escape(k.replace("-", " ").capitalize())}</li>\n' for k in gaps) + '    </ul></section>\n'
    if not sections:
        return '    <ul>\n    </ul>\n'
    toggle = ('    <button type="button" class="group-toggle" id="swarm-toggle" aria-pressed="false" title="Swarm: cooperative or mixed-motive agents with a common objective. Only environments record this.">'
              '<span class="tick"></span>Swarm only</button>\n')
    return toggle + f'    <div class="hub-grid">\n{sections}    </div>\n'


def write_feeds(out, shown):
    """feed.json (JSON Feed 1.1) and feed.xml (Atom): the latest LATEST changes of each catalogue, and one summary item for a catalogue with more."""
    log, extra = [], []
    for catalog in shown:
        top, more = latest(changes(shown), catalog)
        log += top
        if more:
            extra.append({"date": top[0]["date"], "kind": "summary", "catalog": catalog, "id": "", "name": f"{more:,} more changes in {catalog}", "source": None})
    log = sorted(log + extra, key=lambda c: c["date"], reverse=True)
    url = lambda c: f"{SITE}entry.html?c={c['catalog']}&id={c['id']}" if c["id"] else SITE + PAGE_OF[c["catalog"]]
    stamp = lambda c: c["date"] + "T00:00:00Z"
    title, home = "GlassBay: what's new", SITE + "about.html#whats-new"
    items = [{"id": f"{url(c)}#{c['kind']}-{c['date']}", "url": url(c), "title": c["name"] if c["kind"] == "summary" else f"{c['kind'].capitalize()}: {c['name']}", "date_published": stamp(c),
              **({"external_url": c["source"]} if c["source"] else {})} for c in log]
    (out / "feed.json").write_text(json.dumps({"version": "https://jsonfeed.org/version/1.1", "title": title, "home_page_url": home, "feed_url": SITE + "feed.json", "items": items},
                                              ensure_ascii=False, indent=1))
    entries_xml = "".join(
        f'<entry><id>{escape(i["id"])}</id><title>{escape(i["title"])}</title><updated>{i["date_published"]}</updated><link href="{escape(i["url"])}"/>'
        + (f'<link rel="related" href="{escape(i["external_url"])}"/>' if "external_url" in i else "") + "</entry>\n" for i in items)
    updated = items[0]["date_published"] if items else "1970-01-01T00:00:00Z"
    (out / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><id>{SITE}feed.xml</id><title>{escape(title)}</title>'
                                  f'<updated>{updated}</updated><link rel="self" href="{SITE}feed.xml"/><link href="{home}"/>\n{entries_xml}</feed>\n')


def social_tags(name, text):
    """Canonical link and Open Graph tags (title, description, type, url) for one page, read from the page's own title and description."""
    title = re.search(r"<title>(.*?)</title>", text)[1]
    description = re.search(r'<meta name="description" content="(.*?)">', text)[1]
    url = SITE if name == "index.html" else SITE + name
    return (f'  <link rel="canonical" href="{url}">\n  <meta property="og:site_name" content="GlassBay">\n  <meta property="og:type" content="website">\n'
            f'  <meta property="og:url" content="{url}">\n  <meta property="og:title" content="{title}">\n  <meta property="og:description" content="{description}">\n'
            f'  <meta property="og:image" content="{SITE}assets/og.png">\n  <meta name="twitter:card" content="summary_large_image">\n')


def catalog_spec_link(name):
    """Footer link to a catalogue specification when docs/catalogues/<catalogue>.md exists."""
    catalog = CATALOG_PAGES[name][0]
    if (ROOT / "docs/catalogues" / f"{catalog}.md").exists():
        return f'      <a href="https://github.com/one-2/glassbay/blob/main/docs/catalogues/{catalog}.md">Catalogue spec</a>\n'
    return ""


def catalog_page(name):
    """One catalogue page from catalog.html."""
    catalog, title, description, noun = CATALOG_PAGES[name]
    source_note = '\n      <p class="behavior">Source repository: <a href="https://github.com/williamcodes/model-organism-zoo">Model Organism Zoo</a>.</p>' if catalog == "modelorgs" else ""
    titles = {page: t for _, page, t, _ in CATEGORY_PAGES["meta.html"][2]}
    source_note += '\n      <p class="behavior">Meta-analysis: ' + ", ".join(f'<a href="{p}">{escape(titles[p])}</a>' for p in RELATED.get(catalog, ())) + ".</p>" if RELATED.get(catalog) else ""
    text = (ROOT / "catalog.html").read_text()
    for key, value in (("TITLE", title), ("DESCRIPTION", description), ("CATALOG", catalog), ("NOUN", noun), ("SOURCE_NOTE", source_note)):
        text = text.replace("{{" + key + "}}", value)
    assert "{{" not in text, "unfilled placeholder in " + name
    return text


# Catalogues too big for the shared search file. data/search.json lists only their counts. The search box loads data/search-<catalogue>.json on the first query.
ON_DEMAND_SEARCH = ("modelorgs",)


def without_rows(entry):
    """GB 266: a catalogue page needs no eval rows of a model card. The entry file and catalogs.json keep them."""
    details = entry.get("details") or {}
    return {**entry, "details": {k: v for k, v in details.items() if k != "reports_evals"}} if "reports_evals" in details else entry


def write_data(out, shown, scores, spec_of, unchecked=None):
    """Split data for the pages, in the shape of catalogs.json. data/<catalogue>.json: one catalogue. data/<catalogue>/<id>.json: one entry.
    data/search.json: the fields that search and the home page read. data/results.json: every result and the entry names.
    unchecked: {catalogue: [candidate, ...]}. Only the catalogue and entry files hold them, not search.json or results.json."""
    unchecked = unchecked or {}
    scores = mark_verified(scores)  # GB 271: rows that a person matched to the paper. catalogs.json keeps the contract rows.
    dump = lambda path, obj: path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    base = {"size_buckets": SPEC["size_buckets"], "enums": SPEC["shared_enums"]}
    for catalog, group in shown.items():
        (out / "data" / catalog).mkdir(parents=True)
        group = group + unchecked.get(catalog, [])
        part = lambda items: {**base, "spec": {catalog: spec_of[catalog]}, "entries": {catalog: items},
                              "results": {k: scores[k] for k in (f"{catalog}/{e['id']}" for e in items) if k in scores}}
        dump(out / "data" / f"{catalog}.json", part([without_rows(e) for e in group]))
        for entry in group:
            dump(out / "data" / catalog / f"{entry['id']}.json", part([entry]))
    lazy = [c for c in shown if c in ON_DEMAND_SEARCH]
    slim = lambda e: {"id": e["id"], "name": e["name"], "behavior": e["behavior"], "kind": e["kind"], "tags": e["tags"], "base_model": e.get("base_model"),
                      "details": {"other_models": (e.get("details") or {}).get("other_models") or []}, "links": {"Paper": e["links"].get("Paper")}}
    dump(out / "data" / "search.json", {"spec": {c: {"emoji": spec_of[c]["emoji"], "title": spec_of[c]["title"]} for c in shown},
                                        "entries": {c: [slim(e) for e in g] for c, g in shown.items() if c not in lazy}, "lazy": {c: len(shown[c]) for c in lazy}})
    for c in lazy:
        dump(out / "data" / f"search-{c}.json", {"entries": [slim(e) for e in shown[c]]})
    # The home search loads this file only when "Include unchecked candidates" is on.
    dump(out / "data" / "search-candidates.json", {"entries": {c: [slim(e) for e in g] for c, g in unchecked.items() if c in shown}})
    # An on-demand catalogue has no results, so the results page needs none of its names. The results page gets normalised rows (GB 194). Entry pages keep the raw rows.
    dump(out / "data" / "results.json", {"names": {f"{c}/{e['id']}": e["name"] for c, g in shown.items() if c not in lazy for e in g}, "results": normalise(scores)})
    # GB 320: the same rows as flat files (CSV, JSON, Parquet). The results page states their counts and sizes.
    table, folder = results_export.write(out, normalise(scores), {f"{c}/{e['id']}": e["name"] for c, g in shown.items() for e in g})
    page = out / "results.html"
    if page.exists():
        page.write_text(results_export.fill(page.read_text(), table, folder))


# Local files that pages and scripts load by name. Each reference gets ?v=<build id>.
VERSIONED = re.compile(r"""(?<![\w/.-])((?:vendor/gridjs/)?[\w.-]+\.(?:js|css)|catalogs\.json|popularity\.json|feed\.json)(?=["'])""")


def eval_cards(shown):
    """GB 207: the links between model cards and evals, from the rows of details.reports_evals that have an id, for both entry pages.
    {"cards": {card id: [{id, name, section}]}, "evals": {eval id: [{id, name, section}]}}. The name is that of the other entry. GB 266: the card page draws the full rows from its own entry file."""
    names = {e["id"]: e["name"] for e in shown.get("evals", [])}
    out = {"cards": {}, "evals": {}}
    for card in sorted(shown.get("modelcards", []), key=lambda c: c["id"]):
        for link in (card.get("details") or {}).get("reports_evals", []):
            if link.get("id") not in names:
                continue
            out["cards"].setdefault(card["id"], []).append({"id": link["id"], "name": names[link["id"]], "section": link["section"]})
            out["evals"].setdefault(link["id"], []).append({"id": card["id"], "name": card["name"], "section": link["section"]})
    return out


def build_id(out):
    """Short hash of every file the pages load. One id for all files, so new HTML never pairs with old JS, CSS or data."""
    digest = hashlib.sha256()
    for path in sorted(p for p in out.rglob("*") if p.is_file() and p.suffix in (".js", ".css", ".json")):
        digest.update(path.relative_to(out).as_posix().encode() + path.read_bytes())
    return digest.hexdigest()[:10]


def add_versions(out):
    """Append ?v=<build id> to quoted references to local .js, .css and .json files in the built .html and .js files, and set BUILD in the scripts. Return the id."""
    version = build_id(out)
    for path in [*out.glob("*.html"), *out.glob("*.js")]:
        text = path.read_text()
        # Scripts build the data/ URLs at run time. They read the id from the constant BUILD.
        path.write_text(VERSIONED.sub(lambda m: f"{m[1]}?v={version}" if (out / m[1]).exists() else m[1], text).replace("'__BUILD__'", f"'{version}'"))
    return version


def build(out=ROOT / "_site"):
    groups = entries()
    scores = results(groups)
    shown = {c: g for c, g in groups.items() if c not in hidden()}
    scores = {k: v for k, v in scores.items() if k.split("/")[0] in shown}
    annotate(scores, groups)  # model.canonical and subjects[].canonical: one name for the spellings of a model (in the glassriver contract)
    lookup = providers()
    for group in groups.values():
        for entry in group:
            entry["inference"], entry["inference_base"] = served(entry, lookup)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    header = render_header(groups)
    unchecked = candidates(groups)
    fill_evaluators(groups, unchecked)  # GB 246
    lab_pages = labs.pages(shown)
    for name in PAGES + tuple(CATALOG_PAGES) + tuple(CATEGORY_PAGES) + tuple(lab_pages):
        if name.endswith(".html"):
            # One header for every page. The page's own nav link gets aria-current.
            current = header.replace(f'<a href="{name}">', f'<a href="{name}" aria-current="page">') if name != "entry.html" else header
            if name in CATALOG_PAGES:
                text = catalog_page(name)
                footer = render_footer(catalog_spec_link(name))
            elif name in CATEGORY_PAGES:
                text = category_page(name, shown, {c: g for c, g in unchecked.items() if c in shown})
                footer = render_footer()
            elif name in lab_pages:
                text = category_page(name, shown, fields=lab_pages[name])
                footer = render_footer()
            else:
                text = (ROOT / name).read_text()
                footer = render_footer()
            if name == "about.html":
                text = text.replace("{{BODY}}", whatsnew_body(shown, SPEC["catalogs"]))
            if name == "multiagent.html":
                text = text.replace("{{BODY}}", hub_body(shown, SPEC["catalogs"], unchecked))
            if name == "eval-datasets.html":
                text = text.replace("{{BODY}}", eval_datasets.eval_datasets_body(shown.get("evals", [])))
            if name == "lineage.html":
                text = text.replace("{{BODY}}", lineage.lineage_body(shown.get("evals", [])))
            if name == "evals-field.html":
                text = text.replace("{{BODY}}", evals_field.body(shown, mark_verified(scores)))
            if name == "index.html":
                # Render the counts into the HTML so they show without JavaScript. search.js overwrites them with the same numbers.
                text = re.sub(r'(data-count="(\w+)">)–', lambda m: m[1] + f"{len(shown.get(m[2], [])):,}", text)
                # Candidates are not in search.json, so the build writes their counts.
                text = re.sub(r'data-cand="(\w+)">', lambda m: m[0] + (f" + {len(unchecked[m[1]]):,} unchecked" if unchecked.get(m[1]) else ""), text)
            assert "<!--HEADER-->" in text, name + " has no header marker"
            assert "<!--FOOTER-->" in text, name + " has no footer marker"
            text = re.sub(r'(<meta name="description" [^\n]*\n)', lambda m: m[1] + social_tags(name, text), text, count=1)
            (out / name).write_text(text.replace("<!--HEADER-->", current + NOSCRIPT).replace("<!--FOOTER-->", footer))
        else:
            shutil.copy(ROOT / name, out / name)
    shutil.copytree(ROOT / "assets", out / "assets")
    shutil.copytree(ROOT / "vendor", out / "vendor")
    for group in unchecked.values():
        for entry in group:
            entry["inference"], entry["inference_base"] = served(entry, lookup)
    (out / "catalogs.json").write_text(json.dumps({"spec": {c: s for c, s in SPEC["catalogs"].items() if c in shown}, "size_buckets": SPEC["size_buckets"], "enums": SPEC["shared_enums"], "entries": shown,
                                                  "candidates": {c: g for c, g in unchecked.items() if c in shown}, "results": scores},
                                                  ensure_ascii=False, separators=(",", ":")))
    write_data(out, shown, scores, SPEC["catalogs"], {c: g for c, g in unchecked.items() if c in shown})
    (out / "data" / "evalcards.json").write_text(json.dumps(eval_cards(shown), ensure_ascii=False, separators=(",", ":")))
    (out / "data" / "map.json").write_text(json.dumps(build_map(shown, SPEC["catalogs"], PAGE_OF, {c: g for c, g in unchecked.items() if c in shown}), ensure_ascii=False, separators=(",", ":")))
    shutil.copy(ROOT / "catalogs/spec.json", out / "catalogs-spec.json")
    write_feeds(out, shown)
    hf_cards.write(shown, scores, out)
    agent_index.write(shown, {c: g for c, g in unchecked.items() if c in shown}, out, SITE)
    add_versions(out)
    (out / ".nojekyll").write_text("")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}sitemap.xml\n")
    pages = [SITE] + [SITE + n for n in (*CATALOG_PAGES, *CATEGORY_PAGES, "whatsnew.html", "map.html", "multiagent.html", "lineage.html", "evals-field.html", "start.html", "eval-datasets.html", "about.html", "results.html", *lab_pages)] + [f"{SITE}entry.html?c={c}&id={e['id']}" for c, g in shown.items() for e in g]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{escape(u)}</loc></url>\n" for u in pages) + "</urlset>\n")
    return groups


if __name__ == "__main__":
    groups = build()
    print(f"Built {sum(map(len, groups.values()))} entries: " + ", ".join(f"{c} {len(g)}" for c, g in groups.items()))
