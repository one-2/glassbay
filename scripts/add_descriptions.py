"""Emit catalogs/_candidates/descriptions.json from the glassriver candidate descriptions (GR 144, GB 237).

Usage: python3 scripts/add_descriptions.py <glassriver>/leads/research/candidate-descriptions.jsonl [--out <path>]
Writes JSON to stdout by default, or to --out (refusing /home/stephen/glassland/glassbay).
Each row of the JSON Lines file holds catalog, id, description (or null) and model. The script keeps a row whose catalog/id has a candidate file
and a description that passes the entry check. Run it again after import_candidates.py writes new candidates."""
import argparse
import json
import re
import sys
from pathlib import Path

import entries as E

FORBIDDEN_ROOT = Path("/home/stephen/glassland/glassbay").resolve()

# The spec's spelling table lists only some US words. A model writes the others, so this adds -ize/-yze, -our, -re, -ence, -ll- and common variants.
# Names stay as written (a game, a tool): add one to NAMES when a description holds it.
NAMES = {"civilization", "saeverbalizer"}
NOT_IZE = {
    "size", "sizes", "sized", "sizing", "sizable", "resize", "resized", "resizing", "resizable",
    "seize", "seizes", "seized", "seizing", "prize", "prizes", "prized", "prizing",
    "capsize", "capsizes", "capsized", "capsizing",
}
IZE = re.compile(r"(?<![\w/.:_`])([A-Za-z]+)iz(e|es|ed|ing|er|ers|ation|ations|ational|able|ability|abilities|ably)(?![\w/_`])")
YZE = re.compile(r"(?<![\w/.:_`])([A-Za-z]+)yz(e|es|ed|ing|er|ers|ation|ations)(?![\w/_`])")


def _word(body, flags=0):
    return re.compile(rf"(?<![\w/.:_`]){body}(?![\w/_`])", flags)


def _match_case(src, dst):
    if src.isupper():
        return dst.upper()
    if src and src[0].isupper():
        return dst[0].upper() + dst[1:]
    return dst


def _replace_center(m):
    suffix = m.group(1)
    return "centring" if suffix == "ing" else "centr" + ("e" + suffix if suffix in ("", "s") else suffix)


def _replace_catalog(m):
    suffix = m.group(1)
    return "cataloguing" if suffix == "ing" else "catalogu" + ("e" + suffix if suffix in ("", "s") else suffix)


EXTRA = [
    (_word(r"(mis)?behavior(s?|al|ally)", re.I), lambda m: _match_case(m.group(0), (m.group(1) or "").lower() + "behaviour" + m.group(2).lower())),
    (_word(r"(defense|offense)(s?)", re.I), lambda m: _match_case(m.group(1), m.group(1).lower()[:-2] + "ce") + m.group(2).lower()),
    (_word(r"(acknowledg|judg)ment(s?)", re.I), lambda m: _match_case(m.group(1), m.group(1).lower() + "ement") + m.group(2).lower()),
    (_word(r"center(s?|ed|ing)"), _replace_center),
    (_word(r"(color|favor|honor|humor|labor|neighbor|rumor|vigor|rigor)(s?|ed|ing|able|ably)"), lambda m: m.group(1)[:-2] + "our" + m.group(2)),
    (_word(r"(label|model|travel|cancel|counsel|level|channel|tunnel|marvel|panel|signal)(ed|ing|er|ers)"), r"\1l\2"),
    (_word(r"counsel(or|ors)"), r"counsell\1"),
    (_word(r"(fulfil|enrol|instil|distil)l(s?|ments?)?"), r"\1\2"),
    (_word(r"installment(s?)"), r"instalment\1"),
    (_word(r"(skill|will)ful(ly)?"), lambda m: m.group(1)[:-1] + "ful" + (m.group(2) or "")),
    (_word(r"catalog(s?|ed|ing)"), _replace_catalog),
    (_word(r"dialog(s?)"), r"dialogue\1"),
    (_word(r"skeptic(s?|al|ally|ism)", re.I), lambda m: _match_case(m.group(0), "sceptic" + m.group(1).lower())),
    (_word(r"aging"), "ageing"),
    (_word(r"gray(s?|ish)"), r"grey\1"),
    (_word(r"maneuver(s?|ed|ing)"), r"manoeuvre\1"),
    (_word(r"pediatric(s?)"), r"paediatric\1"),
    (_word(r"esthetic(s?)"), r"aesthetic\1"),
]


def _apply_prose(text, fn):
    """Apply fn only to prose outside code spans, URLs, tags, braces and markdown link targets."""
    out, last = [], 0
    for m in E.PROTECTED.finditer(text):
        out.append(fn(text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(fn(text[last:]))
    return "".join(out)


def _normalise_prose(text):
    for pattern, new in EXTRA:
        text = pattern.sub(new, text)

    def ise(m):
        word = m.group(0)
        if word.lower() in NOT_IZE or word.lower() in NAMES:
            return word
        return m.group(1) + "is" + m.group(2)

    text = IZE.sub(ise, text)
    return YZE.sub(lambda m: m.group(1) + "ys" + m.group(2), text)


def normalise(text):
    """The sentence in Australian English: the spec table, then the extra words above."""
    return _apply_prose(E.australian(text), _normalise_prose)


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Path to candidate-descriptions.jsonl")
    parser.add_argument("--out", help="Output JSON path (must not be inside /home/stephen/glassland/glassbay); defaults to stdout.")
    args = parser.parse_args(argv)
    target = Path(args.out) if args.out else None
    if target is not None:
        resolved = target.resolve()
        if resolved == FORBIDDEN_ROOT or FORBIDDEN_ROOT in resolved.parents:
            raise SystemExit(f"Refusing to write inside {FORBIDDEN_ROOT}; pass a worktree --out path or omit --out for stdout.")
    rows = []
    for line in Path(args.source).read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a cut last line
        if isinstance(row, dict):
            rows.append(row)
    done, models, skipped = build(rows)
    payload = json.dumps({"note": "One sentence per candidate, written by a local language model from the lead's metadata. Not checked by a person.",
                          "models": models, "descriptions": dict(sorted(done.items()))}, indent=0, ensure_ascii=False) + "\n"
    if target is not None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload)
        print(f"{len(done)} descriptions written, {skipped} rows skipped, models {models}")
    else:
        sys.stdout.write(payload)
        print(f"{len(done)} descriptions written, {skipped} rows skipped, models {models}", file=sys.stderr)


if __name__ == "__main__":
    main()
