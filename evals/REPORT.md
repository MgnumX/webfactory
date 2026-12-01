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

## Final output-contract probes

- Runs: 2 constrained, plan-only probes after the contract changes — photography and hospitality. Both prompts explicitly prohibited duration estimates, including labels on the final next action.
- Photography: preserved portfolio-only approval without calling it a license; left alt text pending because no files were inspected; did not invent a contact destination.
- Hospitality: kept the 14-versus-12 room-count conflict unresolved; did not invent rates, breakfast, accessibility, availability, booking, or contact details.
- Contract CLI: both outputs passed `scripts/evaluate.py contract`. A prior photography draft containing `Next action (<2 min)` was rejected for an unrequested duration. That draft also exposed a false positive for a bare ``mailto:`` mention; the detector was corrected. Scratch CLI probes now accept the bare scheme mention and reject a concrete unapproved email and an unrequested duration.
- Interpretation: these are two prompt-constrained model probes, not proof of general adherence, factual verification, or independently scored site quality. No immutable model version, baseline, blinded review, or performance/quality score was available.

## Paired outcome benchmark

- Required: 3 cases × 3 baseline/treatment pairs (18 runs).
- Completed: 0 paired runs.
- Result: NOT RUN — no baseline/treatment site artifacts, run logs, or blinded independent review evidence were collected in this change.
- Visual, accessibility, performance, time, token, and quality scores: NOT RUN.

The fixture check is not evidence that an agent completed the briefs. Generate matched runs and independent review evidence before reporting benchmark deltas.
