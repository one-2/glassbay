# Environments (`environments`, GB 1)

## Scope

Environments and simulators that run several AI agents together. Examples: social simulations, market and negotiation settings, multi-agent games, and testbeds for agent-to-agent messages. Use the existing optional `swarm` field for the number, composition and objectives of the agents.

## Inclusion rule

An entry passes when all of these hold.

1. The release is an environment: code, a hosted service or a specification that other people can run or join.
2. At least two AI agents act in it at the same time, and they affect each other.
3. A public HTTPS link names the release, and a paper or a named organisation stands behind it (the GR 16 rule).

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A benchmark with a score table and a fixed item set | Evals. Link to the environment from `details.harness` if one exists. |
| A dataset of transcripts from a run | Datasets (`incidents`). |
| A single-agent environment | Not catalogued. |
| A framework with no built-in scenario | Allowed as kind `platform`. Prefer the environments built on it. |

## Entry

One entry is one release or one named environment. Versions and scenario packs are one entry. Use `type` `Swarm` when the entry has a `swarm` field. Else use `Tool`.

Required `details`: `interface`, `runtime`. Optional: `scoring`, `human_players`, `scenarios`, `languages`. Kinds: `social-simulation`, `economic-simulation`, `embodied-simulation`, `game-environment`, `negotiation-market`, `communication-testbed`, `platform`, `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

## Sources

| Source | Kind | Review |
| --- | --- | --- |
| arxiv-environments | arxiv | agent |
| openalex-environments | openalex | agent |
| github-environments | github-search | agent |
| hf-collections-environments | hf-collections | agent |
| ai-village-environments | html | human |

## Gate questions

| Reason | Reject when |
| --- | --- |
| `single-agent` | Only one AI agent acts. |
| `no-release` | No code, service or specification is public. |
| `benchmark-only` | The lead is a score table with no runnable environment. Consider Evals. |
| `scripted-agents` | Every agent follows a script and none is a model. |
| `not-credible` | No paper and no named organisation. |

## Seed leads

These URLs returned HTTP 200 on 2026-12-16 (n = 4, one request each). I did not read the pages. I chose them from memory. The gate must still judge them.

- https://github.com/google-deepmind/concordia
- https://github.com/sotopia-lab/sotopia
- https://github.com/google-deepmind/meltingpot
- https://theaidigest.org/village (already in Datasets as `ai-village`; a new entry here needs a different `id`)

## Open items

- The overlap with Evals: where does a benchmark end and an environment begin? The rule above is a proposal.
- Whether to list the same system twice, once here and once in Datasets, when it has both a runnable environment and a transcript release. I propose yes, with a link each way.
