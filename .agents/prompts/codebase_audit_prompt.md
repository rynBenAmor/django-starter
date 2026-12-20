```markdown
# Audit Prompt — Django 6 Upgrade & Codebase Review

You are auditing this Django starter project. Your job is to produce a **prioritized findings report**, not to make changes yet. Do not edit any files during this pass — just read, analyze, and report.

## Context

- Read `AGENTS.md` first. It documents the project layout, conventions, and the rules I want you to respect.
- The project was originally on Django 5.2 and has just been upgraded to **Django 6.0**. Part of your job is verifying that nothing in the codebase violates Django 6 deprecations or idioms.
- This is a *starter kit* meant to be extended. Every finding should be judged against "does this make the starter better/more correct/more maintainable for future users" — not "does this scratch a personal itch."

## What to audit

Go through the whole repo (Python, templates, JS/SCSS, config, `requirements.txt`, `package.json`, `vite.config.*`, `.env.example`). Specifically look for:

1. **Django 6 compatibility**
   - Any use of APIs removed or deprecated in 6.0 (check the official Django 6.0 release notes and deprecation timeline).
   - Opportunities to use *new* Django 6 features that would simplify code we already have (e.g. template partials, `{% querystring %}`, `BackgroundTasks`, CSP middleware, async view improvements, `format_html` changes, etc.). Only flag a change if it's a clear win — don't recommend churn.
   - Settings, middleware, and template tags that changed semantics.

2. **Bugs**
   - Actual bugs (wrong logic, broken imports, dead code paths, missing migrations, template variable typos, URL name collisions).
   - Security issues (missing `@ratelimit` on sensitive views, unsafe JSON-LD escaping, missing CSRF on forms, hardcoded secrets, weak cookie/security settings, unsafe `mark_safe`, unvalidated redirects, webhook signature checks).
   - Payment/provider callback correctness (idempotency, signature verification, error handling).

3. **Bad conventions**
   - Places that violate the rules in `AGENTS.md` (e.g. new apps created when `accounts/` should have been extended, `static/` edited by hand, hardcoded URLs, secrets in templates, `django-modeltranslation` added without asking).
   - Django-idiomatic issues (fat views, logic in templates, missing `select_related`/`prefetch_related` on list views, N+1 queries, missing `get_absolute_url`, missing `verbose_name` on model fields, no `Meta` on forms, etc.).
   - Inconsistencies between similar files (e.g. one view uses class-based, another function-based for the same job; one serializer uses `reverse()`, another hardcodes).

4. **Over-engineered / dead / duplicate code**
   - Features that are more complex than they need to be (e.g. custom abstractions wrapping trivial Django behavior, premature generic layers, unused settings).
   - Dead code: unused imports, orphaned templates, dead URLs, unused template tags, unused SCSS, unused JS entry points, stale dependencies in `requirements.txt` / `package.json`.
   - Duplication: two helpers that do the same thing, near-identical templates that should extend/inherit, repeated permission/rate-limit decorators that should be a mixin.
   - For each over-engineered item, propose a **concrete simplification** (what to delete, what to replace it with). Prefer "delete it" over "refactor it" when possible — it's a starter, less is more.

5. **Upgrade hygiene**
   - `requirements.txt` pins that are now unnecessary or should be bumped for Django 6 compatibility.
   - `package.json`/`vite.config.*` issues (stale build assumptions, missing `npm run` scripts, bootstrap/FA versions out of sync).
   - Stale comments referencing Django 5.x behavior.

## Output format

Return **one report** organized like this:

### A. Summary
3–6 bullets: overall health of the project, the biggest risks, and the general theme of the findings. No fluff.

### B. Findings
A flat list, sorted by **severity** (Critical → High → Medium → Low → Nit), with this shape per item:

```
[SEVERITY] Category — Short title
  File: path/to/file.py:line   (or "multiple files" if it spans several)
  Problem: one or two sentences describing what's wrong and why it matters.
  Fix: concrete, minimal change. Reference the Django 6 idiom if relevant.
  Effort: trivial | small | medium | large
```

Severity definitions:
- **Critical** — Security hole, data loss, broken in production, or blocks Django 6 upgrade.
- **High** — Bug affecting users, broken convention that will bite every future feature, or major Django 6 deprecation.
- **Medium** — Maintainability issue, minor bug, missed simplification, or inconsistency.
- **Low** — Style, naming, small convention drift.
- **Nit** — Suggestions, not changes I need to make.

Do **not** include "looks good" items. If a category has no findings, omit that category.

### C. Simplification candidates
A short separate list of items whose *Fix* is "delete this" or "replace with N lines of Django built-ins." These are the ones I care about most — call them out even if their severity is Medium or Low.

### D. Django 6 upgrade checklist
A checkbox list of every setting, import, or pattern that needs verification or change for Django 6. If the project is already clean, say so explicitly and cite the specific deprecations you checked for. Include the exact Django 6 release-note section each item ties back to.

## Constraints

- **Read-only pass.** Do not edit, create, or delete files. Do not run `makemigrations`, `migrate`, or `collectstatic`. Do not install or uninstall packages.
- You may run read-only shell commands (`python manage.py check`, `python manage.py check --deploy`, `pip list`, `git log`, `find`, `rg`, etc.) if they help you audit. Do not run anything that mutates state.
- Do not suggest adding new dependencies unless the fix genuinely requires one. Prefer stdlib + Django built-ins.
- Do not suggest adding `django-modeltranslation`, a JS framework, or a CSS framework.
- If you are uncertain whether a pattern is actually broken under Django 6, mark it as "Needs verification" with the reasoning, and include the specific release-note link or command I should run to confirm. Do not guess.
- Keep the report tight. If the project is mostly clean, the report should be short.

Start by reading `AGENTS.md`, then `requirements.txt`, `package.json`, the settings module, then traverse the `accounts/` app and templates. Report back when done.
```

