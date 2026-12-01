# Design stack orchestration

Use the installed agent skills if available. Verify official upstream documentation and actual installed command names before invoking. Record versions or commit IDs and whether execution was actual, fallback or skipped. Do not auto-install or auto-update without approval; prefer pinned, reviewed versions in production workflows.

| Tool | Role | Official source |
|---|---|---|
| REA | Selective analysis of permitted reference behavior | https://github.com/morluto/rea |
| UI/UX Pro Max | Baseline design system and UX rationale | https://github.com/nextlevelbuilder/ui-ux-pro-max-skill |
| Taste | Original creative implementation | https://github.com/Leonxlnx/taste-skill |
| Impeccable | Context-aware critique, audit, adaptation and polish | https://github.com/pbakaus/impeccable |

## UI/UX Pro Max: define

Pass client brief, PRODUCT.md, brand constraints, audience and three-reference synthesis. Request a single documented system: fonts and fallbacks, color roles, spacing scale, grid, layout, responsive behavior, component states, accessibility and imagery. Store the decisions in root DESIGN.md. Do not accept an attractive system if it violates brand assets, readability or business objectives.

## Taste: build

Load `design-taste-frontend` if installed under that ID; verify available version. Provide DESIGN.md and PRODUCT.md. Use Taste for page composition, art direction and original implementation, not a competing palette or framework. Its internal starter, styles or generated tokens must be adapted to project constraints. Preserve existing architecture. Use only approved content and assets. Prefer semantic HTML, reusable components, compressed responsive images, reduced-motion behavior and progressive enhancement. Avoid generic card grids, excessive gradients, animation, unnecessary dependencies and invented dashboard graphics. Run available built-in checkers as supplemental QA.

## Impeccable: refine

Initialize product context early where supported; do not overwrite confirmed PRODUCT.md. Document/align DESIGN.md. After implementation, use critique then audit, fix highest-severity issues, adapt/harden/optimize as needed, polish targeted sections and re-run audit. If CLI and browser are available, run the detector on actual source and rendered staging URL. Confirm current syntax via `npx impeccable --help` only if installed locally or approved to download; do not use an unreviewed package from arbitrary URLs. A detector report does not certify accessibility, SEO or business outcomes.

## Fallback and conflict resolution

If a skill is unavailable, state the limitation and perform the corresponding manual work using the same outputs and tests. Never report execution of a tool not available. Order of authority: approved client requirements and factual evidence > security, privacy and accessibility > project constraints and conversion > canonical DESIGN.md > skill suggestions. Record deliberate exceptions. If updating DESIGN.md, state the reason and propagate it to components. Do not add conflicting styling systems.
