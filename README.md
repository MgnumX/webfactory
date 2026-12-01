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
Continue from the next action recorded in .webfactory/STATUS.md.
```

Modes are `lite`, `pro` (default), and `elite`. Actions include `plan`, `build`, `audit`, `resume`, and `full`. `full` ends at staging or a delivery report; production publishing always needs separate explicit approval.

## Tests

The project initializer and tests use Python 3.9+ and the standard library:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py'
```

GitHub Actions runs this command on pushes and pull requests to `main`.

## Documentation and contributions

- [`SKILL.md`](SKILL.md): workflow instructions
- [`references/`](references/): research, design, QA, and delivery guidance
- [`assets/project/`](assets/project/): non-destructive project templates
- [`CONTRIBUTING.md`](CONTRIBUTING.md): contribution guidelines
- [`PROVENANCE.md`](PROVENANCE.md): content and third-party reference audit
