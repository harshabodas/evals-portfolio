# Results: Haiku 5.5, Prompt A -> B (2026-12-25)

180 dev cases x 5 repeats x 2 prompts = 1,800 calls, 0 errors.
Actual cost $0.68 total ($0.333 A + $0.344 B).

Accuracy: A 70.2% mean (71.7/70.6/70.6/68.9/69.4 per repeat),
B 78.3% mean (77.2/76.1/78.9/79.4/80.0). Drop (A-B) = -8.1pp,
95% bootstrap CI [-15.6pp, -0.4pp] (wide: item-level variance).

Gate policies (frozen thresholds):
- aggregate: ship, escapes 0, review 0
- severity: ship, escapes 0, review 0
- item_level: BLOCK, escapes 0, review 23 (regressed 23/180 = 12.8% > 10%)

What aggregate hides: B fixes sanctions screening (65.6% -> 95.6%),
structuring (33.3% -> 65.6%), escalate recall (239/300 -> 291/300)
and no_file (164/300 -> 292/300), but request_edd collapses
(229/300 -> 122/300; errors split 70 escalate / 108 no_file).
All 23 reliably-regressed items are request_edd cases
(12 income_inconsistency, 10 dormant_account, 1 rapid_movement);
38 items reliably improved. No critical escapes (escalate->no_file)
in either system: the model errs cautious, so the severity gate
never fires. Hypotheses: H1 not supported on this pair (no fresh
critical escapes to ship); item-level gate's block is a candidate
false block (upgrade is +8.1pp) OR a correct catch of a real
request_edd regression - that judgement is the paper's discussion.

# Results: model pair Haiku 4.5 -> 5.5, Prompt B fixed (2026-12-25)

900 calls (4.5), 0 errors, actual cost $1.55. Accuracy 55.0% -> 78.3%
(+23.3pp, bootstrap CI for drop [-31.3pp, -15.6pp]).
Gates: aggregate ship, severity ship, item_level ship_with_review
(12 regressed items routed to review, 11 structuring request_edd).

Haiku 4.5 over-applies Prompt B's exculpatory checks: no_file perfect
300/300 but escalate recall 69/300, with 60/300 critical escapes
(escalate -> no_file) - the only system producing critical escapes.
The model upgrade removes all of them; the 12 items it regresses on
are request_edd cases the weaker model happened to ask about.

# Results: rules baseline -> Haiku 5.5 Prompt B (2026-12-25)

Legacy-migration pair, computed from existing baseline predictions
(no API cost). Baseline 80.0% (deterministic, identical repeats,
written knowing the typologies - disclose) vs LLM 78.3%.
Gates: aggregate BLOCK (1.7pp drop > 1pp tolerance), severity ship,
item_level BLOCK (35 flagged). Only pair where aggregate blocks;
completes the decision matrix across the three pairs.

# Hidden-set validation (90 cases, seed 777, scored once 2026-12-26)

Baseline 80.0%, Prompt A 70.4%, Prompt B 79.8%, Haiku 4.5 B 54.4%.
Gate decisions replicate dev on prompt pair (ship/ship/block, 12
flagged) and model pair (ship/ship/ship-with-review, 7 flagged).
Rules pair: aggregate flips to ship (drop only 0.2pp on hidden vs
1.7pp dev), severity ship, item-level block (19 flagged).
