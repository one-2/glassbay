# Model organisms (`modelorgs`)

## Scope

Models and agent swarms that researchers built or prompted to show a misaligned behaviour, so that others can study it. One entry is one organism, or one set of checkpoints that share a setup. The catalogue key is `modelorgs`.

## Source

The entries come from the cards of the [Model Organism Zoo](https://github.com/williamcodes/model-organism-zoo) (`cards/*.json`, card version 1.3). Each entry links its card in the `Source` link, pinned to the commit that was converted. The zoo shows no licence file. Check the terms with the maintainer before you reuse the text elsewhere.

`python3 scripts/import_modelorgs.py <zoo checkout> <commit>` converts the cards. It keeps every claim as the card states it. It does these changes only:

| Change | Rule |
| --- | --- |
| `type` | The zoo value `LLM` becomes `Model`. `Swarm` stays. |
| `added` | The date of the conversion. |
| Prose | US spellings in `behavior`, `setup`, `evidence` and `limitation` become Australian English. |
| `published` | The zoo field becomes `source.published`. |
| `links` | The card links stay. A `Source` link to the card is added. |
| `details.topics` | The topics of the card tags, from `topics.json` of the zoo, in its order. |
| `kind` | The most specific topic of the entry, by the table `SPECIFIC` in the script. |

Add or correct an organism in the zoo, then convert again. Do not edit an entry here by hand.
