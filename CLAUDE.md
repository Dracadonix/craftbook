# Craftbook

Responsive, multi-user Django website for discovering, learning, organizing and tracking creative hobbies (fiber arts, cooking/baking, building/making, models/LEGO, other crafts). The owner is learning software development: explain decisions in plain English and build incrementally.

## Hard rules
- No AI/LLM APIs or AI-dependent features inside Craftbook.
- Never spend money, create paid accounts, deploy publicly, or add recurring services without explicit approval.
- Never invent projects, creators, instructions or source links.
- Never claim a feature works unless it is implemented and tested. Report exactly what was and wasn't tested.
- Ask before deleting important data, irreversible changes, or changing product direction.

## Stack
Python + Django, Django templates, plain CSS, lightweight vanilla JS. SQLite locally, PostgreSQL in production. Secrets via environment variables (`.env`, never committed). Django's test runner. Free/open-source libraries only.

## Layout (Django apps)
Built so far (Phase 1): `config` (settings split into `base`, `local`, `test`, `production`) · `core` (base layout, design system, home, style guide) · `accounts` (custom User, Profile, UserHobby) · `catalog` (Category, Hobby + seed migration).

Planned: `catalog` also gets Project, Material, Tool, Technique, Tag, Creator, ContentReport · `scraper` Source, ImportRun, ImportedItem, ImportError, parsers · `workspace` SavedProject, ChecklistItem, Milestone, ProgressPhoto · `shelves` (user-facing name "Collections"; `collections` clashes with Python's standard library) Collection, CollectionItem · `library` ReferenceEntry, ReferenceSection.

Templates live in `templates/`, CSS/JS in `static/`. The full plan: https://claude.ai/artifact/UTG6SdAFMmnYuK1Q4ztjPx

## Guidance levels
Per hobby, users store experience duration and guidance level (Young Punk / Spry Tree / Professional Grandma) separately. Experience never sets guidance. Guidance only changes presentation: content is tagged blocks shown/collapsed by fixed rules. Core steps and safety are always shown at every level.

## Privacy and security
- Look up private records by id AND `user=request.user`; return 404 otherwise. Never trust a browser-supplied user id.
- Everything private by default; collections public only when the owner opts in.
- CSRF on all forms, Django password hashing, validated image uploads with size limits, photos served through ownership-checking views.
- Every ownership rule gets a test that tries access as a second user.

## Scraper rules
- Runs only as a management command / background job, never inside a web request.
- Only approved, enabled Sources; discover only from each source's configured listing pages/sitemaps. Not a general crawler.
- Respect robots.txt and site terms. Never bypass logins, paywalls, CAPTCHAs or anti-bot measures; stop the run if blocked.
- Per-source delay and request limits; conditional requests to skip unchanged pages.
- JSON-LD/Schema.org first, then source-specific parser classes (one per site, registered by key).
- Store metadata + attribution + link only. No full instructions, recipes, patterns, PDFs or images unless authorized.
- Canonicalize URLs, detect duplicates, log errors per run.
- Every item enters the review queue as pending; nothing is published without admin approval.
- Tests use saved HTML fixtures, never live sites.

## Design
Mobile-first, warm "personal library" look, restrained colors, readable line lengths on desktop. Semantic HTML, keyboard navigation, visible focus, labeled controls, good contrast, alt text, no hover-only actions.

## Working practice
Build phases in order (1 Foundation, 2 Accounts, 3 Catalog + scraper, 4 Workspace, 5 Collections + library, 6 Polish, 7 Deployment prep). Run tests after each phase. Give run commands and manual test steps. Keep this file and README current.

## Commands
- Install: `python -m venv .venv`, activate it, `pip install -r requirements.txt`
- Database: `python manage.py migrate`
- Run: `python manage.py runserver` → http://127.0.0.1:8000 (style guide at `/style-guide/`)
- Tests: `python manage.py test` (uses `config.settings.test` automatically)
- Admin user: `python manage.py createsuperuser`
- Production check: `python manage.py check --deploy --settings=config.settings.production`
