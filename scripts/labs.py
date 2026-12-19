"""GB 278: one page per lab, built from existing entries only. A lab is the organisation named on a model card. No new data field."""
import re
from collections import defaultdict
from xml.sax.saxutils import escape

ALIAS = {"Google": "Google DeepMind"}  # Gemma cards name Google, Gemini cards name Google DeepMind. One lab page.
FRAMEWORKS = ("preparedness framework", "frontier safety framework")  # Names that a card carries in its tags.
entry_link = lambda catalog, e: f'<a href="entry.html?c={catalog}&amp;id={escape(e["id"])}">{escape(e["name"])}</a>'


def lab_of(entry):
    """The lab of an entry: its source organisation, with aliases merged. Empty when the entry names none."""
    name = ((entry.get("source") or {}).get("organisation") or "").strip()
    return ALIAS.get(name, name)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def page_name(name):
    return f"lab-{slug(name)}.html"


def lab_names(shown):
    """Labs that have at least one model card, sorted by name."""
    return sorted({lab_of(c) for c in shown.get("modelcards", [])} - {""})


def list_html(title, rows, none):
    body = "".join(f"        <li>{r}</li>\n" for r in rows) or f'        <li><span class="map-none">{none}</span></li>\n'
    return f"    <section><h2>{title}</h2><ul>\n{body}    </ul></section>\n"


def lab_body(name, shown):
    cards = sorted((c for c in shown.get("modelcards", []) if lab_of(c) == name), key=lambda c: c["name"])
    evals = {e["id"]: e for e in shown.get("evals", [])}
    models, reported, frameworks = {}, defaultdict(list), defaultdict(list)
    for c in cards:
        for s in c.get("subjects") or []:
            models.setdefault(s["name"], s)
        for r in (c.get("details") or {}).get("reports_evals") or []:
            if r.get("id") in evals:   # GB 266: a row with no id names an eval that the site does not hold
                reported[r["id"]].append(c)
        for f in FRAMEWORKS:
            if f in (c.get("tags") or []):
                frameworks[f].append(c)
    incidents = [e for e in shown.get("incidents", []) if lab_of(e) == name]
    n = lambda k: f"{k:,}"
    sections = list_html(f"Model cards ({n(len(cards))})", [
        f'{entry_link("modelcards", c)} <span class="map-why">{escape((c.get("source") or {}).get("published") or "date unknown")}</span>' for c in cards], "None.")
    sections += list_html(f"Models covered ({n(len(models))})", [
        escape(m["name"]) + (f' <span class="map-why">{escape(m["release_date"])}, {escape(m.get("weights") or "unknown")} weights</span>' if m.get("release_date") else "") for m in models.values()], "None.")
    sections += list_html(f"Evaluations its cards report ({n(len(reported))})", [
        f'{entry_link("evals", evals[i])} <span class="map-why">{n(len(cs))} {"card" if len(cs) == 1 else "cards"}</span>' for i, cs in reported.items()],
        "No card of this lab links an evaluation of this site.")
    sections += list_html("Safety framework named in card tags", [
        f'{escape(f.title())} <span class="map-why">{n(len(cs))} of {n(len(cards))} cards</span>' for f, cs in frameworks.items()], "No card of this lab names a framework in its tags.")
    sections += list_html(f"Datasets and incident reports published by this lab ({n(len(incidents))})", [entry_link("incidents", e) for e in incidents], "None.")
    return f'    <div class="hub-grid">\n{sections}    </div>\n'


def index_body(shown):
    rows = ""
    for name in lab_names(shown):
        k = sum(1 for c in shown["modelcards"] if lab_of(c) == name)
        rows += f'      <li><a href="{page_name(name)}">{escape(name)}</a><span>{k:,} {"card" if k == 1 else "cards"}</span></li>\n'
    return f'    <section class="hub-grid"><ul>\n{rows}    </ul></section>\n' if rows else "    <p>No labs.</p>\n"


NOTE = ("A lab is the organisation named on a model card. Everything here comes from existing entries. Each name links to its entry, which shows the source. "
        "Nobody has checked that the lists are complete.")


def pages(shown):
    """{file name: (title, description, body)} for the index and each lab."""
    out = {"labs.html": ("Labs", "Links each lab that publishes model cards to its models, the evaluations its cards report and its safety framework. " + NOTE, index_body(shown))}
    for name in lab_names(shown):
        out[page_name(name)] = (name, f"Model cards of {name}, the models they cover, the evaluations they report and the framework they name. " + NOTE, lab_body(name, shown))
    return out
