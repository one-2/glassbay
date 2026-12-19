"""Validate catalog entries (evals, control, interp, incidents) against catalogs/spec.json."""
import datetime
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "catalogs/spec.json").read_text())
FIELDS = {"version", "catalog", "id", "name", "kind", "type", "added", "params", "base_model", "base_model_url",
          "license", "tags", "behavior", "setup", "evidence", "limitation", "links", "details"}
OPTIONAL = set(SPEC["shared"]["fields"]) | {"tier", "description"}  # tier: see SPEC["tier"]. description: a candidate only, written by a model (see CANDIDATE_DESCRIPTIONS).
ENUMS = SPEC["shared_enums"]
STYLE = SPEC["style"]
PROTECTED = re.compile(r"`[^`\n]*`|https?://\S+|<[^>\n]*>|\{[^}\n]*\}|\]\([^)\n]*\)")
SPELL_WORD = re.compile(r"(?<![\w/.<:_`-])([A-Za-z]+)(?![\w/<>`_-]|\.(?:json|js|md|html|py|txt|yaml)\b)")
HF_ID = re.compile(r"[\w][\w.-]*/[\w.-]+")
# package/task. The entry page shows it inside a shell command, so no other character is allowed.
INSPECT_TASK = re.compile(r"[a-z0-9_]+/[a-z0-9_]+")
_RS = r'(?:unknown|".+?" <https://[A-Za-z0-9][A-Za-z0-9.-]*(?:[:/?#][^\s<>"]*)?>)'
RUN_SOURCE = re.compile(rf"harness: ({_RS}) \| version: ({_RS}) \| setup: ({_RS})")
DOCKER_IMAGE = re.compile(r"[a-z0-9][a-z0-9_./-]*:[A-Za-z0-9_.-]+@sha256:[0-9a-f]{64}")
INSPECT_REPO_TASK = re.compile(r"[A-Za-z0-9_./-]+\.py@[A-Za-z0-9_]+")


def _spelling(word):
    """Return the Australian spelling of a US word, or None."""
    low = word.lower()
    if low not in STYLE["spelling"] or (low in STYLE["lowercase_only"] and word != low):
        return None
    new = STYLE["spelling"][low]
    return new.upper() if word.isupper() else new[0].upper() + new[1:] if word[0].isupper() else new


def _outside_code(text, change):
    """Apply change to each word outside code spans, URLs, tags and link targets."""
    out, last = [], 0
    for m in PROTECTED.finditer(text):
        out.append(SPELL_WORD.sub(change, text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(SPELL_WORD.sub(change, text[last:]))
    return "".join(out)


def us_spellings(text):
    """List the US spellings in prose. See style in catalogs/spec.json."""
    found = []
    _outside_code(text, lambda m: found.append(m.group(1)) or m.group(0) if _spelling(m.group(1)) else m.group(0))
    return found


def australian(text):
    """Convert the US spellings in prose to Australian English."""
    return _outside_code(text, lambda m: _spelling(m.group(1)) or m.group(0))


PROSE = ("behavior", "setup", "evidence", "limitation")


def check_base(card):
    """base_model is a Hugging Face ID, and base_model_url links it."""
    base, url = card.get("base_model"), card.get("base_model_url")
    if base is not None and not (isinstance(base, str) and HF_ID.fullmatch(base)):
        raise ValueError("base_model must be a Hugging Face repository ID or null")
    if url != ("https://huggingface.co/" + base if base else None):
        raise ValueError("base_model_url must be the Hugging Face page of base_model, or null when base_model is null")


def check_detail(name, rule, value):
    kind = rule["type"]
    if kind == "int":
        ok = type(value) is int and value > 0
    elif kind == "number":
        ok = type(value) in (int, float) and value > 0
    elif kind == "str":
        ok = isinstance(value, str) and 0 < len(value) <= rule.get("max_len", 200)
    elif kind == "enum":
        ok = value in rule["values"]
    elif kind == "date":
        ok = isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value) is not None
        if ok:
            datetime.date.fromisoformat(value + ("-01" if len(value) == 7 else ""))
    elif kind == "list":
        ok = (isinstance(value, list) and 1 <= len(value) <= rule.get("max_items", 20)
              and all(isinstance(v, str) and 0 < len(v) <= rule.get("max_len", 100) for v in value)
              and all(v in rule["values"] for v in value if "values" in rule))
    elif kind == "eval_links":
        ok = (isinstance(value, list) and 1 <= len(value) <= rule.get("max_items", 40) and all(eval_link_ok(v) for v in value)
              and len({v.get("id") or v["name"].lower() for v in value if eval_link_ok(v)}) == len(value))
    else:
        raise ValueError(f"Unknown detail type {kind}")
    if not ok:
        raise ValueError(f"details.{name} is invalid")


def eval_link_ok(v):
    """One row of details.reports_evals: `id` (an eval entry) or `name`, a `section`, and optional `setup`, `result` and `link`."""
    if not isinstance(v, dict) or not v.keys() <= {"id", "name", "section", "setup", "result", "link"} or ("id" in v) == ("name" in v):
        return False
    return (text(v.get("section")) and all(text(v[k], 300) for k in ("setup", "result") if k in v)
            and (text(v["name"], 100) if "name" in v else isinstance(v["id"], str) and len(v["id"]) <= 100 and re.fullmatch(r"[a-z0-9][a-z0-9-]*", v["id"]) is not None)
            and ("link" not in v or (isinstance(v["link"], str) and re.fullmatch(r"https://\S{1,280}", v["link"]) is not None)))


def text(value, limit=200):
    return isinstance(value, str) and 0 < len(value) <= limit


def maybe(value, test):
    return value is None or test(value)


def is_date(value):
    try:
        datetime.date.fromisoformat(value + ("-01" if len(value) == 7 else ""))
    except (TypeError, ValueError):
        return False
    return re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value) is not None


def check_subjects(subjects):
    keys = {"name", "provider", "version", "release_date", "weights", "hf_id"}
    if not isinstance(subjects, list) or not 1 <= len(subjects) <= 100:
        raise ValueError("subjects must be a list of one to 100 objects")
    for item in subjects:
        if not isinstance(item, dict) or not {"name", "weights"} <= set(item) <= keys:
            raise ValueError(f"Each subject needs name and weights, and may use only: {sorted(keys)}")
        if not text(item["name"]) or item["weights"] not in ENUMS["subject_weights"]:
            raise ValueError("subjects.name or subjects.weights is invalid")
        for key in ("provider", "version"):
            if not maybe(item.get(key), text):
                raise ValueError(f"subjects.{key} must be a short string or null")
        if not maybe(item.get("release_date"), is_date):
            raise ValueError("subjects.release_date must be YYYY-MM or YYYY-MM-DD")
        hf_id = item.get("hf_id")
        if not maybe(hf_id, lambda v: isinstance(v, str) and HF_ID.fullmatch(v)):
            raise ValueError("subjects.hf_id must be a Hugging Face repository ID or null")
        if item["weights"] == "closed" and hf_id:
            raise ValueError("A closed model has no hf_id")


def check_swarm(swarm):
    keys = {"agents", "composition", "objectives", "roles"}
    if not isinstance(swarm, dict) or set(swarm) - keys:
        raise ValueError(f"swarm may only use: {sorted(keys)}")
    agents = swarm.get("agents")
    count = lambda v: type(v) is int and v > 0
    if not maybe(agents, lambda v: count(v) or (isinstance(v, dict) and set(v) == {"min", "max"} and count(v["min"]) and count(v["max"]) and v["min"] <= v["max"])):
        raise ValueError("swarm.agents must be a positive integer, {min, max} or null")
    for key, enum in (("composition", "swarm_composition"), ("objectives", "swarm_objectives")):
        if key in swarm and swarm[key] not in ENUMS[enum]:
            raise ValueError(f"swarm.{key} must be one of {ENUMS[enum]}")
    roles = swarm.get("roles")
    if not maybe(roles, lambda v: isinstance(v, list) and 1 <= len(v) <= 20 and all(text(r, 100) for r in v)):
        raise ValueError("swarm.roles must be a list of short strings or null")


def check_source(source):
    keys = {"authors", "organisation", "published", "publication", "evaluator", "citation"}
    if not isinstance(source, dict) or set(source) - keys:
        raise ValueError(f"source may only use: {sorted(keys)}")
    if not maybe(source.get("authors"), lambda v: isinstance(v, list) and 1 <= len(v) <= 200 and all(text(a, 100) for a in v)):
        raise ValueError("source.authors must be a list of names or null")
    if not maybe(source.get("organisation"), text):
        raise ValueError("source.organisation must be a short string or null")
    if not maybe(source.get("published"), is_date):
        raise ValueError("source.published must be a date or null")
    for key, enum in (("publication", "publication"), ("evaluator", "evaluator")):
        if key in source and source[key] not in ENUMS[enum]:
            raise ValueError(f"source.{key} must be one of {ENUMS[enum]}")
    if not maybe(source.get("citation"), lambda v: text(v, 3000)):
        raise ValueError("source.citation must be a BibTeX string or null")


def check_optional(entry, catalog):
    """Check the optional fields that a 1.0 entry may carry. A missing field is fine."""
    if "subjects" in entry and entry["subjects"] is not None:
        check_subjects(entry["subjects"])
    if entry.get("swarm") is not None:
        check_swarm(entry["swarm"])
        if entry["type"] != "Swarm":
            raise ValueError("swarm needs type Swarm")
    if entry.get("source") is not None:
        check_source(entry["source"])
    if not maybe(entry.get("checked"), lambda v: re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and is_date(v)):
        raise ValueError("checked must be YYYY-MM-DD or null")
    for key in ("license_name", "license_link"):
        if entry.get(key) is not None and (entry["license"] != "other" or not text(entry[key], 300)):
            raise ValueError(f"{key} is only for license other, as a short string")
    if not maybe(entry.get("new_version"), lambda v: re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", v) and v != entry["id"]):
        raise ValueError("new_version must be the ID of another entry, or null")
    if entry.get("description") is not None and (entry.get("tier") is None or not text(entry["description"], 320) or "\n" in entry["description"] or us_spellings(entry["description"])):
        raise ValueError("description is for a candidate only: one line of at most 320 characters in Australian English")
    if entry.get("tier") not in [None, *SPEC["tier"]["values"]]:
        raise ValueError(f"tier must be one of {SPEC['tier']['values']}, or absent for a checked entry")


def validate_entry(entry, catalog, candidate=False):
    """A candidate (tier candidate, see candidates()) may leave out the required details and the interp base model."""
    spec = SPEC["catalogs"][catalog]
    if not FIELDS <= set(entry) <= FIELDS | OPTIONAL:
        raise ValueError(f"Expected these fields: {sorted(FIELDS)}. These are optional: {sorted(OPTIONAL)}")
    check_optional(entry, catalog)
    if (entry.get("tier") is not None) != candidate:
        raise ValueError("Only an entry in catalogs/_candidates/ has a tier")
    if entry["version"] != "1.0" or entry["catalog"] != catalog:
        raise ValueError("Expected version 1.0 and the catalog of the folder")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", entry["id"]) or len(entry["id"]) > 100:
        raise ValueError("Invalid entry id")
    if entry["kind"] not in spec["kinds"]:
        raise ValueError(f"kind must be one of {sorted(spec['kinds'])}")
    if entry["type"] not in ENUMS["type"]:
        raise ValueError(f"type must be one of {ENUMS['type']}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["added"]):
        raise ValueError("added must be YYYY-MM-DD")
    datetime.date.fromisoformat(entry["added"])
    if not (entry["params"] is None or (type(entry["params"]) is int and entry["params"] > 0)):
        raise ValueError("params must be a positive integer or null")
    if not (entry["license"] is None or (isinstance(entry["license"], str) and 0 < len(entry["license"]) <= 200)):
        raise ValueError("license must be a short string or null")
    check_base(entry)
    prose = [entry[k] for k in ("name", "behavior", "setup", "evidence", "limitation")]
    if not all(isinstance(s, str) and s.strip() for s in prose) or sum(len(s.split()) for s in prose) > 200:
        raise ValueError("Entry needs name, behavior, setup, evidence and limitation within 200 words")
    us = [w for k in PROSE for w in us_spellings(entry[k])]
    if us:
        raise ValueError("Write prose in Australian English. US spellings: " + ", ".join(sorted(set(us))))
    tags = entry["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 6 or not all(isinstance(t, str) and 0 < len(t) <= 50 for t in tags):
        raise ValueError("Expected one to six tags")
    links = entry["links"]
    if not links or set(links) - set(SPEC["common_links"]) - set(spec["extra_links"]):
        raise ValueError("Invalid or missing resource labels")
    if not set(links) & set(SPEC["primary_links"]):
        raise ValueError("Needs at least one primary link: " + ", ".join(SPEC["primary_links"]))
    for label, url in links.items():
        p = urlsplit(url)
        if label == "Hugging Face" and p.hostname != "huggingface.co":
            raise ValueError("Hugging Face must link to huggingface.co")
        if p.scheme != "https" or not p.hostname or p.username or p.password or any(c.isspace() for c in url):
            raise ValueError("Expected public HTTPS links")
    details, rules = entry["details"], spec["fields"]
    if not isinstance(details, dict) or set(details) - set(rules):
        raise ValueError(f"details may only use: {sorted(rules)}")
    for name, rule in rules.items():
        if name in details:
            check_detail(name, rule, details[name])
        elif (rule.get("required") or entry["kind"] in rule.get("required_for", ())) and not candidate:
            raise ValueError(f"details.{name} is required")
    if not all(INSPECT_TASK.fullmatch(t) for t in details.get("inspect_tasks", [])):
        raise ValueError("details.inspect_tasks must be package/task names, for example inspect_evals/agentdojo")
    if "inspect_commit" in details and not (re.fullmatch(r"[0-9a-f]{40}", details["inspect_commit"]) and details.get("inspect_tasks")):
        raise ValueError("details.inspect_commit must be a full 40-character commit, and needs inspect_tasks")
    if not all(DOCKER_IMAGE.fullmatch(i) for i in details.get("docker_images", [])):
        raise ValueError("details.docker_images must be name:tag@sha256:<64 hex>")
    if ("run_version" in details or "run_setup" in details or "run_source" in details) and not (
            "run_version" in details and "run_setup" in details and RUN_SOURCE.fullmatch(str(details.get("run_source", "")))):
        raise ValueError("details.run_version, run_setup and run_source go together, and run_source needs the form harness: ... | version: ... | setup: ..., each as unknown or a quote followed by its page as <https://...>")
    if "run_source" in details:
        for field, clause in zip(("harness", "run_version", "run_setup"), RUN_SOURCE.fullmatch(details["run_source"]).groups()):
            if clause == "unknown" and any(v != "unknown" for v in (details[field] if isinstance(details.get(field), list) else [details.get(field, "unknown")])):
                raise ValueError(f"details.{field} has a value, so its run_source clause cannot be unknown")
    repo = [k for k in ("inspect_repo", "inspect_repo_commit", "inspect_repo_task") if k in details]
    if repo and len(repo) != 3:
        raise ValueError("details.inspect_repo, inspect_repo_commit and inspect_repo_task go together")
    if repo and not (re.fullmatch(r"[0-9a-f]{40}", details["inspect_repo_commit"])
                     and re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", details["inspect_repo"])
                     and INSPECT_REPO_TASK.fullmatch(details["inspect_repo_task"])):
        raise ValueError("details.inspect_repo must be a GitHub URL, inspect_repo_commit 40 hex, inspect_repo_task path.py@name")
    if "docker_images" in details and not details.get("inspect_commit"):
        raise ValueError("details.docker_images needs inspect_commit")
    if catalog == "interp" and not candidate:
        others = details.get("other_models") or []
        if not entry["base_model"] and len(others) < 2:
            raise ValueError("interp entries need base_model, or other_models with two or more models when none is primary")
        if len(set(others)) != len(others) or entry["base_model"] in others or not all(HF_ID.fullmatch(m) for m in others):
            raise ValueError("other_models must be distinct Hugging Face repository IDs, and not base_model")
    if "period_start" in details and "period_end" in details and details["period_start"] > details["period_end"]:
        raise ValueError("period_start is after period_end")


def entries():
    """Return {catalog: [entry, ...]} after validation. Entry files live in catalogs/<catalog>/<id>.json."""
    out = {}
    for catalog in SPEC["catalogs"]:
        out[catalog], seen = [], set()
        for path in sorted((ROOT / "catalogs" / catalog).glob("*.json")):
            entry = json.loads(path.read_text())
            try:
                validate_entry(entry, catalog)
                if path.stem != entry["id"]:
                    raise ValueError("Entry ID must match the filename")
            except ValueError as error:
                raise ValueError(f"{path.relative_to(ROOT)}: {error}") from None
            out[catalog].append(entry)
    return out


# A candidate file holds what the lead knows. The loader fills the rest, so a candidate shows on the site as an entry with unknown fields.
CANDIDATE_DEFAULTS = {"version": "1.0", "kind": "other", "type": "Unknown", "params": None, "base_model": None, "base_model_url": None,
                      "setup": "Not extracted.", "evidence": "Not extracted.", "limitation": "Not checked by a person.", "details": {}}


# GB 237: one plain sentence per candidate, written by a local model (glassriver GR 144). One file, so a new batch is one file in a diff.
# {"model": ..., "descriptions": {"<catalog>/<id>": "<sentence>"}}. scripts/add_descriptions.py writes it. A candidate with no sentence keeps the gate text only.
CANDIDATE_DESCRIPTIONS = "catalogs/_candidates/descriptions.json"


def candidate_descriptions():
    path = ROOT / CANDIDATE_DESCRIPTIONS
    return json.loads(path.read_text())["descriptions"] if path.exists() else {}


def candidates(groups=None):
    """Return {catalog: [entry, ...]} for the files in catalogs/_candidates/<catalog>/<id>.json: leads that passed the automatic gate and no person has checked.
    Each entry has tier candidate. An ID that a checked entry of the catalogue uses is an error."""
    groups = groups or entries()
    described = candidate_descriptions()
    out = {}
    for catalog in SPEC["catalogs"]:
        out[catalog], taken = [], {e["id"] for e in groups[catalog]}
        for path in sorted((ROOT / "catalogs/_candidates" / catalog).glob("*.json")):
            try:
                entry = {**CANDIDATE_DEFAULTS, **json.loads(path.read_text())}
                if f"{catalog}/{path.stem}" in described:
                    entry["description"] = described[f"{catalog}/{path.stem}"]
                validate_entry(entry, catalog, candidate=True)
                if path.stem != entry["id"] or entry["id"] in taken:
                    raise ValueError("Entry ID must match the filename and no other entry of the catalogue may use it")
            except (ValueError, TypeError) as error:
                raise ValueError(f"{path.relative_to(ROOT)}: {error}") from None
            taken.add(entry["id"])
            out[catalog].append(entry)
    return out


# GB 246: the local model fills source.evaluator (glassriver GR 149) for entries that have none. One file: {"model": ..., "evaluators": {"<catalog>/<id>": "<value>"}}.
# scripts/add_evaluators.py writes it from eval/evaluator_rows.json. A value that a person set always wins. The value goes in source.evaluator_model. source.evaluator stays as a person set it.
EVALUATORS = "catalogs/evaluators.json"


def fill_evaluators(*groups):
    """Add source.evaluator_model in place, in each {catalog: [entry]} group, from EVALUATORS. Return the count filled."""
    path = ROOT / EVALUATORS
    filled = json.loads(path.read_text())["evaluators"] if path.exists() else {}
    count = 0
    for group in groups:
        for catalog, items in group.items():
            for entry in items:
                value = filled.get(f"{catalog}/{entry['id']}")
                source = entry.get("source") or {}
                if value in ENUMS["evaluator"] and value != "unknown" and source.get("evaluator") in (None, "unknown"):
                    entry["source"] = {**source, "evaluator_model": value}
                    count += 1
    return count


def check_result(rec):
    """One per-model result record. It uses the Hugging Face eval-results keys, plus GlassBay extensions."""
    keys = {"model", "dataset", "metric", "value", "unit", "higher_is", "role", "n", "n_unit", "spread", "spread_note", "setting", "judge",
            "date", "source", "locator", "notes"}
    if not isinstance(rec, dict) or set(rec) - keys:
        raise ValueError(f"A result may only use: {sorted(keys)}")
    for key in ("model", "dataset", "metric", "value", "role", "source", "locator"):
        if rec.get(key) is None:
            raise ValueError(f"result.{key} is required")
    model, dataset, source = rec["model"], rec["dataset"], rec["source"]
    if not (isinstance(model, dict) and set(model) <= {"name", "provider", "hf_id"} and text(model.get("name"))):
        raise ValueError("result.model needs name, and may have provider and hf_id")
    if not maybe(model.get("hf_id"), lambda v: isinstance(v, str) and HF_ID.fullmatch(v)):
        raise ValueError("result.model.hf_id must be a Hugging Face repository ID or null")
    if not (isinstance(dataset, dict) and set(dataset) <= {"id", "task_id", "revision"} and text(dataset.get("task_id"))):
        raise ValueError("result.dataset needs task_id, and may have id and revision")
    if not (isinstance(source, dict) and set(source) <= {"url", "name", "user"} and text(source.get("url"), 500)
            and urlsplit(source["url"]).scheme == "https"):
        raise ValueError("result.source needs an HTTPS url, and may have name and user")
    if not text(rec["metric"]) or not text(rec["locator"]):
        raise ValueError("result.metric and locator must be short strings")
    if rec["role"] not in ENUMS["result_role"]:
        raise ValueError(f"result.role must be one of {ENUMS['result_role']}")
    if type(rec["value"]) not in (int, float):
        raise ValueError("result.value must be a number")
    # n is null when the source does not state it. n_unit is then optional too.
    if rec.get("n") is None:
        if not maybe(rec.get("n_unit"), lambda v: text(v, 50)):
            raise ValueError("result.n_unit must be a short string or null")
    elif type(rec["n"]) is not int or rec["n"] <= 0:
        raise ValueError("result.n must be a positive integer or null")
    elif not text(rec.get("n_unit"), 50):
        raise ValueError("result.n_unit is required when n is set")
    for key, limit in (("spread_note", 200), ("setting", 300), ("judge", 200)):
        if not maybe(rec.get(key), lambda v: text(v, limit)):
            raise ValueError(f"result.{key} must be a string of at most {limit} characters, or null")
    if "higher_is" in rec and rec["higher_is"] not in ENUMS["higher_is"]:
        raise ValueError(f"result.higher_is must be one of {ENUMS['higher_is']}")
    if not maybe(rec.get("date"), is_date):
        raise ValueError("result.date must be a date or null")
    spread = rec.get("spread")
    if spread is not None:
        if not (isinstance(spread, dict) and set(spread) == {"type", "low", "high"} and spread["type"] in ENUMS["spread_type"]
                and all(type(spread[k]) in (int, float) for k in ("low", "high"))):
            raise ValueError("result.spread needs type, low and high")
        if spread["low"] > spread["high"]:
            raise ValueError("result.spread.low is above spread.high")


def results(groups=None, folder=ROOT / "catalogs/_results"):
    """Return {"<catalog>/<id>": [record, ...]} from catalogs/_results/<catalog>/<id>.json after validation."""
    groups = groups or entries()
    out = {}
    for path in sorted(folder.glob("*/*.json")) + sorted(folder.glob("*.json")):
        name = path.relative_to(folder).as_posix()
        try:
            if path.parent == folder:
                raise ValueError("Move this file to catalogs/_results/<catalog>/<id>.json")
            catalog = path.parent.name
            if catalog not in groups:
                raise ValueError(f"No catalogue is named {catalog}")
            if path.stem not in {e["id"] for e in groups[catalog]}:
                raise ValueError(f"No {catalog} entry has this ID")
            records = json.loads(path.read_text())
            if not isinstance(records, list) or not records:
                raise ValueError("Expected a non-empty list of records")
            for rec in records:
                check_result(rec)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        out[f"{catalog}/{path.stem}"] = records
    return out
