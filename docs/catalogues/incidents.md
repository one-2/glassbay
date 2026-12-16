# Datasets (`incidents`)

The catalogue key is `incidents`. The site page is `datasets.html` and the folder is `catalogs/incidents/`. The catalogue has 9 entries (counted 2026-12-16). The definitions are in `catalogs/spec.json`. The generated field tables are in [catalogs.md](../catalogs.md).

## Scope

Datasets of real-world or lab incidents, transcripts and audits that involve models or agent swarms. One entry is one dataset, database, list or incident report.

## Inclusion rule

An entry passes when all of these hold.

1. The item records incidents, behavioural transcripts, audit data or logs that involve a model or an agent system.
2. A public HTTPS link opens the item. The data itself may be gated. Set `details.access` to `gated` or `private` then.
3. The source is credible: a paper, or a named lab, company, university, government body or nonprofit (the GR 16 rule).

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A benchmark that scores a model | Evaluations. |
| A trained classifier or guard model | Guardrails. |
| A simulator or game that runs agents | Environments. |
| A taxonomy or risk list with no records | Taxonomies. |

## Entry

Kinds: `incident-database`, `incident-list`, `transcript-set`, `audit-dataset`, `deployment-log`, `incident-report`, `other`. Leave `base_model` null unless every record involves one model.

Required `details`: `collection`, `updates`, `verification`, `modalities`. Optional: `period_start`, `period_end`, `languages`, `subject_systems`, `rows`, `data_format`, `access`, `severity`. The exact values are in the Datasets section of [catalogs.md](../catalogs.md).

## Sources

| Source | Kind | Review |
| --- | --- | --- |
| aiid-snapshot | manual | human |
| oecd-aim | html | human |
| wikipedia-de | mediawiki | human |
| hf-datasets-incidents | hf-hub | agent |
| ai-village | html | human |
| openalex-incidents | openalex | agent |
| hf-collections-incidents | hf-collections | agent |

The AI Incident Database GraphQL endpoint returned HTTP 403 for non-browser clients on 2026-12-14. Only `review: agent` sources get a draft. A `review: human` lead goes to a person.

## Gate questions (proposal)

The spec holds no gate for this catalogue. These reasons are a proposal. I did not run them on any lead.

| Reason | Reject when |
| --- | --- |
| `no-model-involved` | No record involves a model or an agent system. |
| `not-a-dataset` | The item is a benchmark, a model or a simulator. |
| `no-public-link` | No public HTTPS page describes the item. |
| `duplicate` | An entry for the same item exists. |
