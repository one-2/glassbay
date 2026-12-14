"""Write a Hugging Face style card for every entry.

Output: <out>/cards/<catalog>/<id>/README.md for every entry, and
<out>/cards/models/<hf_id>/.eval_results/safetyzoo-<eval-id>.yaml for each Hub model with results.
Hugging Face keeps .eval_results/ in the model repo, so the folder is per model.
The front matter is YAML. Every value is written with json.dumps, because JSON is valid YAML 1.2.
The script uses the standard library only and makes no network calls.
"""
import json

from entries import SPEC

HF_KEYS = {"pretty_name", "license", "license_name", "license_link", "tags", "base_model", "language",
           "size_categories", "new_version", "safetyzoo"}
RESULT_KEYS = ("dataset", "value", "date", "source", "notes")
NOT_RECORDED = "Not recorded"


def size_bucket(rows):
    """Map a row count to a size bucket of catalogs/spec.json."""
    for limit, label in zip((10**3, 10**4, 10**5, 10**6, 10**7, 10**8, 10**9), SPEC["size_buckets"]):
        if rows < limit:
            return label
    return SPEC["size_buckets"][-1]


def front_matter(entry):
    catalog, details = entry["catalog"], entry["details"]
    meta = {"pretty_name": entry["name"]}
    for key in ("license", "license_name", "license_link"):
        if entry.get(key):
            meta[key] = entry[key]
    meta["tags"] = list(entry["tags"]) + ["safetyzoo", f"safetyzoo-{catalog}", f"kind:{entry['kind']}"]
    hub = [s["hf_id"] for s in entry.get("subjects") or [] if s.get("hf_id")]
    if entry["base_model"]:
        meta["base_model"] = entry["base_model"]
    elif len(hub) > 1:
        meta["base_model"] = hub
    if details.get("languages"):
        meta["language"] = details["languages"]
    if details.get("rows"):
        meta["size_categories"] = [size_bucket(details["rows"])]
    if entry.get("new_version"):
        meta["new_version"] = entry["new_version"]
    meta["safetyzoo"] = {k: entry.get(k) for k in ("id", "catalog", "version", "type", "added", "checked", "subjects", "swarm",
                                                     "source", "details")}
    return meta


def cell(value):
    if value is None or value == "":
        return NOT_RECORDED
    if isinstance(value, dict):
        return ", ".join(f"{k} {v}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    return "\n".join(lines + ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows])


def spread_text(spread):
    return f"{spread['type']} {spread['low']} to {spread['high']}" if spread else None


def body(entry, records):
    swarm, source = entry.get("swarm"), entry.get("source") or {}
    parts = [f"# {entry['name']}", entry["behavior"], "## Model Details", "### Model Sources"]
    subjects = entry.get("subjects")
    if subjects:
        parts.append(table(("Name", "Provider", "Version", "Release date", "Weights", "Hub ID"),
                           [[s.get(k) for k in ("name", "provider", "version", "release_date", "weights", "hf_id")] for s in subjects]))
    else:
        parts.append(f"Subjects: {NOT_RECORDED}.")
    parts.append("\n".join(f"- {label}: {url}" for label, url in entry["links"].items()))
    parts += ["## Bias, Risks, and Limitations", entry["limitation"],
              "## Evaluation", "### Testing Data, Factors & Metrics", entry["setup"]]
    if swarm:
        parts += ["#### Factors", table(("Factor", "Value"), [(k, swarm.get(k)) for k in ("agents", "composition", "objectives", "roles")])]
    parts += ["### Results", entry["evidence"]]
    if records:
        parts.append(table(("Model", "Task", "Metric", "Value", "n", "Spread", "Higher is", "Source", "Locator"),
                           [(r["model"]["name"], r["dataset"]["task_id"], r["metric"], r["value"], f"{r['n']} {r['n_unit']}",
                             spread_text(r.get("spread")), r.get("higher_is"), r["source"]["url"], r["locator"]) for r in records]))
    if source.get("citation"):
        parts += ["## Citation", "**BibTeX:**", "```bibtex\n" + source["citation"] + "\n```"]
    authors = source.get("authors")
    parts += ["## Model Card Authors", "Safety Zoo catalog entry. Source authors: " + (", ".join(authors) if authors else NOT_RECORDED) + "."]
    return "\n\n".join(parts) + "\n"


def readme(entry, records=None):
    meta = front_matter(entry)
    lines = ["---"] + [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in meta.items()] + ["---", ""]
    return "\n".join(lines) + body(entry, records or [])


def eval_results(entry, records):
    """Return Hugging Face eval-results records. Keep only records with model.hf_id, for an eval with hf_benchmark."""
    benchmark = entry["details"].get("hf_benchmark")
    out = []
    for r in records if benchmark else []:
        if not r["model"].get("hf_id"):
            continue
        note = f"n={r['n']} {r['n_unit']}; " + (f"{spread_text(r['spread'])}; " if r.get("spread") else "") + f"at {r['locator']}"
        if r.get("notes"):
            note += f"; {r['notes']}"
        dataset = {"id": benchmark, "task_id": r["dataset"]["task_id"]}
        if r["dataset"].get("revision"):
            dataset["revision"] = r["dataset"]["revision"]
        rec = {"dataset": dataset, "value": r["value"]}
        if r.get("date"):
            rec["date"] = r["date"]
        rec["source"] = {k: v for k, v in r["source"].items() if v}
        rec["notes"] = note
        out.append((r["model"]["hf_id"], rec))
    return out


def yaml_list(records):
    """Write a YAML list of mappings. Each value is JSON."""
    lines = []
    for rec in records:
        for i, (key, value) in enumerate(rec.items()):
            lines.append(("- " if i == 0 else "  ") + f"{key}: {json.dumps(value, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def write(groups, results, out):
    """Write every card under out/cards. Return the number of READMEs and of eval-results files."""
    cards = files = 0
    for catalog, group in groups.items():
        for entry in group:
            folder = out / "cards" / catalog / entry["id"]
            folder.mkdir(parents=True, exist_ok=True)
            records = results.get(entry["id"], []) if catalog == "evals" else []
            (folder / "README.md").write_text(readme(entry, records))
            cards += 1
            by_model = {}
            for hf_id, rec in eval_results(entry, records):
                by_model.setdefault(hf_id, []).append(rec)
            for hf_id, recs in by_model.items():
                target = out / "cards/models" / hf_id / ".eval_results"
                target.mkdir(parents=True, exist_ok=True)
                (target / f"safetyzoo-{entry['id']}.yaml").write_text(yaml_list(recs))
                files += 1
    return cards, files
