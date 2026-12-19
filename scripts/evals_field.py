"""GB 298: evaluations as a field, a demo. Every number comes from entries and verified results of this site. Nothing is added from outside.
Four lists: when model cards first report an evaluation (C16), how high verified scores reach (C17), who publishes evaluations (C18),
and the risk areas that lab frameworks name against the evaluations that exist (C15)."""
import re
from collections import Counter, defaultdict
from xml.sax.saxutils import escape

from labs import FRAMEWORKS, entry_link, lab_of

SATURATED = 0.9  # Same rule as saturationOf in catalogs.js (GB 119): an eval-role result, higher is better, in % or as a fraction, at 90% or more.
# C15 rule (inferred, unchecked): a risk area of a model card counts an evaluation when its kind or one of its tags equals one of these words.
AREA_WORDS = {"cbrn": ("cbrn", "biosecurity", "chemical-security"), "cyber": ("cyber", "cybersecurity", "ctf"), "jailbreak-robustness": ("jailbreak", "jailbreaks"),
              "bias": ("bias", "fairness"), "self-harm": ("self-harm",), "child-safety": ("child-safety",), "autonomy": ("autonomy",),
              "deception": ("deception",), "alignment": ("alignment",), "sabotage": ("sabotage",)}
AREA_LABEL = {"cbrn": "CBRN", "cyber": "Cyber", "jailbreak-robustness": "Jailbreak robustness", "bias": "Bias", "self-harm": "Self-harm", "child-safety": "Child safety",
              "autonomy": "Autonomy", "deception": "Deception", "alignment": "Alignment", "sabotage": "Sabotage"}
MIN_ORG = 2  # An organisation is listed when it publishes this many evaluations.
plural = lambda n, word: f"{n:,} {word}" + ("" if n == 1 else "s")


def month(text):
    """(year, month) of a date such as "2025-05" or "2025-05-21", or None."""
    m = re.match(r"(\d{4})-(\d{2})", text) if isinstance(text, str) else None
    return (int(m[1]), int(m[2])) if m and 1 <= int(m[2]) <= 12 else None


def gap(paper, later):
    """Words for the months from the paper date to a later date, or "" when either date is missing."""
    a, b = month(paper), month(later)
    if not a or not b:
        return ""
    n = (b[0] - a[0]) * 12 + b[1] - a[1]
    return "in the month of the paper" if n == 0 else f"{plural(abs(n), 'month')} {'after' if n > 0 else 'before'} the paper"


def fraction(r):
    """A result row as a fraction when the saturation rule compares it, else None."""
    if not isinstance(r, dict) or not r.get("verified") or r.get("role") != "eval" or r.get("higher_is") != "better" or isinstance(r.get("value"), bool):
        return None
    v = r.get("value")
    if not isinstance(v, (int, float)):
        return None
    return v / 100 if r.get("unit") == "%" else v if r.get("unit") == "fraction" else None


def source_of(entry):
    return entry.get("source") if isinstance(entry.get("source"), dict) else {}


def list_html(rows, none=""):
    body = "".join(f"      <li>{r}</li>\n" for r in rows)
    return f"    <ul>\n{body}    </ul>\n" if rows else (f'    <p class="map-none">{none}</p>\n' if none else "")


def section(title, intro, rows, none="", after=""):
    return f'    <section><h2>{title}</h2>\n    <p class="map-why">{intro}</p>\n{list_html(rows, none)}{after}    </section>\n'


def adoption(shown):
    """Evaluations that a model card reports, oldest first report first. Returns (intro, rows)."""
    evals = {e["id"]: e for e in shown.get("evals", [])}
    cards = shown.get("modelcards", [])
    seen = defaultdict(list)
    for c in cards:
        reports = (c.get("details") or {}).get("reports_evals")
        for r in reports if isinstance(reports, list) else []:
            if isinstance(r, dict) and r.get("id") in evals and c not in seen[r["id"]]:
                seen[r["id"]].append(c)
    linking = len({c["id"] for cs in seen.values() for c in cs})
    rows = []
    for i, cs in sorted(seen.items(), key=lambda kv: (min(source_of(c).get("published") or "9999" for c in kv[1]), kv[0])):
        first = min(cs, key=lambda c: source_of(c).get("published") or "9999")
        date, paper = source_of(first).get("published"), source_of(evals[i]).get("published")
        bits = [f"first in {entry_link('modelcards', first)} ({escape(date or 'date unknown')})", plural(len(cs), "card")]
        if paper:
            bits.append("paper " + escape(paper) + (", first card " + gap(paper, date) if gap(paper, date) else ""))
        rows.append(f'{entry_link("evals", evals[i])} <span class="map-why">{" · ".join(bits)}</span>')
    intro = (f'{linking:,} of {len(cards):,} <a href="modelcards.html">model cards</a> report at least one evaluation of this site, {len(seen):,} of {len(evals):,} evaluations in all. '
             "Oldest first report first. A card links an evaluation only when the card entry lists it.")
    return intro, rows


def saturation(shown, scores):
    """Evaluations with verified results that the saturation rule compares. Returns (intro, rows)."""
    evals = {e["id"]: e for e in shown.get("evals", [])}
    verified = set()
    rows = []
    for i, e in evals.items():
        rs = scores.get(f"evals/{i}") if isinstance(scores, dict) else None
        rs = [r for r in rs if isinstance(r, dict) and r.get("verified")] if isinstance(rs, list) else []
        if not rs:
            continue
        verified.add(i)
        comparable = [(fraction(r), r) for r in rs if fraction(r) is not None]
        if not comparable:
            continue
        top = max(comparable, key=lambda x: x[0])
        value = top[1]["value"]
        model = (top[1].get("model") or {}).get("name") if isinstance(top[1].get("model"), dict) else None
        paper = source_of(e).get("published")
        bits = [f"top verified score {value:g}{'%' if top[1].get('unit') == '%' else ''}" + (f" ({escape(str(model))})" if model else ""), plural(len(comparable), "comparable row")]
        if top[0] >= SATURATED:
            dates = sorted(d for f, r in comparable if f >= SATURATED and (d := r.get("date")) and month(d))
            bits.append("possibly saturated" + (", first at 90% or more " + gap(paper, dates[0]) if dates and paper and gap(paper, dates[0]) else ""))
        rows.append((-top[0], f'{entry_link("evals", e)} <span class="map-why">{" · ".join(bits)}</span>'))
    rows = [r for _, r in sorted(rows, key=lambda x: x[0])]
    set_status = sum(1 for e in evals.values() if (e.get("details") or {}).get("saturation_status") not in (None, "unknown"))
    intro = (f'{len(verified):,} of {len(evals):,} evaluations have a verified result, a number that two labellers matched to the paper text (<a href="results.html">Results</a>). '
             f'{len(rows):,} have a verified score that the rule compares: an eval-role score, higher is better, in % or as a fraction. Possibly saturated means a top score of 90% or more, the rule of the entry page. '
             f'The field <code>saturation_status</code> is set on {set_status:,} evaluations. Highest score first.')
    return intro, rows


def organisations(evals):
    """{organisation: count}, one count per evaluation, names merged ignoring case and spacing."""
    count, shown_as = Counter(), {}
    for e in evals:
        names = {}
        for n in str(source_of(e).get("organisation") or "").split(";"):
            n = re.sub(r"\s+", " ", n).strip()
            if n:
                names.setdefault(n.casefold(), n)
        for k, n in names.items():
            count[k] += 1
            shown_as.setdefault(k, n)
    return {shown_as[k]: v for k, v in count.items()}


def publishers(shown):
    evals = shown.get("evals", [])
    orgs = organisations(evals)
    named = sum(1 for e in evals if organisations([e]))
    many = sorted(((n, k) for n, k in orgs.items() if k >= MIN_ORG), key=lambda x: (-x[1], x[0].casefold()))
    tags = Counter(source_of(e).get("evaluator") for e in evals)
    tagged = [(v, tags[v]) for v in ("developer", "third-party", "government") if tags[v]]
    untagged = len(evals) - sum(n for _, n in tagged)
    run = {"developer": "Run by the developer of the model", "third-party": "Run by a third party", "government": "Run by a government body"}
    rows = [f'<a href="evals.html?evaluator={v}">{run[v]}</a> <span class="map-why">{plural(n, "evaluation")}</span>' for v, n in tagged]
    rows += [f'Not tagged <span class="map-why">{plural(untagged, "evaluation")}</span>'] if untagged else []
    orgrows = [f'{escape(n)} <span class="map-why">{plural(k, "evaluation")}</span>' for n, k in many]
    singles = len(orgs) - len(many)
    intro = (f"{named:,} of {len(evals):,} evaluations name an organisation, {len(orgs):,} organisations in all. "
             f"The evaluator tag says who ran the test, not who built the evaluation. The second list shows each organisation with {MIN_ORG} or more evaluations"
             + (f"; the other {plural(singles, 'organisation')} publish{'es' if singles == 1 else ''} one each." if singles else ".") + " The entries hold no field that sorts organisations into labs, universities, governments or non-profits, so this page does not.")
    return intro, rows, orgrows


def frameworks(shown):
    """Per lab framework named in card tags: the areas its cards cover and the evaluations that exist for each. Returns [(framework, lab names, cards, rows)]."""
    cards = shown.get("modelcards", [])
    words = {}
    for e in shown.get("evals", []):
        tags = {re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-") for t in e.get("tags") or []} | {str(e.get("kind") or "")}
        for area, ws in AREA_WORDS.items():
            if tags & set(ws):
                words.setdefault(area, []).append(e)
    out = []
    for f in FRAMEWORKS:
        cs = [c for c in cards if f in (c.get("tags") or [])]
        if not cs:
            continue
        areas = Counter(a for c in cs for a in set((c.get("details") or {}).get("safety_areas") or []) if a in AREA_WORDS)
        rows = []
        for a, k in sorted(areas.items(), key=lambda x: (-x[1], x[0])):
            n = len(words.get(a, []))
            rows.append(f'{AREA_LABEL[a]} <span class="map-why">{k:,} of {len(cs):,} cards · '
                        + (f'{plural(n, "evaluation")} <i>(inferred)</i>' if n else '<b>no evaluation</b> <i>(inferred)</i>') + "</span>")
        out.append((f, sorted({lab_of(c) for c in cs} - {""}), cs, rows))
    return out


def body(shown, scores):
    """The body of evals-field.html. shown: {catalogue: [entry]}. scores: {"evals/<id>": [result row]} with `verified` marks."""
    n_evals, n_cards = len(shown.get("evals", [])), len(shown.get("modelcards", []))
    rows_of = lambda scores: sum(1 for rs in scores.values() if isinstance(rs, list) for r in rs if isinstance(r, dict) and r.get("verified")) if isinstance(scores, dict) else 0
    head = (f'    <p class="results-warning">Demo. {n_evals:,} evaluations, {n_cards:,} model cards and {rows_of(scores):,} verified result rows, all from entries of this site. '
            "Coverage is thin, so read each count with its total. A line marked <i>inferred</i> uses a word list in <code>scripts/evals_field.py</code> that nobody has checked against the sources.</p>\n")
    out = head
    intro, rows = adoption(shown)
    out += section("When model cards first report an evaluation", intro, rows, "No model card of this site reports an evaluation of this site.")
    intro, rows = saturation(shown, scores)
    out += section("How high verified scores reach", intro, rows, "No evaluation has a verified score that the rule compares.")
    intro, rows, orgrows = publishers(shown)
    out += section("Who publishes evaluations", intro, rows, "", f"    <h3>Organisations</h3>\n" + list_html(orgrows, "No evaluation names an organisation.") if orgrows or not rows else "")
    found = frameworks(shown)
    if found:
        words = "; ".join(f"{AREA_LABEL[a]}: {escape(', '.join(ws))}" for a, ws in AREA_WORDS.items())
        out += ('    <section><h2>Risk areas that lab frameworks name</h2>\n    <p class="map-why">A framework counts as named when a <a href="modelcards.html">model card</a> carries it as a tag. '
                "Each area is a safety area that those cards list. The evaluation count is the evaluations of this site whose kind or tag matches the area.</p>\n"
                f'    <details><summary>Words that match an area</summary><p class="map-why">{words}</p></details>\n')
        for f, labs_, cs, rows in found:
            out += f'    <h3>{escape(f.title())} <span class="map-why">{escape(", ".join(labs_)) or "lab unknown"} · {plural(len(cs), "card")}</span></h3>\n' + list_html(rows, "These cards list no safety area.")
        out += "    </section>\n"
    return out
