# WebFactory

English | [Español](README.es.md)

A reusable Agent Skill for building business websites through a documented workflow: brief, evidence-based research, original design and implementation, independent QA, and handoff.

## Project status

v1.1.0 hardens evidence-backed QA and evaluation gates. Its paired site benchmark is still pending (0/9 pairs); no comparative superiority is claimed.

## License

[MIT](LICENSE) covers original WebFactory content; see the [provenance audit](PROVENANCE.md).

## Why WebFactory

Compared with ad hoc prompts, WebFactory records sources and assumptions, separates design, implementation, and critique, and requires approval before production publishing. Use it for a repeatable process across client projects. It is an orchestration skill—not a website framework, starter, or autonomous deployment service. It uses the tools available to your agent; optional third-party tools are not bundled or installed.

## Install

Requires Node.js 22.20+ for the [Skills CLI](https://github.com/vercel-labs/skills). The CLI detects compatible agents and lets you select the skill and install scope:

```bash
# Install in the current project
npx skills add MgnumX/webfactory --skill webfactory

# Or install for your user account
npx skills add MgnumX/webfactory --skill webfactory --global
```

Without the CLI, clone the repository into the skills directory configured for your agent. For agents that read `~/.agents/skills`:

```bash
git clone https://github.com/MgnumX/webfactory.git ~/.agents/skills/webfactory
```

## Use

Invoke WebFactory using your agent's skill syntax, then adapt an example:

**Build a small business landing page**

```text
Client: Example Café
City: Madrid
Sector: Café
Goal: Table reservations
Mode: lite
Action: full
```

**Audit an existing website without redesigning it**

```text
Client: Example Café
Website: https://example.com
Mode: pro
Action: audit
Keep the current design; report findings and priorities only.
```

**Resume existing work**

```text
Mode: pro
Action: resume
Continue from the earliest incomplete or stale phase in .webfactory/STATE.json.
```

Modes are `lite`, `pro` (default), and `elite`. Actions include `plan`, `build`, `audit`, `resume`, and `full`. `full` ends at staging or a delivery report; production publishing always needs separate explicit approval.

## Preflight and evidence gates

Run these from a WebFactory checkout. Preflight probes an allowlist and reads user/project-local skill manifests, including the upstream `design-taste-frontend` and `reverse-engineer-anything` IDs where present. Manifest discovery does not imply an MCP/runtime connection; runtime capability is reported as not checked. It does not install tools or make network requests.

```bash
python3 scripts/preflight.py
python3 scripts/quality_gate.py /path/to/project init
python3 scripts/quality_gate.py /path/to/project status
python3 scripts/quality_gate.py /path/to/project next
```

The initializer seeds schema-v2 `.webfactory/STATE.json`; use `init` to add only that file to an existing project without replacing anything. Phase evidence is typed JSON with a stable evidence ID (the QA report is a fixed-ID table). The build records a SHA-256 manifest of release artifacts; build, QA and handoff bind to that revision. The QA phase stays `RECORDED` until every mandatory check ID is `PASS`.

Production requires a structured approval record for the current release revision. A human must verify the approval out of band before recording it; the script does not authenticate approver identity and never deploys. Hashes and schemas detect changes and malformed records, not false claims or incomplete manifests.

Check generated plan text before accepting it as a deliverable:

```bash
python3 scripts/evaluate.py contract /private/path/plan.md
```

Optional `--schedule-requested`, `--inspected-asset ID`, and `--approved-destination VALUE` flags are caller attestations, not verified facts. The contract checker catches listed lexical patterns; it is not a semantic or factual review.

`python3 scripts/evaluate.py validate` checks three fictional briefs and six robustness fixtures. It does not run a model or score sites. The comparator requires digested raw logs and structured score evidence; it emits deltas only after all 18 planned runs complete with no failed attempts. Reviewer independence/blinding are declared, not authenticated. See [`references/evaluation.md`](references/evaluation.md) for the protocol and limitations.

## Tests

The project initializer and tests use Python 3.9+ and the standard library:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/evaluate.py validate
```

GitHub Actions runs both checks on pushes and pull requests to `main`.

## Documentation and contributions

- [`SKILL.md`](SKILL.md): workflow instructions
- [`references/`](references/): research, design, QA, and delivery guidance
- [`references/playbooks/`](references/playbooks/): hospitality, photography, and local retail
- [`evals/`](evals/): fictional evaluation and robustness fixtures
- [`assets/project/`](assets/project/): non-destructive project templates
- [`CONTRIBUTING.md`](CONTRIBUTING.md): contribution guidelines
- [`PROVENANCE.md`](PROVENANCE.md): content and third-party reference audit
