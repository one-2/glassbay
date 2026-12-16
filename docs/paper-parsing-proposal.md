# Paper parsing failure analysis and proposal (GB #52)

Status: **proposal, partly implemented** (checked 2026-12-16 against `one-2/glassriver` main `68026a8`).

`one-2/glassriver` PR #44 implements zero-argument macro expansion, LaTeX table parsing and an attribution filter (`extract-v5`). The gain from PR #44 on precision and recall is not measured. The held-out run of `extract-v5` (`one-2/glassriver` PR #62) gives numbers that rest on 1 chunk. They are not comparable with earlier runs.

`one-2/glassbay` displays parsed paper results from `catalogs/_results/` (40 JSON files at `staging` commit `2788de1`) and shows the unreliability warning in `results.html` and `catalogs.js`. The paper-parsing pipeline itself lives in `one-2/glassriver` (`fetch.py`, `chunk.py`, `extract.py`, `verify.py`, `consolidate.py`, `cards.py`). Fixing `one-2/glassbay#52` therefore requires changes and re-extraction in `one-2/glassriver` before `glassbay` removes the warning.

## Failure modes in `one-2/glassriver`

The "Observed fault" column describes the code before PR #44. The "State" column describes main `68026a8`, from a code read, not from a new extraction run.

| Stage | File | Observed fault | Evidence | State |
|---|---|---|---|---|
| Fetch & flatten | `fetch.py` | Only `\input` / `\include` and `%` comments are expanded; `\newcommand` / `\def` macros stay unexpanded. | `judge_gold.jsonl` row 135 (`2608.21230`) has `\RecallDirectCore{}` instead of a number. | Fixed for zero-argument macros. Macros with parameters stay unexpanded. |
| Chunking | `chunk.py` | Regex matches `table\|sidewaystable\|wraptable`, missing `longtable` and standalone `tabular`. PDF fallback (`chunks_from_pdf_text`) slices `lines[i-40:i+40]` around `Table N:` with no column structure. Top-16 cap (`max_chunks_per_paper: 16`) can drop tables in long papers. | Observed in `chunk.py` and `config.yaml`. | `longtable` and standalone `tabular` are parsed. The PDF fallback and the top-16 cap are unchanged. |
| Extraction | `extract.py`, `extract.md` | Raw LaTeX tables with `\multicolumn` / `\multirow` cause off-by-one column and setting errors. Background/cited numbers are extracted as this paper's results. `derive_quote` searches single lines, failing on wrapped rows. | `glassriver#20`: 12/15 pass rows right (80%, 95% Wilson CI 55–93%). `glassriver#21`: 5/10 right on one interp paper (e.g. rank-1 value labelled top-3), 8/10 right on a second (rows picked by hand). `judge_gold.jsonl` (`n=78`): 4 `C6` fails from cited/background numbers. 4 `C2` fails, all synthetic (hand-made errors, not extractor output). | Table grids, `cited_from_other_work`, a citation filter and a multi-line quote fallback are in the code. Effect on output is not measured. |
| Verification | `verify.py`, `judge_v4.md` | Verifies precision of extracted rows, not recall (missed rows). Cannot fix misread wide LaTeX tables if the judge also misreads raw LaTeX. | Held-out runs with rubric `judge_v3.md`, 6 of 29 rows synthetic. `eval/runs/v3-heldout-api_haiku.json` (`n=29`): agreement `0.897`, kappa `0.845`, `false_pass=0`, `false_fail=2`. `v3-heldout-api_judge.json` (`n=29`): agreement `0.966`, kappa `0.948`, `false_pass=1`, `false_fail=0`. | Unchanged by PR #44. |
| Card linking | `cards.py`, `entries.py` | String/token matching (`MIN_RATIO = 0.6`) + LLM judge links wrong rows; wrong paper `links.Paper` on entries propagates wrong results. | `glassriver#20`: 66/89 links right (74%). `glassbay#51`: 5/5 sampled toxicity classifiers cited a base-model or family paper. | Matching in `cards.py` is unchanged. `one-2/glassbay` PR #66 removed the wrong paper link from 10 guardrail entries. |

## Proposed method

Stored papers need a new chunk run before extraction, so that the `chunks` table holds the parsed grids.

1. **Deterministic LaTeX macro expansion and table parsing (`glassriver/fetch.py`, `chunk.py`)**: done in PR #44, except the PDF parser.
   - Expand zero-argument `\newcommand` / `\def` definitions in `flatten_tex` before chunking so numeric macros resolve to their printed values.
   - Parse `table`, `sidewaystable`, `wraptable`, and `longtable` environments into structured `(caption, col_headers, row_header, cell_text)` records in Python (handling `&`, `\\`, `\multicolumn`, `\multirow`) before LLM extraction.
   - Replace the `lines[i-40:i+40]` PDF heuristic with a layout-aware PDF table parser (for example `pdfplumber` or `pymupdf` `find_tables()`).

2. **Cell-anchored extraction and attribution filter (`glassriver/extract.py`)**: done in PR #44.
   - Send parsed table grids (explicit row header + column header path per cell) instead of raw LaTeX so column shifts (C2) and lost ablation labels (C5) are structurally prevented.
   - Add an explicit `cited_from_other_work` boolean in the extraction schema and drop rows where the surrounding sentence attributes the number to prior work (C6).
   - Anchor `source_quote` to the parsed cell/row or multi-line sentence rather than a single raw LaTeX line.

3. **Two-tier verification and recall audit (`glassriver/verify.py`)**: audit not done. It needs new labels on `extract-v5` output.
   - Keep the deterministic checks (`parse_number`, `number_in`, `name_in`, `is_generic`) and run `judge_v4.md` on a model family distinct from the extractor (per `config.yaml`).
   - Measure both precision and recall on a stratified sample of tables and text chunks (`n >= 100` rows) before promoting results.

4. **Provenance in GlassBay results (`glassbay/scripts/entries.py`, `catalogs/_results/`)**: not done.
   - Optionally include `source_quote` in `catalogs/_results/` records so every published number on GlassBay carries the exact excerpt text alongside `locator` and `source.url`.
   - This also needs a change in `record()` in `glassriver/cards.py`. `check_result` in `scripts/entries.py` rejects the key now.

## Unblocking criteria for `one-2/glassbay#52`

`one-2/glassbay#52` should remain open (and the `results.html` / `catalogs.js` warning should remain visible) until:
1. The new extraction and table-parsing method is implemented and tested in `one-2/glassriver`. PR #44 implements the LaTeX table part and the attribution filter, with unit tests. The PDF table parser is not implemented. The end-to-end extraction test is open (`one-2/glassriver#20`).
2. A held-out audit (`n >= 100` extracted rows across eval, guardrail, and interp papers) measures precision >= 95% and link accuracy >= 95%.
3. `catalogs/_results/` in `one-2/glassbay` is regenerated from the verified `glassriver` database and passes `scripts/build.py` and `tests/`.
