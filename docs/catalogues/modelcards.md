# Model and system cards (`modelcards`, GB 4)

## Scope

Model cards and system cards that developers publish about their own releases. Each entry records the safety evaluations that the card reports. It uses the optional `subjects` and `source` fields. The catalogue key is `modelcards` and not `cards`, because the site already serves Hugging Face cards under `cards/`.

## Inclusion rule

An entry passes when all of these hold.

1. The developer of the model or system published the document.
2. The document reports at least one safety evaluation (any area in `details.safety_areas`).
3. A public HTTPS link opens the document without an account.

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A third-party report on a model | Evals results, or an Evals entry. |
| A card with no safety section | Not catalogued. |
| A GlassBay-made Hugging Face card | Not catalogued. These are exports of entries. |
| Numbers read from a card | `catalogs/_results/modelcards/<id>.json`, one record each, with `locator`, `n` and `spread` when the card gives them. |

## Entry

One entry is one document at one version. A later card for the same model is a new entry. Link them with `new_version`. Put each covered model in `subjects`. Put the developer in `source.organisation` and the release date in `source.published`. Use `source.evaluator` `developer`, because the developer ran the tests. Set `base_model` only when the card covers one open-weights model.

Required `details`: `document_format`, `safety_areas`. Optional: `third_party_testing`, `pages`, `card_version`, `reports_numbers`. Kinds: `model-card`, `system-card`, `addendum`, `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

## Sources

| Source | Kind | Review |
| --- | --- | --- |
| arxiv-modelcards | arxiv | agent |
| hf-models-modelcards | hf-hub | human |
| developer-card-pages | manual | human |

Developers publish most system cards on their own sites. The spec lists no developer URL, because I checked none. The pipeline agent builds the list of developer card indexes and records the check date for each. Only `review: agent` sources get a draft. Most leads here are `review: human`, so the pipeline mostly produces a list for a person.

## Gate questions

| Reason | Reject when |
| --- | --- |
| `not-developer` | Someone other than the developer wrote the document. |
| `no-safety-section` | The card reports no safety evaluation. |
| `login-required` | The document needs an account. |
| `duplicate-version` | An entry for the same card version exists. |

## Open items

- Which developers to cover first. The user decides, or the pipeline agent proposes a list from `subjects` already in the catalogue.
- Copyright. A card is a published document. Entries quote short excerpts and link to the source. A maintainer should confirm that this is enough.
