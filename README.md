# WebFactory

English | [Español](README.es.md)

A reusable Agent Skill for building business websites through a documented workflow: brief, evidence-based research, original design and implementation, independent QA, and handoff.

## Project status

v1.0.0 is the initial public release.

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

Run these from a WebFactory checkout. Preflight only probes an allowlist and reads installed skill manifests; it does not install tools or make network requests.

```bash
python3 scripts/preflight.py
python3 scripts/quality_gate.py /path/to/project init
python3 scripts/quality_gate.py /path/to/project status
python3 scripts/quality_gate.py /path/to/project next
```

The initializer seeds `.webfactory/STATE.json`; use `init` to add only that file to an existing project without replacing anything. `quality_gate.py` records required evidence digests, detects edits, and resumes at the earliest incomplete/stale phase. Production-target completion additionally checks release blockers and a documentary approval note; the script never deploys and a human must verify the approver.

`python3 scripts/evaluate.py validate` checks three fictional briefs and six robustness fixtures. It does not run a model or score sites. See [`references/evaluation.md`](references/evaluation.md) for the paired benchmark protocol; comparative results require actual run logs and independent review evidence.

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
