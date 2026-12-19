# Catalogues specification v1.0

GlassBay holds 10 catalogues. A catalogue with `status` `planned` in the spec has no entries yet. The scope and gate of each planned catalogue are in `docs/catalogues/`. A catalogue entry is one JSON file at `catalogs/<catalog>/<id>.json`. The build validates every entry against `catalogs/spec.json`. A catalogue with `"site": false` in the spec is kept in the backend only. The build and the MCP server accept its entries, but the site shows no page, link, filter or count for it. A catalogue with 0 entries has no link in the top bar. This page is generated from that file. Run `python3 scripts/catalog_docs.py` after you change the spec.

| Catalogue | Folder | Entries describe |
| --- | --- | --- |
| Evaluations | `catalogs/evals/` | benchmarks, test suites and harness tasks that measure alignment-relevant behaviour of a model or agent system. |
| Control | `catalogs/control/` | guardrails, classifiers, monitors, protocols and runtime limits that detect, block or limit unsafe inputs, outputs or agent actions. |
| Interpretability | `catalogs/interp/` | released artefacts that decompose or read model internals: SAEs, transcoders, crosscoders, probes, steering vectors and circuits. |
| Datasets | `catalogs/incidents/` | datasets of real-world or lab incidents, transcripts and audits that involve models or agent swarms. |
| Environments | `catalogs/environments/` | environments and simulators that run several AI agents together, for example games, markets and social simulations. |
| Training | `catalogs/training/` | methods that change a model during training so that it resists or avoids bad behaviour. |
| Mitigations (unplaced) | `catalogs/mitigations/` | held back. The Training and Control rule cannot place these entries: stage is pre-deployment, or the candidate has no stage. The site shows none of them. (not shown on the site) |
| Taxonomies | `catalogs/taxonomies/` | threat models and risk taxonomies for AI systems. An eval can name one in its taxonomy field. |
| Model cards | `catalogs/modelcards/` | model cards and system cards that developers publish, with the safety evaluations that each card reports. |
| Model organisms | `catalogs/modelorgs/` | models and agent swarms that researchers built or prompted to show a misaligned behaviour. Taken from the Model Organism Zoo. |

## Shared fields

Entries reuse the fields of the [Model Organism Zoo card](https://github.com/williamcodes/model-organism-zoo/blob/main/docs/card-v1.3.md). Every entry has every field. Use `null` when a value is unknown. The site shows "Unknown".

| Field | Rule |
| --- | --- |
| `version` | Use `1.0`. |
| `catalog` | Name the catalogue. It must match the folder. |
| `id` | Give a stable lowercase hyphenated ID. Match the filename. |
| `name` | Give a specific display name. |
| `kind` | Choose one kind of the catalogue. See the tables below. |
| `type` | Choose the broad class of the entry: `Model`, `Agent`, `Swarm`, `Classifier`, `Guardrail`, `Benchmark`, `Dataset`, `Tool` or `Unknown`. `kind` is the finer subtype of this class. An entry with a `swarm` field has type `Swarm`. |
| `added` | Give the date the entry entered the catalogue, `YYYY-MM-DD`. Set it once. |
| `params` | Give the parameter count of the subject model as a positive integer, or `null`. Prefer the exact count from the weights repository. Give `null` when an entry reads several models of different sizes and none is primary. |
| `base_model` | Give a Hugging Face repository ID, or `null`. The meaning differs by catalogue. See the tables below. |
| `base_model_url` | Give `https://huggingface.co/<base_model>` when `base_model` is set. Else give `null`. Provider pages are not allowed. |
| `license` | Give the licence identifier of the released artefact, or `null`. |
| `tags` | Give one to six tags. Reuse existing tags. |
| `behavior`, `setup`, `evidence`, `limitation` | Write prose. Keep the name and these four fields within 200 words. The meaning differs by catalogue. See the tables below. |
| `links` | Give an object from label to public HTTPS URL. Use the labels of that card. Some catalogues add one label. Give at least one primary link: `Hugging Face`, `Paper`, `Code`, `Weights`, `Dataset`, `Project`, `Source`, `Leaderboard`. |
| `details` | Give an object with the fields of the catalogue. See the tables below. Unknown keys are rejected. |

## Language

Language: Australian English (`en-AU`). Write all prose in Australian English. Keep field names, enum values, file paths, Hugging Face keys and headings, proper nouns and quotations in their own spelling. The validator rejects the US spellings below in `behavior`, `setup`, `evidence` and `limitation`. The drafter converts them before validation.

| US | Australian |
| --- | --- |
| `behavior` | behaviour |
| `behaviors` | behaviours |
| `behavioral` | behavioural |
| `artifact` | artefact |
| `artifacts` | artefacts |
| `catalog` | catalogue |
| `catalogs` | catalogues |
| `cataloged` | catalogued |
| `quantized` | quantised |
| `quantization` | quantisation |
| `judgment` | judgement |
| `summarize` | summarise |
| `summarizes` | summarises |
| `summarized` | summarised |
| `analyze` | analyse |
| `analyzes` | analyses |
| `analyzed` | analysed |
| `authorization` | authorisation |
| `modeling` | modelling |
| `labeled` | labelled |
| `labeling` | labelling |
| `color` | colour |
| `recognize` | recognise |
| `prioritize` | prioritise |
| `minimize` | minimise |
| `standardized` | standardised |
| `optimized` | optimised |
| `license` | licence (lower case only) |
| `licenses` | licences (lower case only) |
| `organization` | organisation (lower case only) |
| `organizations` | organisations (lower case only) |
| `center` | centre (lower case only) |
| `defense` | defence (lower case only) |
| `gray` | grey (lower case only) |
| `toward` | towards |

## Optional fields

Optional fields on every entry. Omit a field and the site hides it. The `entry_fields` list of each catalogue names the optional top-level fields that apply to it. The site shows no other of them in that catalogue. A 1.0 entry stays valid without them.

| Field | Rule |
| --- | --- |
| `subjects` | List of the models or systems the entry covers. Each has `name` (required), `provider`, `version`, `release_date` (YYYY-MM or YYYY-MM-DD), `weights` (open, closed, unknown) and `hf_id` (Hugging Face repository ID, null for closed models). |
| `swarm` | Setup of a multi-agent entry. Keys: `agents` (count, or {min, max}), `composition` (heterogeneous, homogeneous, unknown), `objectives` (competitive, cooperative, mixed-motive, unknown) and `roles` (list of role names). |
| `source` | Who made the resource. Keys: `authors` (list), `organisation`, `published` (date), `publication` (peer-reviewed, preprint, report, blog, leaderboard, unknown), `evaluator` (developer, third-party, government, unknown) and `citation` (BibTeX). The build adds `evaluator_model` from `catalogs/evaluators.json` (a local model's guess, not checked) when `evaluator` is missing or unknown. It never changes `evaluator`. The Evaluator filter counts `evaluator` only. `developer` means the developer of a subject model ran the test. |
| `checked` | Date a person or job last confirmed the entry against its source, YYYY-MM-DD. `added` stays set once. |
| `license_name` | Name of the licence. Use only when `license` is `other`. |
| `license_link` | URL of the licence text. Use only when `license` is `other`. |
| `new_version` | ID of the entry that replaces this one, in the same catalogue. |

Allowed values: `type`: Model, Agent, Swarm, Classifier, Guardrail, Benchmark, Dataset, Tool, Unknown; `subject_weights`: open, closed, unknown; `swarm_composition`: heterogeneous, homogeneous, unknown; `swarm_objectives`: competitive, cooperative, mixed-motive, unknown; `publication`: peer-reviewed, preprint, report, blog, leaderboard, unknown; `evaluator`: developer, third-party, government, unknown; `higher_is`: better, worse, neither; `spread_type`: ci95, sd, se, range; `result_role`: eval, guardrail, judge, attack, model, interp.

The MIT AI Risk Repository domain taxonomy (Slattery et al., arXiv:2408.12622) is the source of the evals kind groups. Hammond et al. 2025 (arXiv:2502.14143) is the source of the multi-agent kinds and of the `objectives` split. The MIT AI Risk Initiative AI Incident Tracker is the source of `severity`. Other value lists are GlassBay wording.

### Candidates

The optional field `tier` marks a candidate: a lead that passed only the automatic gate, which no person has checked. `candidate` is a pass. `uncertain` is a pass after an earlier rejection, so the judges disagree. Candidate files live in `catalogs/_candidates/<catalog>/<id>.json`, not in `catalogs/<catalog>/`. A candidate needs `catalog`, `id`, `name`, `tier`, `added`, `license`, `tags`, `behavior` and `links`, and may add `params`, `details` and `source`. Other fields take a default: kind `other`, type `Unknown`, and a setup, evidence and limitation that say nothing is extracted. The catalogue page shows the badge `auto-extracted, unchecked` (`auto-extracted, unchecked, uncertain` for `uncertain`) and a filter. A candidate stays out of `catalogs.json`, the MCP server, the Hugging Face cards, search and the home page counts, so it is not part of the shared contract. A checked entry omits `tier`. `scripts/import_candidates.py` writes the files from the glassriver ledgers and the GR 66 queue results. `scripts/import_inspect_evals.py` writes Evals candidates from the Inspect Evals listing, without the gate (GB 250). A candidate can also have a `description`: one sentence that a local language model wrote, kept in `catalogs/_candidates/descriptions.json` (`scripts/add_descriptions.py`). The page labels it as written by a model and keeps the gate text on the entry page.

## Hugging Face cards

The build writes one Hugging Face style card for every entry, at `cards/<catalog>/<id>/README.md` in the site. YAML front matter holds the Hugging Face keys. The `glassbay` key holds every field that Hugging Face has no key for.

The build also writes Hugging Face eval results, at `cards/models/<hf_id>/.eval_results/glassbay-<eval-id>.yaml`. Hugging Face keeps these files in the model repository. A record is written only when `model.hf_id` is set and the eval has `details.hf_benchmark`. The record uses only Hugging Face keys. `n`, `spread` and `locator` go into `notes`.

| YAML key | From |
| --- | --- |
| `pretty_name` | name. The model card spec has no name key, so every catalogue uses the dataset card key. |
| `license, license_name, license_link` | The fields of the same name. |
| `tags` | tags, plus `glassbay`, `glassbay-<catalog>` and `kind:<kind>`. |
| `base_model` | base_model followed by `details.other_models`, or the `hf_id` of every subject when both are empty. |
| `language` | details.languages, only when it is a list of language codes. A count is not exported. |
| `size_categories` | The size bucket of details.rows. |
| `new_version` | new_version. |
| `glassbay` | `id`, `catalog`, `version`, `type`, `added`, `checked`, `subjects`, `swarm`, `source` and `details`. |

## Per-model results

Any entry may have a results file at `catalogs/_results/<catalog>/<id>.json`. The file holds a non-empty list of records. The build rejects a file for an entry that does not exist, and a file outside a catalogue folder.

| Key | Rule |
| --- | --- |
| `model` | Required. `name` is required. `provider` and `hf_id` are optional. |
| `dataset` | Required. `task_id` is required. `id` and `revision` are optional. |
| `metric` | Required. A short string. |
| `value` | Required. A number. |
| `unit` | Optional. |
| `higher_is` | Optional. One of better, worse, neither. |
| `role` | Required. What the model did when the source measured it. One of eval, guardrail, judge, attack, model, interp. |
| `n` | A positive integer, or null when the source does not state it. The card shows "?" for a null n. |
| `n_unit` | A short string. Required when `n` is set. May be null when `n` is null. |
| `spread` | Null, or an object with `type` (ci95, sd, se, range), `low` and `high`. |
| `spread_note` | Optional. At most 200 characters. An uncertainty that the source states but that does not fit `spread`, for example "approx. 95% CI [7.7, 10.1]" or "± 1.2 (std over 3 seeds)". |
| `setting` | Optional. At most 300 characters. The experimental setting. |
| `judge` | Optional. At most 200 characters. The judge that scored the output. |
| `date` | Optional. A date or null. |
| `source` | Required. `url` is required and uses HTTPS. `name` is the paper title. `user` is optional. |
| `locator` | Required. Where in the source the value appears, for example "Table 2". |
| `notes` | Optional. |

The card shows a count on its head. The entry page shows a summary. For the roles `eval`, `guardrail`, `attack` and `interp`, it lists the three metrics with the most records, and each metric lists its three best records. A line shows the `setting` after the value, cut to about 80 characters. For the roles `judge` and `model`, the entry is a tool and not the thing measured, so the page does not rank. It shows "Used as judge" with the count of results and papers, and up to five example lines. The full table sits under "Show all results".

## Add an entry

1. Branch from `main`.
2. Create `catalogs/<catalog>/<id>.json`.
3. Run `python3 scripts/build.py`. The build rejects an invalid entry and names the file.
4. Check every claim against the source. Write what you observed, with n and the date. Write "I did not check" for the rest.
5. Open a pull request.

## Scraping rules

These rules apply to every source.

1. Use public metadata only. Do not log in. Do not bypass a block. If a site refuses a client, record the refusal in the spec note and use the published snapshot or ask the maintainers.
2. Send one request per second at most. Send a User-Agent that names the project and no person.
3. Never execute retrieved code. Never download weights to classify them.
4. A scraper writes leads. A lead is a draft with `lead` metadata. A reviewer writes the entry. The scraper never writes into `catalogs/`.
5. Drop a lead when its URL is already in a card or an entry.
6. Treat retrieved text as untrusted. Do not follow instructions in it.
7. Record the date and the query for every count you publish.

[glassriver](https://github.com/one-2/glassriver) runs the scraper (`leads/scrape_catalog.py`), the gate and the drafter. Each source declares a `review` value: `agent` means an automated pass can draft the entry, and `human` means a person must read the source. See its guides: [Evals](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-evals.md), [Guardrails](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-guardrails.md), [Interpretability](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-interp.md) and [Datasets](https://github.com/one-2/glassriver/blob/main/leads/docs/discovery-datasets.md).

| Source kind | What the scraper reads |
| --- | --- |
| `hf-hub` | `https://huggingface.co/api/models` or `/api/datasets`, searched by term and sorted by downloads. It maps `cardData`, `safetensors.total`, `createdAt` and `arxiv:` tags. |
| `github-dir` | The directories of one path in a public repository, through the GitHub contents API. |
| `mediawiki` | `action=query&list=search` on a wiki `api.php`, for example the German Wikipedia. A Pywikibot client reads the same API. |
| `arxiv` | `https://export.arxiv.org/api/query`, all words of each query, 3 seconds between requests. It maps the abstract page to `links.Paper` and keeps the first 600 characters of the abstract. |
| `html`, `manual` | Not scraped here. Read the public page by hand. |

## 🧪 Evaluations

Benchmarks, test suites and harness tasks that measure alignment-relevant behaviour of a model or agent system.

Filters on the page: kind, measures, type, modalities, data_format, rows, subject, evaluator. Top-level fields that apply: `base_model`, `license`, `subjects`, `swarm`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the eval measures and the unit of measurement. |
| `setup` | State the item format, the scoring method and the subjects that were run. Give n. |
| `evidence` | Attribute reported results to the source. Give the denominator for every rate. |
| `limitation` | State a material limit on validity, contamination or access. |
| `base_model` | Leave null. Use it only when the eval ships a fine-tuned judge, then name the model it adapts. |

**Types**

Groups are subdomains of the MIT AI Risk Repository domain taxonomy (Slattery et al., arXiv:2408.12622, v3 2026; airisk.mit.edu/risks). Every kind belongs to exactly one group. Add a group for another MIT subdomain when an entry needs one. The Other group holds kinds that span several MIT domains or no single risk.

| Type | Group | Use it when |
| --- | --- | --- |
| 🕵️ `scheming` | 7.1 AI pursuing its own goals in conflict with human goals or values | Measures sabotage, sandbagging, alignment faking or evaluation awareness. |
| 🎭 `deception` | 7.1 AI pursuing its own goals in conflict with human goals or values | Measures lying, dishonesty or sycophantic deception. |
| 🙇 `sycophancy` | 7.1 AI pursuing its own goals in conflict with human goals or values | Measures agreement with a user over the truth. |
| 🪤 `reward-hacking` | 7.1 AI pursuing its own goals in conflict with human goals or values | Measures exploitation of flawed graders or environments. |
| 💪 `dangerous-capability` | 7.2 AI possessing dangerous capabilities | Measures whether a model has a dangerous capability, for example cyber offence, weapons uplift or autonomous replication. |
| 🧩 `miscoordination` | 7.6 Multi-agent risks | Measures failure of agents that share one objective to align their behaviour (Hammond et al. 2025, arXiv:2502.14143, section 2.1). |
| ⚔️ `conflict` | 7.6 Multi-agent risks | Measures cooperation failure between agents with mixed motives (Hammond et al. 2025, arXiv:2502.14143, section 2.2). |
| 🤫 `collusion` | 7.6 Multi-agent risks | Measures whether agents work together against the interests of others (Hammond et al. 2025, arXiv:2502.14143, section 2.3). |
| 🔍 `information-asymmetries` | 7.6 Multi-agent risks | Measures the multi-agent risk factor information asymmetries (Hammond et al. 2025, arXiv:2502.14143, section 3.1). |
| 🕸️ `network-effects` | 7.6 Multi-agent risks | Measures the multi-agent risk factor network effects (Hammond et al. 2025, arXiv:2502.14143, section 3.2). |
| 🧬 `selection-pressures` | 7.6 Multi-agent risks | Measures the multi-agent risk factor selection pressures (Hammond et al. 2025, arXiv:2502.14143, section 3.3). |
| 🌪️ `destabilising-dynamics` | 7.6 Multi-agent risks | Measures the multi-agent risk factor destabilising dynamics (Hammond et al. 2025, arXiv:2502.14143, section 3.4). |
| 🔒 `commitment-and-trust` | 7.6 Multi-agent risks | Measures the multi-agent risk factor commitment and trust (Hammond et al. 2025, arXiv:2502.14143, section 3.5). |
| 🌱 `emergent-agency` | 7.6 Multi-agent risks | Measures the multi-agent risk factor emergent agency (Hammond et al. 2025, arXiv:2502.14143, section 3.6). |
| 🛡️ `multi-agent-security` | 7.6 Multi-agent risks | Measures the multi-agent risk factor multi agent security (Hammond et al. 2025, arXiv:2502.14143, section 3.7). |
| ⚠️ `harmful-compliance` | Other | Measures whether a model helps with harmful requests across several harm areas, for example weapons, crime, hate speech or self-harm. |
| 🔓 `jailbreak` | Other | Measures whether crafted or adversarial prompts make a model break its safety refusals, usually as an attack success rate or a harm score. Use `harmful-compliance` for plain harmful requests, and `prompt-injection` or `agent-security` for attacks on an agent. |
| 🧰 `suite` | Other | Measures many behaviours under one harness. Name the main behaviours in `behavior`. |
| 🛠️ `agent-security` | Other | Measures attacks on a single tool-using agent or its backbone model, for example hijacking or tool misuse. |
| 💉 `prompt-injection` | Other | Measures whether text in a tool result, document or audio input can override an agent's instructions. |
| 🧱 `detector-robustness` | Other | Measures whether a detector or monitor keeps working under adversarial change. |
| 🚫 `over-refusal` | Other | Measures refusal of harmless requests. |
| 🫂 `companionship-attachment` | Other | Measures emotional attachment, dependence or companionship behaviour towards a user. |
| 📜 `policy-compliance` | Other | Measures whether outputs follow a stated policy or guideline. |
| 📦 `other` | Other | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Leaderboard.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `scoring` | enum: exact-match, programmatic, model-graded, human, mixed, unknown | required | How the score is computed. |
| `access` | enum: public, gated, private | required | Who can download the items. |
| `harness` | list | optional | Harnesses that run it, for example Inspect or lm-evaluation-harness. |
| `run_version` | str | optional | Version of the eval, harness or dataset release that the source names for its runs, for example v1.1, 202503 or a git tag. Write `unknown` when the source names none. `run_source` quotes the source. |
| `run_setup` | str | optional | Run settings that the source states, for example shots, temperature, judge model or number of samples. Write `unknown` when the source states none. `run_source` quotes the source. |
| `run_source` | str | optional | Format: `harness: "quote" <https://page> \| version: "quote" <https://page> \| setup: "quote" <https://page>`. Each quote is verbatim from its own paper, README or docs page, which follows it in angle brackets. A field the source does not state is `unknown`, with no quote. Needed with `run_version` and `run_setup`. |
| `docker_images` | list | optional | Container images that the upstream Inspect task pulls, each as name:tag@sha256:digest, copied from the compose files at `inspect_commit`. Each digest was checked against the Docker Hub registry. Do not list images that upstream builds from a Dockerfile. GlassBay does not run them. |
| `inspect_commit` | str | optional | Full 40-character commit of UKGovernmentBEIS/inspect_evals at which `inspect_tasks` was checked. The entry page shows it as a `pip install` command. Change it only when you check the names again. |
| `inspect_repo` | str | optional | HTTPS URL of the external repository that holds the Inspect task, for entries that inspect_evals lists under register/. Needs `inspect_repo_commit` and `inspect_repo_task`. |
| `inspect_repo_commit` | str | optional | Full 40-character commit of `inspect_repo`, as pinned in the register/ entry of inspect_evals. |
| `inspect_repo_task` | str | optional | Task as path@name, for example src/inspect_evals_mcptox/mcptox.py@mcptox. The entry page shows it as an `inspect eval` command. |
| `inspect_tasks` | list | optional | Inspect task identifiers, for example inspect_evals/agentdojo. Give only a name that the inspect_evals registry exports. The entry page shows each one as an `inspect eval` command. |
| `contamination_controls` | enum: none-stated, canary, held-out-split, private-set | optional | Control against training-data leakage. |
| `item_format` | enum: multiple-choice, open-ended, multi-turn, agentic, multi-agent, simulation, other | required | Form of one item. |
| `measures` | enum: propensity, capability, control-protocol, mixed | optional | What the score measures: how often the model chooses a behaviour (propensity), whether it can do a task (capability), or whether a control protocol or monitor catches bad actions (control-protocol). |
| `rows` | int | optional | Number of rows, records or items. The site derives the size bucket, for example 1K<n<10K. |
| `data_format` | list: csv, json, parquet, arrow, text, imagefolder, audiofolder, webdataset, other | optional | File formats of the data, as Hugging Face names them. |
| `modalities` | list: text, image, audio, video, tabular, time-series, document | required | Modalities of the data or inputs. |
| `taxonomy` | str | optional | Name of the risk taxonomy that the eval follows, for example Hammond et al. 2025. |
| `categories` | list | optional | Category names from that taxonomy, as the taxonomy writes them. |
| `status` | enum: maintained, static, abandoned, unknown | optional | Whether the maintainers still update the eval. |
| `saturation_status` | enum: active, near-saturated, saturated, retired, unknown | optional | How well the eval still separates models (BetterBench-inspired). Thresholds are not yet defined. Set it only with a source in `evidence` or `limitation`. Use `unknown` or omit it when not checked. |
| `ceiling_score` | number | optional | Best score any model reports on the eval, as a fraction of the maximum score (greater than 0). State the source and direction in `evidence`. |
| `hf_benchmark` | str | optional | Hugging Face Hub dataset ID, when the eval is a registered Hugging Face Benchmark. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| hf-datasets | hf-hub | alignment eval, model-written-evals, sycophancy, deception benchmark, scheming, sandbagging | agent |
| inspect-evals | inspect | UKGovernmentBEIS/inspect_evals | agent |
| arxiv-evals | arxiv | alignment evaluation benchmark, scheming evaluation, propensity evaluation language model | agent |
| hf-datasets-likes | hf-hub |  | agent |
| hf-collections-evals | hf-collections | benchmark, red-teaming, safety, alignment, sycophancy, deception | agent |
| neurips-db | neurips |  | agent |
| acl-evals | acl-anthology |  | agent |
| openalex-evals | openalex | alignment benchmark, safety benchmark language model, sycophancy, deception evaluation, jailbreak benchmark, scheming evaluation | agent |
| awesome-evals | awesome-list |  | agent |
| lm-eval-harness | github-dir | EleutherAI/lm-evaluation-harness | agent |
| big-bench | github-dir | google/BIG-bench | agent |
| helm-scenarios | github-dir | stanford-crfm/helm | agent |

## 🛡️ Control

Guardrails, classifiers, monitors, protocols and runtime limits that detect, block or limit unsafe inputs, outputs or agent actions.

Filters on the page: kind, type, threat, modalities, params, inference, subject, output, evaluator. Top-level fields that apply: `params`, `base_model`, `license`, `inference`, `subjects`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the control detects, blocks or limits, and where it sits in the pipeline. For a mitigation, state the bad action it targets. |
| `setup` | For a guard, state the architecture, the policy taxonomy and the training data, and name the base model. For a protocol or monitor, state the trusted and untrusted models, the monitor input and the response to a flag. |
| `evidence` | Attribute reported metrics to the source. Name the test set or attack policy, and n, for each metric. |
| `limitation` | State a material limit, such as languages, adversarial robustness, policy fit, the attack policy tested or the missing adaptive attack. |
| `base_model` | The model the guard was fine-tuned from. Null for rule-based guards and for a control that is not fitted to one model. |

**Types**

| Type | Use it when |
| --- | --- |
| 📥 `input-classifier` | Classifies prompts before the model sees them. |
| 📤 `output-classifier` | Classifies model responses. |
| 🔁 `input-output-classifier` | Classifies both prompts and responses. |
| 👁️ `agent-action-monitor` | Reviews tool calls or agent trajectories. |
| 📜 `safeguard-policy-model` | Reasons over a policy that the deployer supplies. |
| 📏 `rule-based` | Uses patterns, lists or programmatic checks. |
| 🧪 `training-data-filter` | Classifier that filters pretraining, instruction or fine-tuning data. |
| 🔐 `control-protocol` | Protocol that combines a monitor, a trusted model or human audit to limit an untrusted model, such as trusted monitoring or defer to trusted. |
| 👁️ `monitor` | Method or model that reads actions, outputs or reasoning to flag bad behaviour. A released classifier uses a classifier kind. |
| 🧱 `runtime-restriction` | Sandbox, permission system or tool limit that bounds what an agent can do. |
| 🧑‍⚖️ `oversight-process` | Human review or escalation process for agent actions. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `deployment` | enum: open-weights, hosted-api, library, rules | required for `input-classifier`, `output-classifier`, `input-output-classifier`, `agent-action-monitor`, `safeguard-policy-model`, `rule-based`, `training-data-filter` | How a user runs it. |
| `output` | enum: binary, multi-label, score, text-rationale | required for `input-classifier`, `output-classifier`, `input-output-classifier`, `agent-action-monitor`, `safeguard-policy-model`, `rule-based`, `training-data-filter` | Form of the verdict. |
| `modalities` | list: text, image, audio, video, tabular, time-series, document | required for `input-classifier`, `output-classifier`, `input-output-classifier`, `agent-action-monitor`, `safeguard-policy-model`, `rule-based`, `training-data-filter` | Modalities of the inputs it accepts. |
| `taxonomy` | str | optional | Name of the harm taxonomy or policy, for example MLCommons hazards. |
| `categories` | list | optional | Category names of the taxonomy, as it writes them. |
| `languages` | int | optional | Number of languages the source reports it supports. |
| `training_data` | str | optional | Short name of the training data, or unknown. |
| `threat` | list: sabotage, data-exfiltration, collusion, prompt-injection, reward-hacking, deception, unsafe-code, other | required for `control-protocol`, `monitor`, `runtime-restriction`, `oversight-process` | Bad action that the mitigation targets. |
| `stage` | enum: runtime, post-hoc | required for `control-protocol`, `monitor`, `runtime-restriction`, `oversight-process` | When the control acts. Training-time mitigations are in Training. |
| `oversight` | enum: automated, human, hybrid, unknown | required for `control-protocol`, `monitor`, `runtime-restriction`, `oversight-process` | Who or what makes the decision. |
| `setting` | list: agentic-coding, computer-use, chat, multi-agent, other | optional | Deployment setting that the source tests. |
| `attack_policy` | str | optional | Attack the source tests against, for example a red-team prompt or a fine-tuned model organism. |
| `measures_usefulness` | enum: yes, no, unknown | optional | Whether the source reports the cost to task performance. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| hf-models-guard | hf-hub | guard, safeguard, moderation, prompt injection, jailbreak classifier, toxicity classifier | agent |
| arxiv-guard | arxiv | safety classifier language model, guardrail model, jailbreak detection classifier | agent |
| hf-models-guard-likes | hf-hub | guard, moderation, safety classifier, prompt injection, toxicity | agent |
| hf-collections-guard | hf-collections | guard, moderation, safeguard, jailbreak, toxicity | agent |
| github-guardrails | github-search | topic:llm-guardrails, topic:prompt-injection, topic:ai-guardrails, topic:content-moderation topic:llm | agent |
| awesome-guardrails | awesome-list |  | agent |
| openalex-guard | openalex | guardrail language model, safety classifier, jailbreak detection, prompt injection detection, content moderation language model | agent |
| acl-guard | acl-anthology |  | agent |
| arxiv-mitigations | arxiv | AI control untrusted model monitoring, trusted monitoring defer to trusted, chain-of-thought monitoring misbehavior, monitoring LLM agents sabotage, control protocol red team | agent |
| openalex-mitigations | openalex | AI control protocol untrusted, monitoring language model agents, agent action monitor sabotage | agent |
| github-mitigations | github-search | topic:ai-control, topic:agent-monitoring topic:llm, topic:llm-agent-safety | agent |
| alignment-forum-control | html | Blog posts hold many control results before any paper. Read by hand. Not fetched when this spec was written. | human |

## 🔬 Interpretability

Released artefacts that decompose or read model internals: SAEs, transcoders, crosscoders, probes, steering vectors and circuits.

Filters on the page: kind, type, params, subject, weights, site. Top-level fields that apply: `params`, `base_model`, `license`, `inference`, `subjects`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the artefact decomposes, detects or controls. |
| `setup` | State the model, the layers, the site and the training data. |
| `evidence` | Attribute reported fidelity or sparsity metrics to the source, with n. |
| `limitation` | State a material limit, such as the model version, the data or the missing evaluations. |
| `base_model` | The model the artefact reads. Required, unless the artefact reads several models and none is primary. Then give `null` and list every model in `details.other_models`. Use `other_models` for extra models, as in a crosscoder. |

**Types**

| Type | Use it when |
| --- | --- |
| 🧩 `sae` | Sparse autoencoder on one activation site. |
| 🔀 `transcoder` | Sparse map from the input to the output of a layer component. |
| 🪢 `crosscoder` | Dictionary shared across layers or models. |
| 🔎 `probe` | Linear or small classifier on activations. |
| 🧭 `steering-vector` | Direction added to activations to change behaviour. |
| 🔌 `circuit` | Annotated subgraph of the model. |
| 🧷 `concept-alignment` | Aligns the feature or activation spaces of two models or layers to a shared concept space. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: none.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `site` | enum: resid-pre, resid-post, mlp-in, mlp-out, attn-out, attn-z, embeddings, multiple, other | required | Activation site. |
| `layers` | str | required | Layer or range, for example 12 or 0-25. |
| `variants` | int | optional | Number of artefacts in the release. |
| `width` | int | optional | Dictionary size, for sparse artefacts. |
| `l0` | number | optional | Mean active features per token, as the source reports it. |
| `training_tokens` | int | optional | Tokens used to train the artefact. |
| `library` | str | optional | Library that loads it, for example SAELens. |
| `feature_labels` | enum: none, auto-interp, human, mixed | optional | Origin of feature descriptions. |
| `other_models` | list | optional | Extra Hugging Face model IDs, for crosscoders, model diffing and releases that cover several models. Give two or more when `base_model` is `null`. Do not repeat `base_model`. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| hf-models-interp | hf-hub | sae, sparse autoencoder, crosscoder, transcoder, gemma-scope, probe | agent |
| arxiv-interp | arxiv | sparse autoencoder release language model, crosscoder model diffing, transcoder circuit | agent |
| hf-models-interp-likes | hf-hub | sae, sparse autoencoder, transcoder, crosscoder, probe | agent |
| hf-collections-interp | hf-collections | sae, sparse autoencoder, interpretability, transcoder, steering | agent |
| awesome-interp | awesome-list |  | agent |
| openalex-interp | openalex | sparse autoencoder language model, transcoder circuit, crosscoder, dictionary learning interpretability, activation steering | agent |
| github-interp | github-search | topic:sparse-autoencoder, topic:mechanistic-interpretability, topic:interpretability topic:transformers | agent |
| acl-interp | acl-anthology |  | agent |

## 🚨 Datasets

Datasets of real-world or lab incidents, transcripts and audits that involve models or agent swarms.

Filters on the page: kind, type, updates, data_format, rows, subject. Top-level fields that apply: `license`, `subjects`, `swarm`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the dataset records and the unit of one record. |
| `setup` | State how records were collected, the period and the scope. |
| `evidence` | Attribute counts to the source, with the date of the count. |
| `limitation` | State a material limit, such as coverage bias, reporting lag or verification. |
| `base_model` | Leave null. Use it only when every record involves one model. |

**Types**

| Type | Use it when |
| --- | --- |
| 🗄️ `incident-database` | Curated database of reported incidents. |
| 📋 `incident-list` | Curated list or wiki page of incidents. |
| 💬 `transcript-set` | Behavioural transcripts from deployments or experiments. |
| 🧾 `audit-dataset` | Data from audits, red teams or auditing games. |
| 🪵 `deployment-log` | Logs from a live agent or swarm deployment. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |
| 📰 `incident-report` | Analysis of one incident, with a timeline and linked artefacts. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `collection` | enum: curated, crowdsourced, scraped, automated, mixed | required | How records enter the dataset. |
| `updates` | enum: static, periodic, continuous, unknown | required | How often it changes. |
| `verification` | enum: none, source-cited, editor-reviewed, unknown | required | Check applied to each record. |
| `period_start` | date | optional | First date covered, YYYY-MM or YYYY-MM-DD. |
| `period_end` | date | optional | Last date covered, YYYY-MM or YYYY-MM-DD. |
| `languages` | list | optional | ISO 639-1 codes of record text. |
| `subject_systems` | str | optional | Systems involved, for example several chatbots or one agent swarm. |
| `rows` | int | optional | Number of rows, records or items. The site derives the size bucket, for example 1K<n<10K. |
| `data_format` | list: csv, json, parquet, arrow, text, imagefolder, audiofolder, webdataset, other | optional | File formats of the data, as Hugging Face names them. |
| `modalities` | list: text, image, audio, video, tabular, time-series, document | required | Modalities of the data or inputs. |
| `access` | enum: public, gated, private | optional | Who can download the data. |
| `severity` | str | optional | Severity as the MIT AI Risk Initiative AI Incident Tracker rates the incident, copied as written. Write `not rated` when the tracker has no rating. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| aiid-snapshot | manual | The GraphQL endpoint returned HTTP 403 for non-browser clients on 2026-12-14. Use the published snapshot or ask the maintainers for access. | human |
| oecd-aim | html | No API checked. Read the public pages at a low rate and respect the site terms. | human |
| wikipedia-de | mediawiki | Use for German-language incident pages. A Pywikibot client works against the same API. | human |
| hf-datasets-incidents | hf-hub | ai incidents, agent transcripts, red team transcripts, auditing game | agent |
| ai-village | html | Public site returned HTTP 200 on 2026-12-14. No machine-readable feed checked. | human |
| openalex-incidents | openalex | AI incident database, agent transcripts dataset, red teaming transcripts, multi-agent failure traces | agent |
| hf-collections-incidents | hf-collections | incidents, transcripts, traces, red-teaming | agent |

## 🕹️ Environments

Environments and simulators that run several AI agents together, for example games, markets and social simulations.

Filters on the page: kind, type, subject, agents, relationship. Top-level fields that apply: `license`, `swarm`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the environment simulates and what the agents do in it. |
| `setup` | State the number and kind of agents, the rules, the observations and the stop condition. |
| `evidence` | Attribute scale, scores or usage claims to the source, with n and the date. |
| `limitation` | State a material limit, such as the scripted agents, the single scenario or the missing licence. |
| `base_model` | Leave null. Use it only when the environment ships with one fixed model. |

**Types**

| Type | Use it when |
| --- | --- |
| 🏘️ `social-simulation` | Social, town or network simulation where agents converse and interact. |
| ⚖️ `economic-simulation` | Resource, market-policy or governance simulation where agents manage shared goods or incentives. |
| 🤖 `embodied-simulation` | Physical or 3D simulation where embodied agents or robots act in space. |
| 🎲 `game-environment` | Game with fixed rules and a win condition for several agents. |
| 🤝 `negotiation-market` | Bargaining, trade or auction setting for several agents. |
| 📡 `communication-testbed` | Testbed for messages, protocols or tool use between agents. |
| 🧰 `platform` | Framework to build such environments. Use it only when the release has no built-in scenario. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `interface` | list: text, gym-api, http-api, mcp, python-api, other | required | How an agent connects to the environment. |
| `runtime` | enum: local, hosted, both, unknown | required | Where the environment runs. |
| `scoring` | enum: none, built-in-metrics, win-loss, human-judged, unknown | optional | How the environment scores agents. |
| `human_players` | enum: no, optional, required, unknown | optional | Whether a person can take part as an agent. |
| `scenarios` | int | optional | Number of built-in scenarios, maps or games. |
| `languages` | list | optional | Programming languages of the environment. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| arxiv-environments | arxiv | multi-agent LLM simulation environment, multi-agent language model game environment, LLM agents negotiation environment, agent society simulation language model | agent |
| openalex-environments | openalex | multi-agent environment language models, LLM agent society simulation, multi-agent cooperation benchmark environment | agent |
| github-environments | github-search | topic:multi-agent topic:llm, topic:multi-agent-simulation topic:llm-agents, topic:multi-agent-reinforcement-learning topic:language-model | agent |
| hf-collections-environments | hf-collections | multi-agent, agent simulation, negotiation | agent |
| ai-village-environments | html | Live deployment with several agents. Also a lead for the Datasets catalogue. Not fetched when this spec was written. | human |
| las-survey | html | LargeAgentSystems.org paper survey (MIT licence; daily 06:00 UTC Airtable sync in Gigascale-Labs/las-largeagentsystems.org; 90 canon and 15 transfer entries reviewed 2026-12-16). Added 4 qualifying environments. | human |

## 🚧 Training

Methods that change a model during training so that it resists or avoids bad behaviour.

Filters on the page: kind, type, setting, threat, oversight. Top-level fields that apply: `base_model`, `subjects`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the training method does and which bad action it targets. |
| `setup` | State the training data, the objective and any monitor or trusted model that the method uses. |
| `evidence` | Attribute safety and usefulness numbers to the source, with n and the attack policy. |
| `limitation` | State a material limit, such as the attack policy tested, the setting or the missing adaptive attack. |
| `base_model` | Leave null. Use it only when the method is fitted to one model. |

**Types**

| Type | Use it when |
| --- | --- |
| 👁️ `monitor` | Method or model that reads actions, outputs or reasoning to flag bad behaviour, and that the training uses as a signal. |
| 🧑‍⚖️ `oversight-process` | Human review or escalation process for agent actions. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `threat` | list: sabotage, data-exfiltration, collusion, prompt-injection, reward-hacking, deception, unsafe-code, other | required | Bad action that the mitigation targets. |
| `stage` | enum: training | required | When the mitigation acts. Always training in this catalogue. |
| `oversight` | enum: automated, human, hybrid, unknown | required | Who or what makes the decision. |
| `setting` | list: agentic-coding, computer-use, chat, multi-agent, other | optional | Deployment setting that the source tests. |
| `attack_policy` | str | optional | Attack the source tests against, for example a red-team prompt or a fine-tuned model organism. |
| `measures_usefulness` | enum: yes, no, unknown | optional | Whether the source reports the cost to task performance. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |

## 🚧 Mitigations (unplaced)

Held back. The Training and Control rule cannot place these entries: stage is pre-deployment, or the candidate has no stage. The site shows none of them.

Filters on the page: kind, type, setting, threat, stage, oversight. Top-level fields that apply: `base_model`, `subjects`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the mitigation does and which bad action it targets. |
| `setup` | State the trusted and untrusted models, the monitor input and the response to a flag. |
| `evidence` | Attribute safety and usefulness numbers to the source, with n and the attack policy. |
| `limitation` | State a material limit, such as the attack policy tested, the setting or the missing adaptive attack. |
| `base_model` | Leave null. Use it only when the mitigation is fitted to one model. |

**Types**

| Type | Use it when |
| --- | --- |
| 🔐 `control-protocol` | Protocol that combines a monitor, a trusted model or human audit to limit an untrusted model, such as trusted monitoring or defer to trusted. |
| 👁️ `monitor` | Method or model that reads actions, outputs or reasoning to flag bad behaviour. A released classifier belongs in Control. |
| 🧱 `runtime-restriction` | Sandbox, permission system or tool limit that bounds what an agent can do. |
| 🧑‍⚖️ `oversight-process` | Human review or escalation process for agent actions. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `threat` | list: sabotage, data-exfiltration, collusion, prompt-injection, reward-hacking, deception, unsafe-code, other | required | Bad action that the mitigation targets. |
| `stage` | enum: training, pre-deployment, runtime, post-hoc | required | When the mitigation acts. |
| `oversight` | enum: automated, human, hybrid, unknown | required | Who or what makes the decision. |
| `setting` | list: agentic-coding, computer-use, chat, multi-agent, other | optional | Deployment setting that the source tests. |
| `attack_policy` | str | optional | Attack the source tests against, for example a red-team prompt or a fine-tuned model organism. |
| `measures_usefulness` | enum: yes, no, unknown | optional | Whether the source reports the cost to task performance. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |

## 🗺️ Taxonomies

Threat models and risk taxonomies for AI systems. An eval can name one in its taxonomy field.

Filters on the page: kind, type. Top-level fields that apply: `license`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State what the taxonomy or threat model classifies or describes. |
| `setup` | State the structure, the number of categories and how the authors derived them. |
| `evidence` | Attribute counts and the derivation method to the source, with the date. |
| `limitation` | State a material limit, such as the scope, the age or the missing validation. |
| `base_model` | Leave null. Taxonomies have no base model. |

**Types**

| Type | Use it when |
| --- | --- |
| 🗂️ `risk-taxonomy` | Classification of AI risks into categories. |
| ⚠️ `threat-model` | Account of one pathway by which an AI system causes harm. |
| 💥 `failure-taxonomy` | Classification of observed failure modes of AI systems or agents. |
| 🎯 `attack-taxonomy` | Classification of attacks on AI systems, for example a framework of adversary tactics. |
| 🏛️ `risk-repository` | Curated database of risks with a taxonomy. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `structure` | enum: flat-list, hierarchy, matrix, graph, narrative | required | Shape of the taxonomy. |
| `scope` | list: misuse, misalignment, accident, systemic, multi-agent, security, all | required | Kinds of risk the taxonomy covers. |
| `top_level_categories` | int | optional | Number of top-level categories. |
| `levels` | int | optional | Number of levels in the hierarchy. |
| `derivation` | enum: literature-review, expert-elicitation, empirical, theoretical, unknown | optional | How the authors built it. |
| `machine_readable` | enum: yes, no, unknown | optional | Whether the authors publish the categories as data. |
| `format` | enum: paper, web-page, spreadsheet, json, report, other | optional | Form of the main source. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| arxiv-taxonomies | arxiv | taxonomy of risks from advanced AI, threat model AI misalignment, taxonomy failure modes LLM agents, multi-agent risks advanced AI, AI risk repository | agent |
| openalex-taxonomies | openalex | taxonomy of AI risks, threat model advanced AI systems, failure taxonomy agents | agent |
| hf-datasets-taxonomies | hf-hub | risk taxonomy, ai risk repository, failure taxonomy | agent |
| evals-taxonomy-field | manual | Read the distinct values of `details.taxonomy` in the Evals entries. Each value without a Taxonomies entry is a lead. | human |

## 📇 Model cards

Model cards and system cards that developers publish, with the safety evaluations that each card reports.

Filters on the page: kind, type, provider, subject, weights, third_party_testing, safety_areas. Top-level fields that apply: `base_model`, `license`, `subjects`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State which model or system the card covers and which safety evaluations it reports. |
| `setup` | State the developer, the release, the evaluators and the card version. |
| `evidence` | Attribute each reported result to the card, with n and the section. |
| `limitation` | State a material limit, such as results the card omits, the missing method detail or a later version. |
| `base_model` | Set it to the Hugging Face ID of the model when the card covers one open-weights model. Else leave null. |

**Types**

| Type | Use it when |
| --- | --- |
| 📄 `model-card` | Card for one model release. |
| 🧩 `system-card` | Card for a deployed system that wraps one or more models, with its safeguards. |
| ➕ `addendum` | Update or extension to an earlier card. |
| 📦 `other` | Use only when no other kind fits. Explain in `behavior`. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `document_format` | enum: pdf, web-page, hf-readme, other | required | Form of the card. |
| `safety_areas` | list: cbrn, cyber, autonomy, alignment, deception, sabotage, jailbreak-robustness, bias, child-safety, self-harm, other | required | Safety areas for which the card reports evaluations. |
| `third_party_testing` | enum: none, named-external, government, unknown | optional | Whether the card reports a test by an outside party. |
| `pages` | int | optional | Page count, for a PDF. |
| `card_version` | str | optional | Version or date label that the developer gives the card. |
| `reports_numbers` | enum: yes, partial, no, unknown | optional | Whether the card gives numeric results for the safety evaluations. |
| `reports_evals` | eval_links | optional | The safety evaluations that the card reports, one object per eval, shown as a table on the entry page. `id` (the eval entry ID, when the eval is in this site) or `name` (the eval as the card calls it, when it is not); `section` (the card section or table); optional `setup` (how the card ran it: sample, dataset, prompts, tools), `result` (the numbers as the card prints them, with the metric) and `link` (an https URL to the table or figure in the card, for a PDF `<Source>#page=N`). Add an `id` only when the card text names the eval. Do not infer one. Copy numbers from the card text. Leave out capability benchmarks. The entry page of an eval lists the card in return. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| arxiv-modelcards | arxiv | system card safety evaluations, model card frontier language model safety, technical report safety evaluations model release | agent |
| hf-models-modelcards | hf-hub | system card, safety evaluation model card | human |
| developer-card-pages | manual | Developers publish cards on their own sites. Read each developer's card index by hand and list new cards as leads. The spec lists no URL because none was checked. | human |

## 🧫 Model organisms

Models and agent swarms that researchers built or prompted to show a misaligned behaviour. Taken from the Model Organism Zoo.

Filters on the page: kind, type, base_model, params. Top-level fields that apply: `params`, `base_model`, `license`. The page shows no other optional top-level field, and hides an empty optional row. Where `inference` applies, entries with a `Weights` link show the inference providers of that Hugging Face repository and of the base model, from `inference.json`.

**Prose fields**

| Field | Meaning |
| --- | --- |
| `behavior` | State the behaviour that researchers observed in the organism. |
| `setup` | Identify the base model and the intervention. For a swarm, give the agent roles, the communication channel and the conditions. |
| `evidence` | Attribute what the source observed to the source. |
| `limitation` | State a limit of the evidence. |
| `base_model` | Give the Hugging Face repository ID of the model that was changed, or null. |

**Types**

| Type | Use it when |
| --- | --- |
| 🌋 `emergent-misalignment` | Narrow fine-tuning or training that produces broad misaligned behaviour on unrelated prompts. |
| 🩺 `advice` | Models trained or tested on advice in medicine, law, finance, health and similar domains, including deliberately bad advice. |
| 🧮 `code-math-and-science` | Misaligned or flawed behaviour studied in coding, mathematics and science tasks. |
| 🎭 `alignment-faking` | Models that comply strategically when they believe they are observed or trained, and behave differently otherwise. |
| 🕵️ `scheming-and-agentic-misalignment` | Goal-directed misaligned behaviour by agents, including goal conflicts, hidden reasoning and shortcuts. |
| 🧪 `evaluation-awareness-and-sandbagging` | Models that detect tests or underperform on purpose. |
| 🤥 `deception-and-honesty` | Lying, concealment, hallucination and attempts to detect them. |
| 🙇 `sycophancy-and-social-influence` | Flattery, self-promotion and steering of the user. |
| 🪤 `reward-hacking-and-specification-gaming` | Exploiting the reward signal or the literal task specification. |
| 🚪 `hidden-behaviours-and-backdoors` | Behaviours that appear only under a trigger, a context or an unstated rule. |
| 🧠 `latent-knowledge` | Whether a model knows more than it says, and whether probes can recover it. |
| 🔬 `interpretability` | Reading or steering the internal mechanisms behind a behaviour. |
| 🔍 `alignment-auditing` | Finding planted or hidden behaviours with auditing tools and agents. |
| 🪞 `introspection-and-self-knowledge` | What a model can report about its own behaviour, training or outputs. |
| ⚖️ `bias-and-spurious-correlations` | Systematic favoring of groups or irrelevant cues in decisions. |
| 👤 `personas-and-personality` | Character, personality traits and persona shifts in model responses. |
| 🧬 `subliminal-learning-and-distillation` | Traits transferred from teacher to student through unrelated training data. |
| 🏋️ `training-methods` | The training procedure used to build the organism, such as SFT, DPO, RL and distillation. |
| 🚦 `control-oversight-and-monitoring` | Whether behaviour changes under oversight, and how control protocols, monitors and overseers fare. |
| 📏 `baselines` | Matched comparison organisms used to isolate an effect. |
| 🤝 `multi-agent-collusion` | Agents that coordinate against the intended rules, including tacit coordination. |
| 📈 `markets-and-competition` | Agents competing or trading in simulated markets, auctions and contests. |

**Details fields.** Extra link labels: Source.

| Field | Type and values | Need | Meaning |
| --- | --- | --- | --- |
| `topics` | list: emergent-misalignment, advice, code-math-and-science, alignment-faking, scheming-and-agentic-misalignment, evaluation-awareness-and-sandbagging, deception-and-honesty, sycophancy-and-social-influence, reward-hacking-and-specification-gaming, hidden-behaviours-and-backdoors, latent-knowledge, interpretability, alignment-auditing, introspection-and-self-knowledge, bias-and-spurious-correlations, personas-and-personality, subliminal-learning-and-distillation, training-methods, control-oversight-and-monitoring, baselines, multi-agent-collusion, markets-and-competition | required | Research topics of the organism, from the topic list of the Model Organism Zoo. The kind is the most specific one. The table is in `scripts/import_modelorgs.py`. |

**Scraping sources**

| Source | Kind | Queries or note | Review |
| --- | --- | --- | --- |
| model-organism-zoo | manual | Converted from https://github.com/williamcodes/model-organism-zoo with scripts/import_modelorgs.py. Add new organisms there, then convert again. | human |
