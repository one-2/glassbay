"""Merge spellings of one model name ("Claude 4.5 Sonnet" and "Claude-Sonnet-4.5") at build time. Rule-based, no LLM.

Steps:
1. Split a name into letter runs and number runs (3.5, 0125). Lowercase it. Drop the vendor word "claude" when other words remain.
2. Key = the sorted letters of all letter runs, plus the number runs in order. This ignores case, punctuation and word order.
   Any other word ("Instruct", "+ CoT", "(Ours)") stays in the key, so a variant never merges with its base model.
3. Fuzzy step: two keys with equal numbers and a letter similarity of at least FUZZY merge.
4. ALIASES maps a key spelling to another name for leftovers that rules cannot join.
The original string stays in model.name. model.canonical is the most frequent spelling of the group. It is set only when it differs from name."""
import re
from collections import Counter
from difflib import SequenceMatcher

FUZZY = 0.98  # Measured on the current data: 0.92 and 0.96 joined "w/o" with "w/", "xsmall" with "small", "GPT-4" with "GPT-4o"; 0.98 joins nothing extra.
ALIASES = {}  # {"spelling": "other spelling"}; both are compared by key. Empty: the rules joined every pair that was checked.
TOKENS = re.compile(r"[a-z]+|\d+(?:\.\d+)*")


def parts(name):
    """Return (letters, numbers) for a name. Letters are sorted. Numbers keep their order."""
    words = TOKENS.findall(str(name).lower())
    letters = [w for w in words if w.isalpha()]
    if len(letters) > 1 and "claude" in letters:
        letters.remove("claude")
    return "".join(sorted("".join(letters))), tuple(w for w in words if not w.isalpha())


def canonical_map(counts):
    """counts: {name: how often it occurs}. Return {name: canonical name}."""
    keys = {}
    for name in counts:
        keys[name] = parts(ALIASES.get(name, name))
    groups = {}
    for name, key in keys.items():
        groups.setdefault(key, []).append(name)
    # Fuzzy step. Union keys that share numbers and have similar letters. Single-letter-difference typos only: the ratio is high for long strings.
    order = list(groups)
    root = {k: k for k in order}
    find = lambda k: k if root[k] == k else find(root[k])
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            if a[1] == b[1] and a[0] and b[0] and a[0] != b[0] and SequenceMatcher(None, a[0], b[0]).ratio() >= FUZZY:
                root[find(b)] = find(a)
    merged = {}
    for key, names in groups.items():
        merged.setdefault(find(key), []).extend(names)
    out = {}
    for names in merged.values():
        best = max(names, key=lambda n: (counts[n], -len(n), n))
        out.update({n: best for n in names})
    return out


def named(items):
    """Yield every dict in items that has a text name."""
    return (d for d in items if isinstance(d, dict) and isinstance(d.get("name"), str))


def annotate(scores, groups=None):
    """Set canonical on each result's model, and on each entry subject in groups ({catalogue: [entry, ...]}), when it differs from name.
    Results and subjects share one name table. Return {name: canonical} for the merged names."""
    models = [r["model"] for records in scores.values() if isinstance(records, list) for r in records if isinstance(r, dict) and isinstance(r.get("model"), dict)]
    subjects = [s for items in (groups or {}).values() for e in items if isinstance(e, dict) and isinstance(e.get("subjects"), list) for s in e["subjects"]]
    both = [*named(models), *named(subjects)]
    mapping = canonical_map(Counter(d["name"] for d in both))
    for d in both:
        if mapping[d["name"]] != d["name"]:
            d["canonical"] = mapping[d["name"]]
    return {n: c for n, c in mapping.items() if n != c}
