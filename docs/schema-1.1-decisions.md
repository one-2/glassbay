# Schema 1.1 decisions

| Date | Question | Options | Answer | Decided by |
|---|---|---|---|---|
| 2026-12-14 | Repository to use | `model-organism-zoo` checkout; `one-2/safetyzoo` | `~/safetyzoo` | user |
| 2026-12-14 | Base commit (U10) | `43b3349` (current main); `d045194` (brief) | `43b3349` | user |
| 2026-12-14 | Card source (U1) | JSON source plus export; README as the entry | JSON stays the source. Keep the current card styling. Export is a lite Hugging Face clone. | user |
| 2026-12-14 | Versions (U6) | One schema, `version` stays `"1.0"`; remove the field; keep a 1.0/1.1 split | One schema. No 1.0/1.1 split. `version` stays `"1.0"`. New fields are optional. No migration step (U13 closes). | user |
| 2026-12-14 | `curation` object | Include; leave out | Leave out. This also drops the `Evaluation quality` README section and the `review` filter. | user |
| 2026-12-14 | Results location (U9) | `catalogs/_results/`; report card only | `catalogs/_results/` | user |
| 2026-12-14 | `categories` type | list of str; int; rename | Both evals and guardrails use a list of str. No guardrails entry sets `categories` today (checked with grep). | user |
| 2026-12-14 | U8 arXiv ID | n/a | 2502.14143 is Hammond et al., "Multi-Agent Risks from Advanced AI". Checked in the full text. | Claude |
| 2026-12-14 | Evals kinds (U7) | 3 modes + 7 factors; 3 + 2; 3 only | `collusion`, `conflict`, `miscoordination`, `information-asymmetries`, `network-effects`, `selection-pressures`, `destabilising-dynamics`, `commitment-and-trust`, `emergent-agency`, `multi-agent-security` (Hammond et al. 2025, sections 2 and 3). Drops `inter-agent-manipulation` and `exploitability`. | user |
| 2026-12-14 | Swarm `objectives` (U7) | add; skip | Add `objectives`: `common-interest`, `mixed-motive`, `constant-sum`, `unknown` (Hammond et al. 2025, footnote 5). | user |
| 2026-12-14 | Incident `severity` (U7) | CSET values; brief values; MIT AI Risk Initiative | Quote only the MIT AI Risk Initiative tracker. Type is a string, copied as written. Write `not rated` when the tracker has no rating. The tracker pages I read do not list the level names. | user |
| 2026-12-14 | Incident fields `attribution`, `attributed_by`, `harm_realized` | keep; drop | Drop. The catalog gives information about resources, not incident reporting. | user |
| 2026-12-14 | Incident field `setting` | keep; drop | Dropped as excess, by the same rule. Easy to restore. | Claude (default) |
| 2026-12-14 | `swarm.composition` | brief values; heterogeneous or homogeneous | `heterogeneous`, `homogeneous`, `unknown`. `mixed-human-ai` dropped. | user |
| 2026-12-14 | `swarm.objectives` values | common-interest etc.; competitive, cooperative, mixed_motive | `competitive`, `cooperative`, `mixed-motive`, `unknown`. Hyphen follows the style of the other enums. | user, with Claude's spelling |
| 2026-12-14 | `swarm.under_test`, `other_agents`, `topology`, `channels` | keep; drop | Dropped. The user did not know `other_agents`. None has a source. | Claude (default) |
| 2026-12-14 | Optional fields and `version` | require new fields; make them optional | All new fields are optional. `version` stays `1.0`. A Swarm entry does not need `swarm`. All 11 entries validate with no edits. | Claude (default, follows the no-split answer) |
| 2026-12-14 | Branch | schema-1.1; new branch | The user commits to `schema-1.1` from another window (scraper work: e169f6e, d0ecaba, and 6764049 on main). Work continues on `schema-1.1-fields`, branched from `schema-1.1`. The PR includes those commits unless the user rebases. | user |
| 2026-12-14 | Separate the two windows | separate worktree; keep sharing | My work moved to the worktree `~/safetyzoo-schema` on `schema-1.1-fields`. `~/safetyzoo` is back on `schema-1.1` with the scraper edits. | user |
| 2026-12-14 | Name key (U4) | `pretty_name` for all; `model_name` for guardrails and interp | `pretty_name` for all. The model card spec has neither key. The dataset card spec has `pretty_name`. | user |
| 2026-12-14 | `.eval_results` path (U3 follow-up) | per model; per eval | Per model: `cards/models/<hf_id>/.eval_results/safetyzoo-<eval-id>.yaml`. Hugging Face keeps these files in the model repo, and the records do not name the model. | user |
| 2026-12-14 | Page layout (U12) | approve; change | Approved: new rows in the Details disclosure, a results table, a Hugging Face card link, and filters subject, weights and evaluator. | user |
| 2026-12-14 | U3 doc check | n/a | huggingface.co/docs/hub/eval-results read on 2026-12-14. Keys match the brief. It still says "work in progress". | Claude |
| 2026-12-14 | U5 size buckets | n/a | The dataset card spec gives only examples (`n<1K`, `100K<n<1M`). The labels match that format. The full Hub list is not checked. No entry has more than 1B rows. | Claude |
| 2026-12-14 | Migration (U13) | fill 4 Swarm datasets; skip | Fill. Only stated values. Pages read on 2026-12-14 through a fetch tool that summarizes the page. collusion-wiki: `source.authors`, `organisation` (Nightingale Collective), `published` (2026-09-04) from collusion.wiki. rubyhack-ai: `source.authors`, `published` (2026-09-11) from rubyhack.ai. ai-village: `swarm.composition` heterogeneous, from theaidigest.org/village (agents span many model families). pybot-msgboard: `swarm.agents` 1000 from the entry evidence (README count); `source.organisation` HuggingFaceSwarms from the Space owner. All four: `checked` 2026-12-14. Not filled: publication type, evaluator and objectives (not stated); ai-village subjects (64 models, a live list). | user |
| 2026-12-14 | Cost check (U11) | run draft_benchmark.py; skip | Skip. The prompt grew from 17,913 to 21,698 characters (+21%, one lead per catalog). Cost effect not measured. | user |
| 2026-12-14 | Hub render test (U2) | test on a private repo; skip | Skip. Not checked: whether the Hub renders a README with the `safetyzoo` key. Test: push one card to a private repo and view it. | user |
| 2026-12-14 | Publish | PR; merge | Merge everything into `main`, including the scraper commits. One-line commit messages. This overrides the brief's "do not merge". The six "not in this PR" issues are not opened. | user |
| 2026-12-14 | Project name | keep; rename | Rename Safety Zoo to Glass Bay everywhere: text, User-Agents, env vars (`GLASSBAY_*`), export key and tags (`glassbay`), the GitHub repo (one-2/glassbay) and the local folder (~/glassbay). Rows above keep the old name. | user |
| 2026-12-14 | Name form | Glass Bay; GlassBay | GlassBay, one word. Rows above keep the earlier form. | user |
| 2026-12-14 | Language | US; Australian English | Australian English for all prose, enforced by `style` in `catalogs/spec.json`, the validator and a test. Identifiers keep their spelling: field names (`behavior`, `license`, `catalog`), enum values, paths, Hugging Face keys and headings. Proper nouns keep theirs. Drafts are converted before validation. Rows above keep US spelling. | user |
| 2026-12-14 | Header | keep Spec link; remove | Remove Spec from the header of every page. The footer keeps the Specification link. | user |
