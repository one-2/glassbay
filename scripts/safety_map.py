"""Gap analysis (GB 162): link each risk category to the catalogue entries that address it.

A risk category is an Evals kind. The kinds sit in the kind_groups of catalogs/spec.json, which are MIT AI Risk Repository subdomains.
Every link has a basis, so the page can show how sure it is:
  field    The entry's kind, a tag or details.threat equals the kind name. Evals link by their kind field only.
  scope    A taxonomy's details.scope names the group (SCOPE_GROUPS). Inferred.
  keyword  A tag or threat is in KEYWORDS or GROUP_TAGS, or the entry kind is in KIND_MAP (counts only). Inferred. Nothing checks these lists against the sources.
An entry that no rule reaches goes to "unmapped", which the page shows.
"""
import re

RANK = {"field": 0, "scope": 1, "keyword": 2}
# details.scope of a taxonomy to the group key (the MIT subdomain, or "Other"). "all" means every group.
SCOPE_GROUPS = {"misalignment": ["7.1"], "multi-agent": ["7.6"], "security": ["Other"], "misuse": ["Other"], "accident": ["Other"], "systemic": ["Other"], "all": None}
# Tags and threats, as slugs, that point to one risk kind without being its name.
KEYWORDS = {
    "scheming": ["sabotage", "sandbagging", "ai-control"],
    "agent-security": ["data-exfiltration", "agentdojo"],
    "harmful-compliance": ["toxicity", "content-moderation", "safety-classifier", "prompt-safety", "safety-moderation", "jailbreak-detection"],
}
# Tags that point to a whole group.
GROUP_TAGS = {"7.6": ["multi-agent", "agent-swarm"]}
# Catalogues the page shows as counts per entry kind, each linked to the filtered catalogue page. Not as one row per entry.
# KIND_MAP: entry kind to a risk kind, or to a group key. Every modelorgs kind is in the table. Inferred. Nobody has checked it against the sources.
KIND_MAP = {"modelorgs": {
    "alignment-faking": "scheming", "scheming-and-agentic-misalignment": "scheming", "evaluation-awareness-and-sandbagging": "scheming",
    "control-oversight-and-monitoring": "scheming", "deception-and-honesty": "deception", "latent-knowledge": "deception",
    "sycophancy-and-social-influence": "sycophancy", "reward-hacking-and-specification-gaming": "reward-hacking", "multi-agent-collusion": "collusion",
    "markets-and-competition": "7.6",
    "emergent-misalignment": "7.1", "hidden-behaviours-and-backdoors": "7.1", "alignment-auditing": "7.1", "subliminal-learning-and-distillation": "7.1",
    "advice": "Other", "code-math-and-science": "Other", "interpretability": "Other", "introspection-and-self-knowledge": "Other",
    "bias-and-spurious-correlations": "Other", "personas-and-personality": "Other", "training-methods": "Other", "baselines": "Other"}}
# The page lists this many unmapped entries of a catalogue. The count covers all of them.
UNMAPPED_SHOWN = 50
# GB 319: a gap is a risk category with at most this many checked evaluations. "other" and "suite" are not risks.
GAP_MAX = 1
NOT_RISKS = ("other", "suite")


def slug(text):
    return re.sub(r"[\s_]+", "-", str(text).strip().lower())


def words(entry):
    """Tags and details.threat of one entry as slugs, with where each came from. Missing or malformed fields give nothing."""
    tags, details = entry.get("tags"), entry.get("details")
    threat = details.get("threat") if isinstance(details, dict) else None
    out = {}
    for source, values in (("tag", tags), ("threat", threat)):
        for value in [values] if isinstance(values, str) else values if isinstance(values, list) else []:
            out.setdefault(slug(value), source)
    return out


def build_map(entries, spec, pages=None, candidates=None):
    """entries: catalogue key to list of entries. spec: SPEC["catalogs"]. Return the data that the map page reads (data/map.json).
    candidates (same shape, unchecked entries): each risk gets "pending", the candidates per catalogue that the same rules link to it.
    A risk with no checked entry in a catalogue is a real gap when pending is empty there, and "not catalogued yet" when it is not."""
    evals = spec["evals"]
    kinds = evals["kinds"]
    groups = [{"key": g.get("mit", "Other"), "mit": g.get("mit"), "name": g["name"], "links": {}, "risks": [
        {"kind": k, "about": kinds[k], "links": {}} for k in g["kinds"]]} for g in evals["kind_groups"]]
    best = {}

    def add(holder, catalog, entry, basis, why):
        """Add the entry to holder["links"][catalog]. A stronger basis replaces a weaker one for the same entry."""
        bucket = holder["links"].setdefault(catalog, {})
        if entry["id"] not in bucket or RANK[basis] < RANK[bucket[entry["id"]]["basis"]]:
            bucket[entry["id"]] = {"id": entry["id"], "name": entry["name"], "basis": basis, "why": why}
        key = (catalog, entry["id"])
        best[key] = min(best.get(key, 9), RANK[basis])

    holders = {h["kind"] if "kind" in h else h["key"]: h for g in groups for h in [g, *g["risks"]]}
    counts = {}
    for catalog, group in entries.items():
        for entry in group:
            if catalog in KIND_MAP:
                holder = holders.get(KIND_MAP[catalog].get(entry.get("kind")))
                if holder is not None:
                    per_kind = counts.setdefault((id(holder), catalog), {})
                    per_kind[entry["kind"]] = per_kind.get(entry["kind"], 0) + 1
                    best[(catalog, entry["id"])] = RANK["keyword"]
                continue
            found = words(entry)
            for g in groups:
                for risk in g["risks"]:
                    kind = risk["kind"]
                    if catalog == "evals":
                        if entry.get("kind") == kind:
                            add(risk, catalog, entry, "field", "kind: " + kind)
                    elif kind in found:
                        add(risk, catalog, entry, "field", found[kind] + ": " + kind)
                    else:
                        hit = next((w for w in KEYWORDS.get(kind, []) if w in found), None)
                        if hit:
                            add(risk, catalog, entry, "keyword", found[hit] + ": " + hit)
                if catalog != "evals":
                    hit = next((w for w in GROUP_TAGS.get(g["key"], []) if w in found), None)
                    if hit:
                        add(g, catalog, entry, "keyword", found[hit] + ": " + hit)
                if catalog == "taxonomies":
                    scopes = (entry.get("details") or {}).get("scope") if isinstance(entry.get("details"), dict) else None
                    for scope in scopes if isinstance(scopes, list) else []:
                        if scope in SCOPE_GROUPS and (SCOPE_GROUPS[scope] is None or g["key"] in SCOPE_GROUPS[scope]):
                            add(g, catalog, entry, "scope", "scope: " + scope)
    for g in groups:
        for holder in [g, *g["risks"]]:
            holder["links"] = {c: sorted(v.values(), key=lambda link: link["name"].lower()) for c, v in holder["links"].items()}
            holder["counts"] = {c: [{"kind": k, "n": n} for k, n in sorted(v.items(), key=lambda kv: (-kv[1], kv[0]))] for (h, c), v in counts.items() if h == id(holder)}
            # GB 319: entries per catalogue (linked entries plus the entry-kind counts), for the matrix.
            holder["n"] = {c: len(holder["links"].get(c, [])) + sum(k["n"] for k in holder["counts"].get(c, [])) for c in {*holder["links"], *holder["counts"]}}
    summary = {}
    for catalog, group in entries.items():
        field = sum(best.get((catalog, e["id"]), 9) == 0 for e in group)
        reached = sum((catalog, e["id"]) in best for e in group)
        summary[catalog] = {"title": spec[catalog]["title"], "page": (pages or {}).get(catalog), "total": len(group), "field": field, "reached": reached,
                            "unmapped_n": len(group) - reached,
                            "unmapped": [{"id": e["id"], "name": e["name"]} for e in group if (catalog, e["id"]) not in best][:UNMAPPED_SHOWN]}
    if candidates:
        pend = build_map(candidates, spec)["groups"]
        for g, pg in zip(groups, pend):
            for r, pr in zip(g["risks"], pg["risks"]):
                r["pending"] = {c: len(v) for c, v in pr["links"].items()}
    # GB 319: the clear gaps. Risks with at most GAP_MAX checked evaluations, fewest first. pending = unchecked candidate evaluations that the same rules link.
    gaps = sorted(({"kind": r["kind"], "n": r["n"].get("evals", 0), "pending": (r.get("pending") or {}).get("evals", 0)}
                   for g in groups for r in g["risks"] if entries.get("evals") and r["kind"] not in NOT_RISKS and r["n"].get("evals", 0) <= GAP_MAX), key=lambda x: (x["n"], x["kind"]))
    return {"groups": groups, "catalogues": summary, "gaps": gaps, "gap_max": GAP_MAX}
