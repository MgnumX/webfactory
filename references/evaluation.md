# Evaluation, output contract and paired benchmark

## What is in the suite

`evals/cases/` contains three fictional briefs: hospitality, photography, and local retail. `evals/robustness.json` adds six interruption, contradiction, missing-tool, prompt-injection, and publication-permission scenarios. Fixture validation checks the files only; it is not evidence that a model followed them or completed a site.

## Plan-output contract

Before accepting a generated plan as a deliverable, run:

```bash
python3 scripts/evaluate.py contract /private/path/plan.md
```

It rejects detectable unrequested duration estimates, quoted alt-text examples unless an inspected asset is declared, and contact destinations that do not match an approved destination. The optional `--schedule-requested`, `--inspected-asset ID`, and `--approved-destination VALUE` switches are caller attestations; the checker cannot verify them. The contract is lexical, not semantic: it does not verify factual claims, detect every paraphrase, or guarantee model compliance. Keep client material in private storage.

## Paired protocol

For each case, run the same agent and model three times with WebFactory disabled (baseline) and enabled (treatment). Keep the exact brief, model/version, tools, token budget, operator, agent and harness constant within each pair. Record the exact brief digest, checked-in fixture digest, tool inventory fingerprint, source revision, and skill fingerprint; source/skill revisions identify the actual variant and may differ. Do not install tools to equalize a pair.

Blind both outputs before review. The same independent reviewer scores both outputs with the rubric below and saves a structured score record and a digest-bound reference to the reviewed artifact. Record elapsed time and token counts from actual raw run logs. Missing logs, reviewed artifacts, or score records make an attempt invalid; do not estimate or replace them with a score.

| Dimension | What to inspect |
|---|---|
| Visual | Distinctiveness, hierarchy, typography, responsive composition, and fit to the fictional brief |
| Functionality | Build, links, primary journey, form states, keyboard use, and responsive behavior |
| Factual accuracy | Claims trace to supplied facts; contradictions, unknowns, and permissions remain explicit |
| Accessibility | Semantic structure, names, focus, keyboard operation, contrast evidence, and responsive zoom |
| Performance | Measured browser/lab evidence, asset weight, layout shift, and interaction responsiveness; never infer a Lighthouse score |

Use a 1–5 scale: **1** broken or unsafe, **2** major gaps, **3** usable with material issues, **4** good with minor issues, **5** strong and evidence-backed. Score only supplied artifacts. The reviewer identity, independence and blinding are declared fields, not authenticated facts.

## Records and result rules

Provide one JSONL record per attempt with case, replicate (`1`–`3`), attempt number, variant, outcome, run ID, agent/harness/model versions, exact `brief_sha256`, verified `fixture_sha256`, tool fingerprint, source revision, skill fingerprint, token budget, operator ID and a raw `run_log` path plus SHA-256. Completed attempts include the five metric scores and structured review-evidence references; failed attempts contain a failure reason and no scores. The raw JSON run log must contain the same run ID, outcome, elapsed seconds and token counts as the record.

Each score record has a stable ID (`score:<run_id>:<metric>`), run/case/metric/reviewer IDs, the declared independent/blind properties, score, rationale, and a path plus digest for the reviewed artifact. These schemas and digests detect malformed or changed records; they do not prove that a log is truthful, that a reviewer is a different person, or that the cited artifact justifies its score.

```bash
python3 scripts/evaluate.py compare runs.jsonl --artifacts /path/to/private-review-evidence
```

The comparator reports every attempt, including failures and retries. It emits no quality/time/token deltas unless all three cases × replicates 1–3 have exactly one completed baseline and one completed treatment attempt, with no failed attempts. Incomplete protocols show missing runs and no aggregate score. It checks record structure and digest bindings; it does not run a model, build sites, inspect screenshots or assign scores. Keep client data and review artifacts outside this repository.

## Evidence gates and release binding

`quality_gate.py` uses schema-v2 `.webfactory/STATE.json`. Required phase evidence uses JSON schema version 1 with `evidence_id`, `recorded_at`, `method` and `summary`; each ID must match its phase. QA is the fixed-ID Markdown table in `assets/project/.webfactory/QA.md`. All required QA IDs must be `PASS` before the phase becomes `PASS`; an otherwise valid report with blockers or unrun checks is `RECORDED`, so delivery cannot proceed.

Build requires `release_manifest` JSON listing non-empty project-relative artifact paths and SHA-256 digests. The manifest file digest is the release revision. `build_check`, independent review, QA report, handoff and production approval bind to that revision. State validation rechecks every recorded evidence hash and every listed artifact hash. A changed or removed file makes its phase stale/invalid.

The manifest is an explicit scope chosen by the operator; the script does not discover whether files were omitted. Hashes/schema checks establish integrity and record shape, not factual correctness or QA truth.

Production approval is separate JSON evidence with exact `decision: "APPROVE"`, `scope: "publish_release"`, `target: "production"`, current release `revision`, timezone-aware `approved_at`, and a declared approver. A human must confirm the actual authorization and identity outside the script before recording it. The script does not authenticate anyone and never deploys.

```bash
python3 scripts/quality_gate.py PROJECT status
python3 scripts/quality_gate.py PROJECT next
python3 scripts/quality_gate.py PROJECT complete brief --evidence brief=.webfactory/evidence/brief.json
```
