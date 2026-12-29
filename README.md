# Evaluation Systems & Web Data Quality — Harsha Bodas

Personal portfolio project (synthetic data only). I build evaluation systems that
decide whether a change is safe to ship — not just whether an aggregate score went up.

## What a reviewer should look at first
1. **Gate-policy comparison** (`src/evals/gates.py`) — aggregate vs item-level vs
   severity-weighted launch gates. Finding: a rules-to-LLM change that looked
   acceptable in aggregate regressed 19 of 90 hidden cases; the item-level gate
   blocked shipment. Aggregate scores hide high-severity regressions.
2. **Deterministic grader** (`src/evals/grade.py`) — decision accuracy, per-class
   precision/recall/F1, evidence precision/recall, hallucinated amounts/dates.
   Fixed across versions so comparisons are honest.
3. **Labeled synthetic dataset** (`src/evals/generate_cases.py`, `data/`) —
   180 development + 90 hidden cases, 5 typologies, inputs/labels separated,
   no label leakage. Sample included; generator reproduces the full set by seed.
4. **Web data quality** (`src/web_quality/`) — messy-HTML extraction (script/nav/
   boilerplate stripping), fingerprint deduplication, quality metrics
   (empty/duplicate/boilerplate rates) with tests.

## Results summary
- Rules baseline: 80.0% on 180 dev and 90 hidden cases.
- Prompt A to B: 70.2% to 78.3% dev; item-level gate still blocked (23 regressed
  `request_edd` cases dev).
- Hidden validation replicated gate decisions; rules-to-LLM aggregate flipped to
  ship (-0.2pp) while item-level gating blocked (19 regressed cases).
- Full notes: `docs/results.md`, preregistration: `docs/PREREGISTRATION.md`.

## Run
```bash
python -m unittest discover -s tests -v
python src/evals/generate_cases.py --seed 42 --per-typology 12 --out /tmp/cases
```

## Honest limitations
Synthetic, templated, single-domain data. This demonstrates evaluation design,
grading, and gate policy — it is not a compliance tool and claims no AML
operations, CAMS, or FINRA experience. No employer/client data or code.

## Background
Principal QA Engineer, 12+ years; Python/pytest, Playwright/TypeScript, SQL/ETL
validation, ISTQB CT-GenAI. Interests: LLM evaluation, dataset quality,
regression gates, RL environments, tool-use agents, sandboxed execution,
post-training evaluation, web scraping systems.
