"""GB 283: which evaluations use which datasets, with the licence. A demo. Every link comes from the raw entry, never from a model.
A dataset is the Dataset link of an eval. Its licence is the licence field of that eval entry. "Built on" is an upstream eval that the
entry prose names within WINDOW characters of a reuse phrase, for example "machine translations of WildGuardMix"."""
import re
from html import escape

WINDOW = 60
REUSE = ("translat", "derived from", "based on", "built on", "adapted from", "redistribut", "sourced from", "drawn from", "compiled from", "taken from")
PROSE = ("behavior", "setup", "evidence", "limitation")


def licence(e):
    """The licence text of an entry: its name when the licence is "other", "Unknown" when null."""
    return (e.get("license_name") or "other") if e.get("license") == "other" else e.get("license") or "Unknown"


def upstream(e, evals):
    """Other evals that the prose of e names next to a reuse phrase, sorted by id."""
    text = " ".join(str(e.get(k) or "") for k in PROSE)
    found = set()
    for o in evals:
        name = re.sub(r"\s*\([^)]*\)?", "", o["name"]).strip()
        if o["id"] == e["id"] or len(name) < 6:
            continue
        for m in re.finditer(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text):
            if any(w in text[max(0, m.start() - WINDOW):m.end() + WINDOW].lower() for w in REUSE):
                found.add(o["id"])
    return sorted(found)


def datasets(evals):
    """One row per Dataset link: {"url", "evals": [entry, ...], "built_on": [entry, ...]}, sorted by URL."""
    by_id = {e["id"]: e for e in evals}
    rows = {}
    for e in evals:
        url = (e.get("links") or {}).get("Dataset")
        if url:
            row = rows.setdefault(url, {"url": url, "evals": [], "built_on": []})
            row["evals"].append(e)
            row["built_on"] += [by_id[i] for i in upstream(e, evals) if by_id[i] not in row["built_on"]]
    return [rows[u] for u in sorted(rows)]


def eval_datasets_body(evals):
    """The body of eval-datasets.html: counts, then one table row per dataset."""
    rows = datasets(evals)
    with_link = sum(len(r["evals"]) for r in rows)
    unknown = sum(1 for r in rows for e in r["evals"] if licence(e) == "Unknown")
    link = lambda e: f'<a href="entry.html?c=evals&amp;id={escape(e["id"])}">{escape(e["name"])}</a>'
    head = (f'    <p class="results-warning">Demo. {with_link:,} of {len(evals):,} evaluations link a dataset. {unknown:,} of those give no licence. '
            'The licence is the one in the evaluation entry. Nobody has compared it with the dataset page. "Built on" needs the entry text to name another evaluation next to a word '
            'such as "translations of", so most rows have none.</p>\n')
    if not rows:
        return head
    body = ""
    for r in rows:
        used = ", ".join(link(e) for e in r["evals"])
        lic = "; ".join(sorted({licence(e) for e in r["evals"]}))
        built = ", ".join(f"{link(o)} ({escape(licence(o))})" for o in r["built_on"]) or "&ndash;"
        name = re.sub(r"([/_.-])(?=\w)", r"\1<wbr>", escape(re.sub(r"^https?://(www\.)?", "", r["url"]).removeprefix("huggingface.co/datasets/")))  # GB 333: break at separators
        body += f'        <tr><td><a href="{escape(r["url"], {chr(34): "&quot;"})}">{name}</a></td><td>{used}</td><td>{escape(lic)}</td><td>{built}</td></tr>\n'
    return (head + '    <div class="table-wrap"><table class="grid">\n      <thead><tr><th>Dataset</th><th>Evaluation</th><th>Licence</th><th>Built on (licence)</th></tr></thead>\n'
            f'      <tbody>\n{body}      </tbody>\n    </table></div>\n')
