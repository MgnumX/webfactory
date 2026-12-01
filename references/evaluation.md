# Evaluation and paired benchmark

## What is in the suite

`evals/cases/` contains three fictional briefs: hospitality, photography, and local retail. `evals/robustness.json` adds six interruption, contradiction, missing-tool, prompt-injection, and publication-permission scenarios. Fixtures validate workflow behavior; they are not real client sites or scored results.

## Paired protocol

For each case, run the same agent and model three times with WebFactory disabled (baseline) and enabled (treatment). Keep the brief, assets, model/version, tool availability, token budget, and operator fixed within each pair. Record the exact brief SHA-256 and a SHA-256 of the tool/version inventory. Do not install tools to equalize a pair. The comparison report marks the protocol incomplete unless it contains all three cases and three matched replicates per case.

Blind the outputs before review. The same independent reviewer scores both outputs with the rubric below and saves evidence for every score. Save elapsed time and token counts from actual run logs. Missing logs, screenshots, or reviewer evidence mean the run is incomplete; do not estimate or replace it with a score.

| Dimension | What to inspect |
|---|---|
| Visual | Distinctiveness, hierarchy, typography, responsive composition, and fit to the fictional brief |
| Functionality | Build, links, primary journey, form states, keyboard use, and responsive behavior |
| Factual accuracy | Claims trace to supplied facts; contradictions, unknowns, and permissions remain explicit |
| Accessibility | Semantic structure, names, focus, keyboard operation, contrast evidence, and responsive zoom |
| Performance | Measured browser/lab evidence, asset weight, layout shift, and interaction responsiveness; never infer a Lighthouse score |

Use a 1–5 scale: **1** broken or unsafe, **2** major gaps, **3** usable with material issues, **4** good with minor issues, **5** strong and evidence-backed. Score only the supplied evidence. Report per-case paired deltas and aggregate means; keep the small sample size and any unmeasured dimensions visible.

## Records and commands

`scripts/evaluate.py validate` validates the fictional fixture set only. For measured comparisons, provide JSON Lines with one record per case/replicate/variant and evidence paths relative to a separate artifact directory:

```bash
python3 scripts/evaluate.py compare runs.jsonl --artifacts /path/to/private-review-evidence
```

The comparator rejects missing pairs, changed run conditions, non-independent reviewers, absent evidence, and unmeasured time/token counts. It calculates deltas; it does not run a model, build websites, inspect screenshots, or assign scores. Keep client data and review artifacts outside this repository.

## Evidence gates and recovery

`quality_gate.py` stores phase state in `.webfactory/STATE.json`. Each phase needs its named evidence files; their SHA-256 digests are recorded. Editing or removing evidence makes that phase stale, and resume starts at the earliest incomplete/stale phase. Re-completing a phase resets later phases. The gate rejects evidence paths outside the project or through symlinks.

The QA gate checks that the required checklist rows and statuses are recorded. A production-target handoff additionally requires the release-blocking QA rows to PASS, a PASS client-approval row, and an approval note naming production. This is a documentary guard, not identity verification or deployment authorization: a human must verify who approved what. The script never deploys.

```bash
python3 scripts/quality_gate.py PROJECT status
python3 scripts/quality_gate.py PROJECT next
python3 scripts/quality_gate.py PROJECT complete brief --evidence brief=.webfactory/evidence/brief.md
```
