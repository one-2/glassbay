# Training (`training`, GB 345)

## Scope

Training-time mitigations: methods that change a model during training so that it resists or avoids bad behaviour. Examples: circuit breakers, instruction hierarchy training and adversarial training. Deployment-time controls are in Control ([control.md](control.md)).

## Rule

An entry is in Training when `details.stage` is `training`. The spec allows no other value in this catalogue. The full rule, and the entries that it cannot place, are in [control.md](control.md).

## Entry

Required `details`: `threat`, `stage`, `oversight`. Optional: `setting`, `attack_policy`, `measures_usefulness`. Kinds: `monitor` (a monitor that the training uses as a signal), `oversight-process`, `other`. The exact values are in the section of this catalogue in [catalogs.md](../catalogs.md).

This catalogue has no automatic source. Add entries by hand or by a submission form.
