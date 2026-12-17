"""Write index/<catalogue>.tsv and index/candidates-<catalogue>.tsv: small search files for agents that have only a web-fetch tool (GB 222).

One line per entry: id, name, kind, tags, description, URL. Tab separated, with a header line. Checked entries have a card URL.
Candidates (not checked by a person) are in their own files and link to the entry data file, because they have no card.
A catalogue over MAX_BYTES is split into parts, sorted by kind: index/<name>-1.tsv, index/<name>-2.tsv and so on.
Then index/<name>.tsv is a short manifest with the columns file, kinds, rows.
"""
import re

COLUMNS = ("id", "name", "kind", "tags", "description", "url")
MAX_DESCRIPTION = 160
MAX_BYTES = 280_000  # Target: under 300 KB per file.


def clean(value):
    """One line, no tabs."""
    return re.sub(r"\s+", " ", str(value or "")).strip()


def describe(text):
    """First sentence of text, cut at a word boundary to at most MAX_DESCRIPTION characters."""
    text = clean(text)
    sentence = re.match(r".*?[.!?](?=\s|$)", text)
    text = sentence.group(0) if sentence else text
    if len(text) <= MAX_DESCRIPTION:
        return text
    return text[:MAX_DESCRIPTION - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def row(entry, url):
    values = (entry["id"], entry["name"], entry["kind"], ",".join(clean(t).replace(",", " ") for t in entry.get("tags") or []), describe(entry.get("behavior")), url)
    return "\t".join(clean(v) for v in values)


def table(rows):
    return "\n".join(["\t".join(COLUMNS)] + rows) + "\n"


def parts(items, make):
    """Split rows into chunks of at most MAX_BYTES, sorted by kind. Return [(kinds, rows)]."""
    chunks, current, size = [], [], 0
    for item in sorted(items, key=lambda e: (e["kind"], e["id"])):
        line = make(item)
        if current and size + len(line.encode()) + 1 > MAX_BYTES:
            chunks.append(current)
            current, size = [], 0
        current.append((item["kind"], line))
        size += len(line.encode()) + 1
    chunks.append(current)
    return [(sorted({k for k, _ in c}), [r for _, r in c]) for c in chunks]


def write(shown, unchecked, out, site):
    """Write the files. Return {file name: bytes}. A catalogue with no candidates gets no candidates file."""
    (out / "index").mkdir(exist_ok=True)
    sizes = {}

    def save(name, text):
        (out / "index" / name).write_text(text)
        sizes[name] = len(text.encode())

    for catalog, group in shown.items():
        for name, items, url in ((catalog, group, lambda e: f"{site}cards/{catalog}/{e['id']}/README.md"),
                                 (f"candidates-{catalog}", unchecked.get(catalog) or [], lambda e: f"{site}data/{catalog}/{e['id']}.json")):
            if not items:
                continue
            make = lambda e: row(e, url(e))
            whole = table([make(e) for e in sorted(items, key=lambda e: (e["kind"], e["id"]))])
            if len(whole.encode()) <= MAX_BYTES:
                save(f"{name}.tsv", whole)
                continue
            manifest = ["\t".join(("file", "kinds", "rows"))]
            for n, (kinds, rows) in enumerate(parts(items, make), 1):
                save(f"{name}-{n}.tsv", table(rows))
                manifest.append("\t".join((f"{site}index/{name}-{n}.tsv", ",".join(kinds), str(len(rows)))))
            save(f"{name}.tsv", "\n".join(manifest) + "\n")
    return sizes
