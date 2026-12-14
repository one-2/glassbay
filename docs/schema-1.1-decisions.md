# Schema 1.1 decisions

| Date | Question | Options | Answer | Decided by |
|---|---|---|---|---|
| 2026-12-14 | Repository to use | `model-organism-zoo` checkout; `one-2/safetyzoo` | `~/safetyzoo` | user |
| 2026-12-14 | Base commit (U10) | `43b3349` (current main); `d045194` (brief) | `43b3349` | user |
| 2026-12-14 | Card source (U1) | JSON source plus export; README as the entry | JSON stays the source. Keep the current card styling. Export is a lite Hugging Face clone. | user |
| 2026-12-14 | Versions (U6) | One schema, `version` stays `"1.0"`; remove the field; keep a 1.0/1.1 split | One schema. No 1.0/1.1 split. `version` stays `"1.0"`. New fields are optional. No migration step (U13 closes). | user |
| 2026-12-14 | `curation` object | Include; leave out | Leave out. This also drops the `Evaluation quality` README section and the `review` filter. | user |
| 2026-12-14 | Results location (U9) | `catalogs/_results/`; report card only | `catalogs/_results/` | user |
| 2026-12-14 | New enum values (U7) | Approve as written; edit | Open. The user sent a provenance list. See the next question. | open |
