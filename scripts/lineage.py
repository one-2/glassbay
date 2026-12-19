"""GB 282: eval lineage, a demo. Edges come from the raw entry text only, never from a model.
An edge is one of: (1) the field new_version (the old entry is superseded by the new one); (2) a sentence in an eval's own prose
that names another eval within WINDOW characters of a relation phrase, for example "machine translations of WildGuardMix"."""
import re
from html import escape

WINDOW = 60
# Relation phrase to label. The label reads "<this entry> <label> <other entry>".
RELATIONS = (("translat", "translates"), ("supersede", "supersedes"), ("successor", "supersedes"), ("extension of", "extends"), ("extends", "extends"),
             ("derived from", "derives from"), ("adapted from", "derives from"), ("based on", "derives from"), ("built on", "derives from"))
PROSE = ("behavior", "setup", "evidence", "limitation")


def short(name):
    """The name without a trailing parenthesis, for example "Sorry-Bench (2025/03)" gives "Sorry-Bench"."""
    return re.sub(r"\s*\([^)]*\)?", "", name).strip()


def edges(evals):
    """Edges between the given eval entries: [{"from", "to", "label", "quote"}]. quote is the source text that names the link, "" for new_version."""
    ids = {e["id"] for e in evals}
    out = {}
    for e in evals:
        if e.get("new_version") in ids and e["new_version"] != e["id"]:
            out[(e["new_version"], e["id"])] = {"from": e["new_version"], "to": e["id"], "label": "supersedes", "quote": ""}
        text = " ".join(str(e.get(k) or "") for k in PROSE)
        for other in evals:
            name = short(other["name"])
            if other["id"] == e["id"] or len(name) < 6:
                continue
            for m in re.finditer(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text):
                window = text[max(0, m.start() - WINDOW):m.end() + WINDOW]
                hit = next((label for word, label in RELATIONS if word in window.lower()), None)
                if hit:
                    out.setdefault((e["id"], other["id"]), {"from": e["id"], "to": other["id"], "label": hit, "quote": window.strip()})
    return sorted(out.values(), key=lambda x: (x["from"], x["to"]))


def components(edge_list):
    """Connected groups of ids, each a sorted list, from the edge list."""
    parent = {}
    find = lambda x: x if parent.setdefault(x, x) == x else find(parent[x])
    for e in edge_list:
        parent[find(e["from"])] = find(e["to"])
    groups = {}
    for x in list(parent):
        groups.setdefault(find(x), []).append(x)
    return sorted(sorted(g) for g in groups.values())


def lineage_body(evals):
    """The body of lineage.html: a plain graph per group of linked evals, then the counts. Every number comes from the entries."""
    names = {e["id"]: e["name"] for e in evals}
    found = edges(evals)
    n = len(found)
    head = (f'    <p class="results-warning">Demo. {n:,} link{"" if n == 1 else "s"} between {len(evals):,} evaluations. A link needs the entry text to name another '
            'entry next to a word such as "translation of" or "derived from", or an entry to set <code>new_version</code>. Nothing is guessed, so most evaluations have no link yet.</p>\n')
    if not found:
        return head
    body = ""
    for group in components(found):
        rows = [e for e in found if e["from"] in group]
        body += '    <section class="lineage"><ul>\n'
        for e in rows:
            link = lambda i: f'<a href="entry.html?c=evals&amp;id={escape(i)}">{escape(names[i])}</a>'
            body += f'      <li>{link(e["from"])} <span class="arrow" aria-hidden="true">&rarr;</span> <span class="label">{escape(e["label"])}</span> {link(e["to"])}'
            body += f'<div class="map-why">&ldquo;{escape(e["quote"])}&rdquo;</div>' if e["quote"] else ""
            body += "</li>\n"
        body += "    </ul></section>\n"
    return head + body
