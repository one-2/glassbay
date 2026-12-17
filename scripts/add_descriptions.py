"""Write catalogs/_candidates/descriptions.json from the glassriver candidate descriptions (GR 144, GB 237).

Usage: python3 scripts/add_descriptions.py <glassriver>/leads/research/candidate-descriptions.jsonl
Each row of the JSON Lines file holds catalog, id, description (or null) and model. The script keeps a row whose catalog/id has a candidate file
and a description that passes the entry check. It prints the counts. Run it again after import_candidates.py writes new candidates."""
import json
import re
import sys
from pathlib import Path

import entries as E

# The spec's spelling table lists only some US words. A model writes the others, so this adds -ize, defense, misbehavior and labeled.
# Names stay as written (a game, a tool): add one to NAMES when a description holds it.
NAMES = {"civilization", "saeverbalizer"}
NOT_IZE = {"size", "sizes", "sized", "sizing", "resize", "resized", "resizing", "prize", "prizes", "seize", "seized", "capsize"}
IZE = re.compile(r"(?<![\w/.:_`])([A-Za-z]+)iz(e|es|ed|ing|ation|ations|er|ers)(?![\w/_`])")
EXTRA = [(re.compile(r"(?<![\w/.:_`])(mis)?behavior(s?)(?![\w/_`])"), r"\1behaviour\2"),
         (re.compile(r"(?<![\w/.:_`])defense(s?)(?![\w/_`])", re.I), lambda m: ("Defence" if m.group(0)[0] == "D" else "defence") + m.group(1)),
         (re.compile(r"(?<![\w/.:_`])labeled(?![\w/_`])"), "labelled")]


def normalise(text):
    """The sentence in Australian English: the spec table, then the extra words above."""
    text = E.australian(text)
    for pattern, new in EXTRA:
        text = pattern.sub(new, text)

    def ise(m):
        word = m.group(0)
        if word.lower() in NOT_IZE or word.lower() in NAMES:
            return word
        return m.group(1) + "is" + m.group(2)

    return IZE.sub(ise, text)


def build(rows):
    """({catalog/id: sentence}, models, skipped) for the rows that have a candidate file and a valid sentence."""
    out, models, skipped = {}, set(), 0
    for row in rows:
        key = f"{row.get('catalog')}/{row.get('id')}"
        text = row.get("description")
        text = normalise(text) if isinstance(text, str) else text
        path = E.ROOT / "catalogs/_candidates" / str(row.get("catalog")) / f"{row.get('id')}.json"
        if not isinstance(text, str) or not text.strip() or "\n" in text or len(text) > 320 or E.us_spellings(text) or not path.exists():
            skipped += 1
            continue
        out[key] = text.strip()
        models.add(row.get("model") or "unknown")
    return out, sorted(models), skipped


def main(argv=None):
    path = Path((argv or sys.argv[1:])[0])
    rows = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a cut last line
        if isinstance(row, dict):
            rows.append(row)
    done, models, skipped = build(rows)
    target = E.ROOT / E.CANDIDATE_DESCRIPTIONS
    target.write_text(json.dumps({"note": "One sentence per candidate, written by a local language model from the lead's metadata. Not checked by a person.",
                                  "models": models, "descriptions": dict(sorted(done.items()))}, indent=0, ensure_ascii=False) + "\n")
    print(f"{len(done)} descriptions written, {skipped} rows skipped, models {models}")


if __name__ == "__main__":
    main()
