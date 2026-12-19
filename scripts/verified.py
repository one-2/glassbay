"""GB 271. Verified result rows. `catalogs/_verified/results.json` lists rows that two labellers matched to the paper text.
A record names a result by entry, source URL, locator, model, metric, setting and value, plus the date and the paper line.
`mark` copies the scores and adds `verified: {date}` to each row that a record names. A row whose value changes loses the mark."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "catalogs/_verified/results.json"
KEY = ("entry", "source_url", "locator", "model", "metric", "setting", "value")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def key(entry, r):
    """The key of a result row. A row that is not a dict, or lacks a field, still gets a key that no record matches."""
    if not isinstance(r, dict):
        return None
    get = lambda x, k: x.get(k) if isinstance(x, dict) else None
    return (entry, get(r.get("source"), "url"), r.get("locator"), get(r.get("model"), "name"), r.get("metric"), r.get("setting") or "", r.get("value"), r.get("unit") or "", r.get("role") or "")


def rec_key(rec):
    """The key of a record. A null setting, unit or role equals an empty one; unit and role are optional. A value of 0 stays 0."""
    return tuple((rec[x] or "") if x == "setting" else rec[x] for x in KEY) + (rec.get("unit") or "", rec.get("role") or "")


def load(path=FILE):
    """Return the records. Raise ValueError for a record with a missing key, a bad date, an empty quote or a duplicate."""
    records = json.loads(path.read_text()) if path.is_file() else []
    seen = set()
    for rec in records:
        if not isinstance(rec, dict) or not all(k in rec for k in KEY) or not DATE.fullmatch(str(rec.get("verified", ""))):
            raise ValueError(f"{path.name}: a record needs {list(KEY)} and a verified date (YYYY-MM-DD)")
        if not str(rec.get("quote", "")).strip():
            raise ValueError(f"{path.name}: {rec['entry']} / {rec['model']}: the paper line (quote) is empty")
        k = rec_key(rec)
        if k in seen:
            raise ValueError(f"{path.name}: duplicate record for {rec['entry']} / {rec['model']} / {rec['metric']}")
        seen.add(k)
    return records


def mark(scores, records=None):
    """{entry: [row, ...]} -> the same shape. A row that a record names gets `verified: {date}`. The input is not changed."""
    records = load() if records is None else records
    dates = {rec_key(rec): rec["verified"] for rec in records}
    if not dates:
        return scores
    return {entry: [{**r, "verified": {"date": dates[key(entry, r)]}} if key(entry, r) in dates else r for r in rows] if isinstance(rows, list) else rows
            for entry, rows in scores.items()}


def orphans(scores, records=None):
    """Records that name no row of the scores."""
    records = load() if records is None else records
    keys = {key(entry, r) for entry, rows in scores.items() if isinstance(rows, list) for r in rows}
    return [rec for rec in records if rec_key(rec) not in keys]
