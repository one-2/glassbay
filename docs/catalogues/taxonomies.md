# Threat models and taxonomies (`taxonomies`, GB 3)

## Scope

Threat models and risk taxonomies for AI systems. Examples: the MIT AI Risk Repository (Slattery et al., arXiv:2408.12622) and Hammond et al. 2025, "Multi-Agent Risks from Advanced AI" (arXiv:2502.14143). Evals point to an entry through `details.taxonomy`.

## Inclusion rule

An entry passes when all of these hold.

1. The source classifies AI risks, failure modes or attacks, or describes one pathway to harm in enough detail to name its steps.
2. The classes or steps are explicit: a list, a hierarchy, a matrix or a numbered narrative.
3. A public HTTPS link names the source, and a paper or a named organisation stands behind it (the GR 16 rule).

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A benchmark that uses a taxonomy | Evals. Set `details.taxonomy`. |
| A database of incident records | Datasets (`incidents`). A repository of risks with a taxonomy is kind `risk-repository` here. |
| A company safety policy or framework | Not catalogued. |
| A survey with no classification of its own | Not catalogued. |

## Entry

One entry is one taxonomy or one named threat model. Versions are one entry. Use `type` `Dataset` for a spreadsheet or database, and `Tool` for other sources. `base_model` is null. Put the number of top-level categories in `details.top_level_categories`.

Required `details`: `structure`, `scope`. Optional: `top_level_categories`, `levels`, `derivation`, `machine_readable`, `format`. Kinds: `risk-taxonomy`, `threat-model`, `failure-taxonomy`, `attack-taxonomy`, `risk-repository`, `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

## Link from Evals

`details.taxonomy` in Evals is a free string today. This spec does not change it. The pipeline agent for this catalogue decides whether to add a check that the string matches an entry `name` or `id`, and edits `scripts/entries.py` for it. That is the only shared validator change allowed in this issue.

## Sources

| Source | Kind | Review |
| --- | --- | --- |
| arxiv-taxonomies | arxiv | agent |
| openalex-taxonomies | openalex | agent |
| hf-datasets-taxonomies | hf-hub | agent |
| evals-taxonomy-field | manual | human |

## Gate questions

| Reason | Reject when |
| --- | --- |
| `no-classes` | The source gives no explicit classes or steps. |
| `policy-document` | The lead is a policy, standard or company framework. |
| `survey-only` | The lead surveys others and adds no classification. |
| `single-incident` | The lead is one incident. Consider Datasets. |
| `not-credible` | No paper and no named organisation. |

## Seed leads

These URLs returned HTTP 200 on 2026-12-16 (n = 4, one request each). I did not read the pages beyond the arXiv IDs that docs/schema-1.1-decisions.md already records.

- https://arxiv.org/abs/2502.14143
- https://arxiv.org/abs/2408.12622
- https://airisk.mit.edu/
- https://atlas.mitre.org/ (attack taxonomy. I did not check its licence.)

## Open items

- Whether OWASP-style lists and MITRE ATLAS count. The rule above lets them in as kind `attack-taxonomy`. A maintainer should confirm.
- Whether Evals `details.taxonomy` becomes a link. See above.
