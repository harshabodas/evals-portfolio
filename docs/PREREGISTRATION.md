# Pre-registration: release-gate policies for LLM upgrades

Frozen 2026-12-25, before any model runs. Deviations will be reported
as deviations, not silently absorbed.

## Question
When an LLM system is upgraded (model version or prompt version),
which release-gate policy ships safely: aggregate accuracy threshold,
severity-tiered, or item-level noise-aware?

## Systems under test (upgrade pairs)
1. Rules baseline -> prompt version A (single prompt, structured output)
2. Prompt version A -> prompt version B (revised SOP wording)
3. Model version 1 -> model version 2, same prompt (if API access allows)
Each system run 5 repeats per item at fixed temperature; all runs kept.

## Data
- Dev suite: 180 synthetic AML alert cases (seed 42, 5 typologies x 36,
  balanced 60/60/60 escalate/no_file/request_edd), labels separated.
- Hidden suite: 90 cases (seed 777), scored once at the end, never
  used for tuning prompts or thresholds.
- Synthetic only. No employer/client data. Templated generation is a
  stated limitation; parameter variation only.

## Policies (implemented in gates.py, thresholds frozen here)
- Aggregate: ship if mean accuracy drop <= 1pp.
- Severity: block if accuracy drop > 2pp or fresh critical escapes
  > 5% of suite; otherwise ship, routing fresh critical-escape items
  to human review.
- Item-level: item reliably regressed if error rate rises >= 0.5
  across repeats; block if drop > 2pp or regressed > 10% of suite;
  otherwise ship, routing regressed items to review.
Severity: escalate->no_file critical; escalate->request_edd and
no_file->escalate major; other errors minor.

## Outcomes per policy per upgrade
Decision (ship / ship_with_review / block), critical escapes let
through, review cost (items flagged), accuracy drop. Primary table:
policy x upgrade -> escapes, review cost, decision.

## Hypotheses
H1: Aggregate gate ships at least one upgrade that introduces fresh
    critical escapes.
H2: Severity and item-level gates reduce escapes to near zero at a
    review cost under 10% of the suite.
H3: Item-level gate flags fewer items than severity gate at equal
    escapes (noise filtering).
Null results are reportable: if policies do not differ, that is the
finding, with power stated.

## Analysis
Per-item error rates across repeats; bootstrap 95% CIs on accuracy
drop and escape counts (10k resamples over items). No threshold
tuning after seeing model results; sensitivity to thresholds shown
as a secondary analysis only.

## Threats to validity (stated in paper)
Synthetic templated cases; single task domain; severity weights are
judgement, not measured loss; model versions move fast; author is a
QA practitioner, not an AML operations specialist.

## Deviation log
- 2026-12-25: `temperature` is deprecated on claude-haiku-5-5 /
  claude-sonnet-5-5 (API returns 400). Repeats use default sampling;
  design intent (measure run-to-run noise) unchanged.
- 2026-12-25: max_tokens raised 512 -> 1024 after smoke-test truncation
  (thinking tokens count against the cap). No effect on scoring.
