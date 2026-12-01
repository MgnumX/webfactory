---
name: verify
description: "Verify WebFactory preflight, project seeding, phase-gate recovery, and evaluation fixture CLI."
---
# Verify WebFactory CLI

From the repository root, run `python3 scripts/preflight.py` and `python3 scripts/evaluate.py validate`. Drive `python3 scripts/evaluate.py contract PLAN` with scratch files only: a bare `mailto:` mention should pass; an unapproved concrete email and an unrequested duration should fail.

For the phase gate, seed an isolated project under `/tmp/opencode` with `python3 scripts/init_project.py PROJECT`, inspect `quality_gate.py PROJECT status`, record a schema-v1 `brief` JSON evidence record with `complete brief --evidence brief=PATH`, then edit that file and confirm `next` reports `brief` as stale. Probe malformed `--evidence` input and confirm it fails without changing state.

Do not run a production target during verification; this CLI records evidence and never deploys.
