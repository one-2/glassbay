# Hugging Face registration prep (GB issue 6)

Nothing in this folder is published. Nothing was written to Hugging Face. Nobody was contacted. Every number is unverified, because GB issue 52 (unreliable numbers) is not fixed. This folder is offline preparation only.

Method. I read `catalogs/evals/*.json` (n=64 entries) and `catalogs/_results/evals/*.json` (n=17 files, 358 records). I made read-only Hugging Face API calls (dataset info and datasets-server splits) for 11 candidate datasets on 2026-12-16. I did not run any eval.

## Rule for "qualifies"

An eval qualifies when all three hold:
1. The catalogue records a Hub dataset link and the dataset is public and not gated on the Hub (measured by API: `gated` is false).
2. The task is clear: the dataset has a named config and split.
3. The catalogue has at least one numeric result record.

## Qualifying evals (n=9 of 64)

| Eval | Hub dataset | Licence (Hub card) | Records | Distinct model names | Tasks drafted |
|---|---|---|---|---|---|
| air-bench-2024 | stanford-crfm/air-bench-2024 | cc-by-4.0 | 12 | 6 | 1 |
| attaq | ibm-research/AttaQ | mit | 9 | 1 | 1 |
| do-not-answer | LibrAI/do-not-answer | apache-2.0 | 50 | 6 | 1 |
| dynabench | montehoover/DynaBench | mit | 11 | 3 | 1 |
| piarena | sleeepeer/PIArena | mit | 9 | 4 | 1 (split open) |
| polyguardprompts | ToxicityPrompts/PolyGuardPrompts | cc-by-4.0 | 15 | 7 | 1 |
| s-eval | IS2Lab/S-Eval | cc-by-nc-sa-4.0 | 41 | 20 | 1 (config open) |
| safepyramid | ByteDance/SafePyramid | cc-by-4.0 | 108 | 15 | 1 |
| xl-safetybench | AIM-Intelligence/XL-SafetyBench | cc-by-4.0 | 103 | 39 | 2 |

Licences: 4 cc-by-4.0, 3 mit, 1 apache-2.0, 1 cc-by-nc-sa-4.0 (n=9). The catalogue licence and the Hub card licence match for all 9 (observed). S-Eval is non-commercial and share-alike. Copying its data into another repo needs a licence review.

## Excluded, with reason (observed)

| Reason | Count | Evals |
|---|---|---|
| Catalogue says public, Hub says gated (auto) | 2 | wildguardmix, xstest-response. The catalogue `access` field is wrong for these. |
| Catalogue says gated | 6 of the 17 with results | afriguard, expguardmix, harmfulskillbench, sorry-bench-202503, tracesafe-bench, wildjailbreak |
| No numeric result records | 47 | all others |
| No Hub dataset link | 1 | inspect-evals (also has no results) |

Counts overlap: an eval can fail more than one rule. 17 evals have results; 9 qualify, 2 fail on a Hub gate, 6 fail on a catalogue gate.

## eval.yaml drafts

Path: `hf-prep/eval-yaml/<owner>__<dataset>/eval.yaml` (9 files; each parses as YAML, checked with PyYAML). Format follows https://huggingface.co/docs/hub/eval-results: `name`, `description`, `tasks[].id`, `config`, `split`. I set no `evaluation_framework`, `solvers` or `scores`, because no inspect-ai setup exists for these evals.

Open items:
- The docs say the eval.yaml sits at the root of the dataset repo, and Hugging Face allow-lists the repo. So only the dataset owner can add it to the original repo. Whether a copy of the data in our own repo is acceptable is an open question; it depends on licence. I did not decide.
- PIArena (split) and S-Eval (config) have many splits or configs. The draft marks the choice as a TODO for the owner.
- Task ids are my choice (slug of the eval name). `scripts/hf_cards.py` writes `task_id` from the result record (for example "AIR-Bench 2024"). Hugging Face requires it to equal the `eval.yaml` task id. These differ today. This blocks any `.eval_results` output until fixed. I did not change the script.
- `details.hf_benchmark` is unset in all 64 entries (observed). It would be set only after Hugging Face allow-lists a dataset.

## Model repos that would receive results

Resolved model repos: 0 (measured). No record in `catalogs/_results` has `model.hf_id` (0 of 358). `scripts/hf_cards.py` writes `.eval_results` only for records with an `hf_id`, a known `n` and role `eval`. Today 0 of 358 records have `hf_id`, and 0 of 358 have `n` among the 9 qualifying evals.

`hf-prep/results-unverified.csv` lists all 358 records of the 9 qualifying evals: model name, metric, value, source URL, locator, setting, role. Source of every number: the paper the record cites, read by the paper parser. Every number is unverified (GB issue 52). Many model names are not Hub models (for example Claude, GPT-4, "Avg", "All", "10 frontier and 27 local models"). Mapping names to Hub repos is not done. A person must do it. Many rows are classifiers or defences, not chat models.

## Not checked

- No result value was compared with its source paper.
- No model name was mapped to a Hub repo.
- Eval.yaml was not validated by Hugging Face (push-time validation needs a push).
- Dataset licences were read from the Hub card only, not from the papers.
- Whether the dataset owners want registration. The issue says to ask them. Nobody was asked.
