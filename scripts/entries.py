"""Validate catalog entries (evals, guardrails, interp, incidents) against catalogs/spec.json."""
import datetime
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "catalogs/spec.json").read_text())
FIELDS = {"version", "catalog", "id", "name", "kind", "type", "added", "params", "base_model", "base_model_url",
          "license", "tags", "behavior", "setup", "evidence", "limitation", "links", "details"}
HF_ID = re.compile(r"[\w][\w.-]*/[\w.-]+")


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
        ok = isinstance(value, str) and 0 < len(value) <= 200
    elif kind == "enum":
        ok = value in rule["values"]
    elif kind == "date":
        ok = isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value) is not None
        if ok:
            datetime.date.fromisoformat(value + ("-01" if len(value) == 7 else ""))
    elif kind == "list":
        ok = (isinstance(value, list) and 1 <= len(value) <= 20 and all(isinstance(v, str) and 0 < len(v) <= 100 for v in value)
              and all(v in rule["values"] for v in value if "values" in rule))
    else:
        raise ValueError(f"Unknown detail type {kind}")
    if not ok:
        raise ValueError(f"details.{name} is invalid")


def validate_entry(entry, catalog):
    spec = SPEC["catalogs"][catalog]
    if set(entry) != FIELDS:
        raise ValueError(f"Expected exactly these fields: {sorted(FIELDS)}")
    if entry["version"] != "1.0" or entry["catalog"] != catalog:
        raise ValueError("Expected version 1.0 and the catalog of the folder")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", entry["id"]) or len(entry["id"]) > 100:
        raise ValueError("Invalid entry id")
    if entry["kind"] not in spec["kinds"]:
        raise ValueError(f"kind must be one of {sorted(spec['kinds'])}")
    if entry["type"] not in ("LLM", "Swarm"):
        raise ValueError("type must be LLM or Swarm")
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
    tags = entry["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 6 or not all(isinstance(t, str) and 0 < len(t) <= 50 for t in tags):
        raise ValueError("Expected one to six tags")
    links = entry["links"]
    if not links or set(links) - set(SPEC["common_links"]) - set(spec["extra_links"]):
        raise ValueError("Invalid or missing resource labels")
    if not set(links) & set(SPEC["primary_links"]):
        raise ValueError("Needs at least one primary link: " + ", ".join(SPEC["primary_links"]))
    for url in links.values():
        p = urlsplit(url)
        if p.scheme != "https" or not p.hostname or p.username or p.password or any(c.isspace() for c in url):
            raise ValueError("Expected public HTTPS links")
    details, rules = entry["details"], spec["fields"]
    if not isinstance(details, dict) or set(details) - set(rules):
        raise ValueError(f"details may only use: {sorted(rules)}")
    for name, rule in rules.items():
        if name in details:
            check_detail(name, rule, details[name])
        elif rule.get("required"):
            raise ValueError(f"details.{name} is required")
    if catalog == "interp" and not entry["base_model"]:
        raise ValueError("interp entries need base_model, the model the artifact reads")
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
