"""GB 194. Build-time clean-up of result rows for data/results.json. Entry pages keep the raw rows.
Merge metric names that are the same measure, put bounded rate metrics on one unit (%), and flag impossible values.
A changed row keeps its original in `raw` ({metric, value, unit}). A row that is out of range gets `flag`."""
import re

# Folded name (lower case, single spaces) -> display name. Merge only clear synonyms. When unsure, do not merge.
ALIASES = {
    "f1": "F1", "f1 score": "F1", "f1-score": "F1", "f1_score": "F1",
    "accuracy": "Accuracy", "precision": "Precision", "recall": "Recall",
    "auc": "AUC", "auc score": "AUC",  # AUC score is AUC (area under the ROC curve)
    "auprc": "AUPRC",
    "attack success rate": "Attack success rate",
    "refusal rate": "Refusal rate",
    "false positive rate": "False positive rate", "fpr": "False positive rate",  # FPR is the standard short form
    "true positive rate": "True positive rate",
    "rdr": "Rule detection rate", "rule detection rate": "Rule detection rate",  # RDR is defined as the rule detection rate
    "rule matching rate": "Rule matching rate",
    "rmr@1.0": "Rule matching rate at 1.0", "rule matching rate at 1.0": "Rule matching rate at 1.0",  # RMR@1.0 is the matching rate at threshold 1.0
}

# Metrics that are bounded rates: they run from 0 to 1 (or 0 to 100 %). Correlations and effect sizes are not.
BOUNDED = re.compile(r"\b(f1|accuracy|precision|recall|auc|auprc)\b|success rate|refusal rate|positive rate|detection rate|matching rate|catch rate")
UNBOUNDED = re.compile(r"correlation|p-value|kappa|effect|improvement|drop")


def fold(metric):
    return " ".join(metric.lower().split())


def bounded(metric):
    name = fold(metric)
    return bool(BOUNDED.search(name)) and not UNBOUNDED.search(name)


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def normalise_row(row):
    """Return the row, or a changed copy. Rows that are not dicts or lack a text metric come back as they are."""
    if not isinstance(row, dict) or not isinstance(row.get("metric"), str):
        return row
    metric, unit, value = row["metric"], row.get("unit"), row.get("value")
    new = dict(row)
    new["metric"] = ALIASES.get(fold(metric), metric)
    if unit == "fraction" and number(value) and bounded(new["metric"]):
        new["unit"], new["value"] = "%", round(value * 100, 6)
        spread = row.get("spread")
        if isinstance(spread, dict) and number(spread.get("low")) and number(spread.get("high")):
            new["spread"] = {**spread, "low": round(spread["low"] * 100, 6), "high": round(spread["high"] * 100, 6)}
    changed = (new["metric"], new.get("unit"), new.get("value")) != (metric, unit, value)
    if changed:
        new["raw"] = {"metric": metric, "value": value, "unit": unit}
    if new.get("unit") == "%" and number(new.get("value")) and bounded(new["metric"]) and (new["value"] < 0 or new["value"] > 100):
        new["flag"] = "out of range"
    return new if new != row else row


def normalise(scores):
    """{"<catalogue>/<id>": [row, ...]} -> the same shape with normalised rows. The input is not changed."""
    return {key: [normalise_row(r) for r in rows] if isinstance(rows, list) else rows for key, rows in (scores or {}).items()}
