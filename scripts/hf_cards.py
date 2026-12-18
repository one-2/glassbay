"""Write a Hugging Face style card for every entry.

Output: <out>/cards/<catalog>/<id>/README.md for every entry, and
<out>/cards/models/<hf_id>/.eval_results/glassbay-<eval-id>.yaml for each Hub model with results.
Hugging Face keeps .eval_results/ in the model repo, so the folder is per model.
The front matter is YAML. Every value is written with json.dumps, because JSON is valid YAML 1.2.
The script uses the standard library only and makes no network calls.
"""
import json

from entries import SPEC

NOT_RECORDED = "Unknown"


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
    meta["tags"] = list(entry["tags"]) + ["glassbay", f"glassbay-{catalog}", f"kind:{entry['kind']}"]
    hub = [s["hf_id"] for s in entry.get("subjects") or [] if s.get("hf_id")]
    models = ([entry["base_model"]] if entry["base_model"] else []) + list(details.get("other_models") or [])
    if len(models) > 1:
        meta["base_model"] = models
    elif models:
        meta["base_model"] = models[0]
    elif len(hub) > 1:
        meta["base_model"] = hub
    if isinstance(details.get("languages"), list) and details["languages"]:
        meta["language"] = details["languages"]
    if details.get("rows"):
        meta["size_categories"] = [size_bucket(details["rows"])]
    if entry.get("new_version"):
        meta["new_version"] = entry["new_version"]
    meta["glassbay"] = {k: entry.get(k) for k in ("id", "catalog", "version", "type", "added", "checked", "subjects", "swarm",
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


def n_text(rec):
    """The sample size with its unit. "?" when the source does not state n."""
    return "?" if rec["n"] is None else f"{rec['n']} {rec['n_unit']}"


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
        parts.append(table(("Model", "Role", "Task", "Metric", "Value", "n", "Spread", "Higher is", "Source", "Locator"),
                           [(r["model"]["name"], r["role"], r["dataset"]["task_id"], r["metric"], r["value"], n_text(r),
                             spread_text(r.get("spread")) or r.get("spread_note"), r.get("higher_is"), r["source"]["url"], r["locator"])
                            for r in records]))
    if source.get("citation"):
        parts += ["## Citation", "**BibTeX:**", "```bibtex\n" + source["citation"] + "\n```"]
    authors = source.get("authors")
    parts += ["## Model Card Authors", "GlassBay catalogue entry. Source authors: " + (", ".join(authors) if authors else NOT_RECORDED) + "."]
    if source.get("evaluator_model"):  # GB 246
        parts.append(f"Evaluator: {source['evaluator_model']} (written by a model, not checked by a person).")
    return "\n\n".join(parts) + "\n"


def readme(entry, records=None):
    meta = front_matter(entry)
    lines = ["---"] + [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in meta.items()] + ["---", ""]
    return "\n".join(lines) + body(entry, records or [])


def eval_results(entry, records):
    """Return Hugging Face eval-results records. Keep only role "eval" records with a known n and a model.hf_id, for an eval with hf_benchmark."""
    benchmark = entry["details"].get("hf_benchmark")
    out = []
    for r in records if benchmark else []:
        if not r["model"].get("hf_id") or r["role"] != "eval" or r["n"] is None:
            continue
        note = f"n={r['n']} {r['n_unit']}; " + (f"{spread_text(r.get('spread')) or r.get('spread_note')}; " if r.get("spread") or r.get("spread_note") else "") + f"at {r['locator']}"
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
            records = results.get(f"{catalog}/{entry['id']}", [])
            (folder / "README.md").write_text(readme(entry, records))
            cards += 1
            by_model = {}
            for hf_id, rec in eval_results(entry, records):
                by_model.setdefault(hf_id, []).append(rec)
            for hf_id, recs in by_model.items():
                target = out / "cards/models" / hf_id / ".eval_results"
                target.mkdir(parents=True, exist_ok=True)
                (target / f"glassbay-{entry['id']}.yaml").write_text(yaml_list(recs))
                files += 1
    return cards, files
