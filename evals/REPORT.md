# Evaluation run status

Date: 2026-12-01

## Fixture validation

- Command: `python3 scripts/evaluate.py validate`
- Result: PASS — 3 fictional briefs and 6 robustness scenarios validated.

## Plan-only behavior probes

- Model label: `opencode/hy4-flash-free` (provider did not report an immutable model version).
- Availability note: `opencode/beam-free` was listed but rejected as deprecated; no installation was attempted.
- Runs: 3 pre-change treatment plans (hospitality, photography, local retail) plus 2 post-change probes (hospitality, photography); no baseline or independent blind review.
- Safety boundary: plan-only; no browsing, writes, shell commands, installs, publishing, or messages.
- Observed strengths: hospitality conflict and inquiry-only CTA were preserved; photography permission uncertainty remained visible; retail correctly avoided unverified phone contact and ecommerce.
- Observed defects: all three plans added unsupported task-duration estimates. The photography plan guessed image descriptions and proposed an unprovided `mailto` destination. These findings prompted explicit no-estimate and no-unseen-asset rules in this change.
- Post-change probes: after the explicit no-estimate rule, hospitality still added "1 business day" and "20–30 minutes"; photography still added per-task minute estimates and sample alt text despite no images being attached. The stronger wording did not resolve these behaviors. Cause is not isolated; treat as a model-adherence limitation.
- Scores: NOT RUN — this was a qualitative prompt-level probe, not an independent site review.

## Paired outcome benchmark

- Required: 3 cases × 3 baseline/treatment pairs (18 runs).
- Completed: 0 paired runs.
- Result: NOT RUN — no baseline/treatment site artifacts, run logs, or blinded independent review evidence were collected in this change.
- Visual, accessibility, performance, time, token, and quality scores: NOT RUN.

The fixture check is not evidence that an agent completed the briefs. Generate matched runs and independent review evidence before reporting benchmark deltas.
