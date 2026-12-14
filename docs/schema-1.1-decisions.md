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
| 2026-12-14 | Other new enums (U7) | see list sent to the user | Open. User asked for a list of what needs sources. | open |
| 2026-12-14 | Incident harm fields (U7) | CSET values; brief values; MIT AI Risk Initiative | Follow the MIT AI Risk Initiative tracker. Its severity level names are not on the pages I read. | open |
