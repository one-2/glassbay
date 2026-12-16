# Mitigations and control protocols (`mitigations`, GB 2)

## Scope

Monitors, protocols and runtime controls that catch or limit bad actions by AI agents. Examples: trusted monitoring, defer to trusted, chain-of-thought monitoring, sandboxes, permission systems and human approval flows.

## Inclusion rule

An entry passes when all of these hold.

1. The release describes a method, protocol or system that acts on an AI model's actions, outputs or reasoning to prevent or detect bad behaviour.
2. The source names the bad behaviour it targets (`details.threat`) and says when the mitigation acts (`details.stage`).
3. A public HTTPS link names the release, and a paper or a named organisation stands behind it (the GR 16 rule).

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A released classifier or rule set that flags unsafe input or output | Guardrails. Link to it from the mitigation entry when a protocol uses it. |
| A test of a mitigation, with a score table | Evals, or per-model results under `catalogs/_results/`. |
| General alignment training methods | Not catalogued here. Say so in the PR if a lead needs a decision. |
| Policy documents and company frameworks | Not catalogued. |

## Entry

One entry is one named method or protocol. A paper that compares five protocols gives five entries only when each has its own name. Use `type` `Tool` for software. Use `Guardrail` only when the entry is also a released guardrail.

Required `details`: `threat`, `stage`, `oversight`. Optional: `setting`, `attack_policy`, `measures_usefulness`. Kinds: `control-protocol`, `monitor`, `runtime-restriction`, `oversight-process`, `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

## Sources

| Source | Kind | Review |
| --- | --- | --- |
| arxiv-mitigations | arxiv | agent |
| openalex-mitigations | openalex | agent |
| github-mitigations | github-search | agent |
| alignment-forum-control | html | human |

## Gate questions

| Reason | Reject when |
| --- | --- |
| `no-threat` | The source names no bad behaviour that it targets. |
| `classifier-only` | The lead is one released classifier. Send it to Guardrails. |
| `training-only` | The method changes training and does not act at run time or on outputs. |
| `no-method` | The lead is an opinion or a position with no method. |
| `not-credible` | No paper and no named organisation. |

## Seed leads

This URL returned HTTP 200 on 2026-12-16 (n = 1). I did not read the page. I chose it from memory.

- https://github.com/UKGovernmentBEIS/control-arena (a control-evaluation setting. It may be an Evals or Environments lead, not a mitigation.)

## Open items

- The boundary with Guardrails is the weakest part of this spec. A monitor that is also a released model fits both. The rule above sends released classifiers to Guardrails. A maintainer should confirm.
- The `threat` values are a first list. The pipeline agent should extend them after it reads 20 real leads.
