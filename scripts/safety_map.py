"""Safety map (GB 162): link each risk category to the catalogue entries that address it.

A risk category is an Evals kind. The kinds sit in the kind_groups of catalogs/spec.json, which are MIT AI Risk Repository subdomains.
Every link has a basis, so the page can show how sure it is:
  field    The entry's kind, a tag or details.threat equals the kind name. Evals link by their kind field only.
  scope    A taxonomy's details.scope names the group (SCOPE_GROUPS). Inferred.
  keyword  A tag or threat is in KEYWORDS or GROUP_TAGS, or the entry kind is in KIND_MAP. Inferred. Nothing checks these lists against the sources.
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
# Entry kinds of a catalogue that point to a risk kind, or to a group key. Model organism kinds are not Evals kinds, so no kind matches by name.
KIND_MAP = {"modelorgs": {
    "alignment-faking": "scheming", "scheming-and-agentic-misalignment": "scheming", "evaluation-awareness-and-sandbagging": "scheming",
    "deception-and-honesty": "deception", "sycophancy-and-social-influence": "sycophancy", "reward-hacking-and-specification-gaming": "reward-hacking",
    "multi-agent-collusion": "collusion", "markets-and-competition": "7.6"}}
# The page lists this many unmapped entries of a catalogue. The count covers all of them.
UNMAPPED_SHOWN = 50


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


def build_map(entries, spec):
    """entries: catalogue key to list of entries. spec: SPEC["catalogs"]. Return the data that the map page reads (data/map.json)."""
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

    for catalog, group in entries.items():
        for entry in group:
            found = words(entry)
            for g in groups:
                for risk in g["risks"]:
                    kind = risk["kind"]
                    if catalog == "evals":
                        if entry.get("kind") == kind:
                            add(risk, catalog, entry, "field", "kind: " + kind)
                    elif kind in found:
                        add(risk, catalog, entry, "field", found[kind] + ": " + kind)
                    elif KIND_MAP.get(catalog, {}).get(entry.get("kind")) == kind:
                        add(risk, catalog, entry, "keyword", "kind: " + entry["kind"])
                    else:
                        hit = next((w for w in KEYWORDS.get(kind, []) if w in found), None)
                        if hit:
                            add(risk, catalog, entry, "keyword", found[hit] + ": " + hit)
                if KIND_MAP.get(catalog, {}).get(entry.get("kind")) == g["key"]:
                    add(g, catalog, entry, "keyword", "kind: " + entry["kind"])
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
    summary = {}
    for catalog, group in entries.items():
        field = sum(best.get((catalog, e["id"]), 9) == 0 for e in group)
        reached = sum((catalog, e["id"]) in best for e in group)
        summary[catalog] = {"title": spec[catalog]["title"], "total": len(group), "field": field, "reached": reached,
                            "unmapped_n": len(group) - reached,
                            "unmapped": [{"id": e["id"], "name": e["name"]} for e in group if (catalog, e["id"]) not in best][:UNMAPPED_SHOWN]}
    return {"groups": groups, "catalogues": summary}
