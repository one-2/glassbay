# Control (`control`, GB 2, GB 345)

## Scope

Deployment-time controls: guardrails, classifiers, monitors, protocols and runtime limits that detect, block or limit bad actions by AI agents. Training-time mitigations are in Training (`catalogs/training/`). Examples: trusted monitoring, defer to trusted, chain-of-thought monitoring, sandboxes, permission systems and human approval flows.

## Rule: Training or Control (GB 345)

The rule reads one field, `details.stage`. It is a validator rule: the spec lists only these values for each catalogue.

| `details.stage` | Catalogue |
| --- | --- |
| `training` | Training (`catalogs/training/`) |
| `runtime`, `post-hoc` | Control (`catalogs/control/`) |
| `pre-deployment` | No catalogue. The rule cannot place it. The entry stays in the hidden `mitigations` catalogue until the owner decides. |

A guardrail or classifier has no `details.stage`. It is a deployment-time control, so it belongs to Control.
A candidate without `details.stage` is also unplaced. It stays in `catalogs/_candidates/mitigations/`.

## Inclusion rule

An entry passes when all of these hold.

1. The release describes a method, protocol or system that acts on an AI model's actions, outputs or reasoning to prevent or detect bad behaviour.
2. The source names the bad behaviour it targets (`details.threat`) and says when the mitigation acts (`details.stage`).
3. A public HTTPS link names the release, and a paper or a named organisation stands behind it (the GR 16 rule).

Out of scope, and where it goes:

| Item | Goes to |
| --- | --- |
| A released classifier or rule set that flags unsafe input or output | Control, with a classifier kind. |
| A test of a mitigation, with a score table | Evals, or per-model results under `catalogs/_results/`. |
| A method that changes training | Training. |
| Policy documents and company frameworks | Not catalogued. |

## Entry

One entry is one named method or protocol. A paper that compares five protocols gives five entries only when each has its own name. Use `type` `Tool` for software. Use `Guardrail` for a released guardrail.

A protocol, monitor, restriction or oversight process needs `threat`, `stage`, `oversight`. A guard needs `deployment`, `output`, `modalities`. See `required_for` in the spec. Kinds: the four mitigation kinds, the seven guard kinds and `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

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
| `classifier-only` | Never. A released classifier is a Control entry. |
| `training-only` | Send it to Training. |
| `no-method` | The lead is an opinion or a position with no method. |
| `not-credible` | No paper and no named organisation. |

## Seed leads

This URL returned HTTP 200 on 2026-12-16 (n = 1). I did not read the page. I chose it from memory.

- https://github.com/UKGovernmentBEIS/control-arena (a control-evaluation setting. It may be an Evals or Environments lead, not a mitigation.)

## Open items

- GB 345 merged Guardrails into Control, so the boundary is gone. The 5 `pre-deployment` entries and the 70 candidates without a stage are unplaced.
- The `threat` values are a first list. The pipeline agent should extend them after it reads 20 real leads.
