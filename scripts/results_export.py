"""GB 320. Flat export of every result row as CSV, JSON and Parquet (data/export/glassbay-results.*).
One row per result, with the columns in COLUMNS. `verified` holds the verification date (GB 271) or is empty. Parquet is written with the
standard library only: one row group, one uncompressed PLAIN page per column, all columns optional."""
import csv
import io
import json
import struct

NUMERIC = {"value", "n", "spread_low", "spread_high"}
COLUMNS = ("entry", "entry_name", "model", "model_hf_id", "provider", "role", "metric", "value", "unit", "higher_is", "n", "n_unit",
           "spread_type", "spread_low", "spread_high", "spread_note", "setting", "judge", "dataset", "dataset_revision",
           "source_name", "source_url", "locator", "date", "notes", "verified", "flag")


def rows(scores, names):
    """{entry key: [result, ...]} and {entry key: name} -> list of flat dicts, one per result. A row that is not a dict is skipped."""
    out = []
    for key, items in sorted(scores.items()):
        for r in items if isinstance(items, list) else []:
            if not isinstance(r, dict):
                continue
            get = lambda name, field: (r.get(name) or {}).get(field) if isinstance(r.get(name), dict) else None
            flat = {"entry": key, "entry_name": names.get(key, key), "model": get("model", "name"), "model_hf_id": get("model", "hf_id"), "provider": get("model", "provider"),
                    "spread_type": get("spread", "type"), "spread_low": get("spread", "low"), "spread_high": get("spread", "high"),
                    "dataset": get("dataset", "task_id"), "dataset_revision": get("dataset", "revision"),
                    "source_name": get("source", "name"), "source_url": get("source", "url"), "verified": get("verified", "date")}
            for c in COLUMNS:
                flat.setdefault(c, r.get(c))
            out.append({c: flat[c] for c in COLUMNS})
    return out


def to_csv(table):
    """RFC 4180, CRLF line ends. An empty table gives the header line only."""
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(COLUMNS)
    w.writerows([("" if row[c] is None else row[c]) for c in COLUMNS] for row in table)
    return buf.getvalue()


def to_json(table):
    return "[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in table) + "\n]\n"


# Thrift compact protocol, just enough for the Parquet footer.
def _varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


_zig = lambda n: _varint((n << 1) ^ (n >> 63))
I32, I64, BIN, LIST, STRUCT = 5, 6, 8, 9, 12


def _struct(fields):
    """fields: [(id, type, encoded bytes)] sorted by id. Field ids here are small and in order, so deltas fit one nibble."""
    out, last = bytearray(), 0
    for fid, typ, body in fields:
        out.append(((fid - last) << 4) | typ)
        out += body
        last = fid
    return bytes(out) + b"\0"


def _i(n):
    return _zig(n)


def _s(text):
    raw = text.encode("utf-8")
    return _varint(len(raw)) + raw


def _list(typ, items):
    return (bytes([(len(items) << 4) | typ]) if len(items) < 15 else bytes([0xF0 | typ]) + _varint(len(items))) + b"".join(items)


def _levels(present):
    """Definition levels (bit width 1) as RLE runs, with the 4-byte length in front."""
    runs, i = bytearray(), 0
    while i < len(present):
        j = i
        while j < len(present) and present[j] == present[i]:
            j += 1
        runs += _varint((j - i) << 1) + bytes([1 if present[i] else 0])
        i = j
    return struct.pack("<I", len(runs)) + bytes(runs)


def to_parquet(table):
    """Return the bytes of a Parquet file. Text columns are UTF8 byte arrays. value, n, spread_low and spread_high are doubles."""
    n_rows = len(table)
    body, chunks = bytearray(b"PAR1"), []
    for c in COLUMNS:
        cells = [row[c] for row in table]
        numeric = c in NUMERIC
        present = [v is not None and v != "" for v in cells]
        data = _levels(present)
        for v, ok in zip(cells, present):
            if ok:
                if numeric:
                    data += struct.pack("<d", float(v))
                else:
                    raw = str(v).encode("utf-8")
                    data += struct.pack("<I", len(raw)) + raw
        header = _struct([(1, I32, _i(0)), (2, I32, _i(len(data))), (3, I32, _i(len(data))),
                          (5, STRUCT, _struct([(1, I32, _i(n_rows)), (2, I32, _i(0)), (3, I32, _i(3)), (4, I32, _i(3))]))])
        offset = len(body)
        body += header + data
        meta = _struct([(1, I32, _i(5 if numeric else 6)), (2, LIST, _list(I32, [_i(0), _i(3)])), (3, LIST, _list(BIN, [_s(c)])), (4, I32, _i(0)),
                        (5, I64, _i(n_rows)), (6, I64, _i(len(header) + len(data))), (7, I64, _i(len(header) + len(data))), (9, I64, _i(offset))])
        chunks.append(_struct([(2, I64, _i(offset)), (3, STRUCT, meta)]))
    schema = [_struct([(4, BIN, _s("schema")), (5, I32, _i(len(COLUMNS)))])]
    schema += [_struct([(1, I32, _i(5 if c in NUMERIC else 6)), (3, I32, _i(1)), (4, BIN, _s(c))] + ([] if c in NUMERIC else [(6, I32, _i(0))])) for c in COLUMNS]
    group = _struct([(1, LIST, _list(STRUCT, chunks)), (2, I64, _i(len(body) - 4)), (3, I64, _i(n_rows))])
    footer = _struct([(1, I32, _i(1)), (2, LIST, _list(STRUCT, schema)), (3, I64, _i(n_rows)), (4, LIST, _list(STRUCT, [group])), (6, BIN, _s("glassbay"))])
    return bytes(body) + footer + struct.pack("<I", len(footer)) + b"PAR1"


def fill(text, table, folder):
    """Put the counts and file sizes of the export into the {{placeholders}} of results.html."""
    count = lambda c: len({row[c] for row in table if row[c] not in (None, "")})
    verified = sum(1 for row in table if row["verified"])
    cats = len({row["entry"].split("/")[0] for row in table})
    kb = lambda ext: f"{max(1, round((folder / ('glassbay-results.' + ext)).stat().st_size / 1024)):,}"
    values = {"rows": f"{len(table):,}", "verified": f"{verified:,}", "unverified": f"{len(table) - verified:,}", "entries": f"{count('entry'):,}",
              "catalogues": f"{cats} catalogue" + ("" if cats == 1 else "s"), "models": f"{count('model'):,}", "metrics": f"{count('metric'):,}", "papers": f"{count('source_url'):,}",
              "no_n": f"{sum(1 for row in table if row['n'] is None):,}", "no_spread": f"{sum(1 for row in table if row['spread_type'] is None):,}", "columns": str(len(COLUMNS)),
              "csv_kb": kb("csv"), "json_kb": kb("json"), "parquet_kb": kb("parquet")}
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def write(out, scores, names):
    """Write the three files under out/data/export/. Return the table and the folder."""
    table = rows(scores, names)
    folder = out / "data" / "export"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "glassbay-results.csv").write_text(to_csv(table), encoding="utf-8", newline="")
    (folder / "glassbay-results.json").write_text(to_json(table), encoding="utf-8")
    (folder / "glassbay-results.parquet").write_bytes(to_parquet(table))
    return table, folder
