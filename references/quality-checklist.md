# Independent QA and release gates

For every applicable check record PASS/FAIL/BLOCKED/NOT RUN/N/A, test date, command or method, environment, result, evidence location and remaining issue. PASS requires a date/environment, method and evidence in `.webfactory/QA.md`; NOT RUN, BLOCKED, FAIL and N/A need a reason and next action where applicable. N/A requires a reason. Never invent Lighthouse scores or claim WCAG conformance from automation alone.

## Release blockers

- Build succeeds using repository's documented commands and locked dependencies; no new runtime crashes, broken assets, console errors affecting use or exposed secrets.
- Critical path works end to end: CTA, navigation, contact, form validation, error/success states; sandbox or mock external sends unless approved. Confirm WhatsApp/call links against approved numbers. Verify meaningful fallback if third-party integration fails.
- Inspect actual rendered pages at representative widths (e.g. 360, 390, 768, 1024, 1440 px) with screenshots where possible. No clipped text, horizontal overflow, obscured focus, inaccessible controls, broken menus or unreadable overlays. Test keyboard navigation, visible focus, zoom/reflow and reduced motion.
- Run an independent accessibility scan (e.g. axe-core); fix critical and serious issues; manually inspect labels, accessible names, contrast, keyboard order, dialogs, image descriptions. Target WCAG 2.2 AA, but report the tested scope and residual risks.
- Verify page titles, canonical, status codes, link targets, robots, sitemap and relevant structured data. Check preview/production indexability separately. No accidental public exposure of research, drafts or private data.
- Verify material claims and content assets against CLIENT/SOURCES and approvals. No fabricated reviews, live placeholders, unlicensed assets, unsupported prices or unconfirmed primary contacts. Client approval is required before production.
- Review forms/privacy, data retention, third-party scripts, CSP and security headers as applicable. Never put secrets in browser code or commit files. No live payments or destructive changes without authorization.

## Performance and maintainability

Use Lighthouse mobile on a representative rendered page, preferably 3 runs under a documented configuration; use the median as a diagnostic. Aim for >=90 performance and investigate regressions, not a guarantee. Prefer low transfer size, explicit image dimensions, lazy loading below fold, optimized fonts and minimal JS. For field data when available, target p75 LCP <=2.5s, INP <=200ms, CLS <=0.1; distinguish real-user metrics from lab results. Document exceptions due to approved trade-offs. Run Playwright or equivalent smoke tests for critical journeys when possible; add repeatable regression tests for Pro/Elite. Lighthouse/axe/Playwright are complementary to Impeccable, not interchangeable.

## Gate decision

Block release on unverified essential claims, broken primary conversion, failed build, serious accessibility or security problems, missing legal/asset permissions, or unapproved launch. If an essential check cannot run, mark BLOCKED and provide manual verification steps; never call it release-ready. A local preview may still be delivered as a draft. Retest changed features after fixes and note any remaining warnings. Store screenshots/logs outside public content directories.
