# Craftbook

Free, ad-free, account-free website for discovering and tracking fiber arts, cooking/baking and electronics projects. Runs entirely on GitHub: a scraper on GitHub Actions saves project metadata into JSON files in this repo, and a static site on GitHub Pages reads them. The owner (Lime) is learning software development: explain decisions in plain English and build incrementally.

## Direction (changed 2026-12-10, approved by Lime)
- GitHub only: GitHub Actions + GitHub Pages. No server, no database, no accounts, no monetization.
- Scope (Lime, 2026-12-10): fiber arts and cooking/baking, plus Adafruit electronics guides (Lime chose to keep them). Other hobby areas were dropped.
- Fixitbook (Lime, 2026-12-10): a separate part of the site for car and motorcycle repair, `docs/fixitbook.html`. Same app.js, its own data file (`docs/data/fixitbook.json`, built from categories with `"section": "fixitbook"`) and its own saved list in localStorage. Always show safety notes and send people to the original guide. "Check my vehicle" (`#vehicle`, `docs/js/vehicle-check.js`, Lime said yes 2026-12-10): the visitor's browser asks NHTSA's documented recall API (api.nhtsa.gov products/recallsByVehicle; CORS allowed, no key) when they press the button; nothing is stored. Service bulletins/manufacturer communications have no documented API, so we link to `https://www.nhtsa.gov/vehicle/{year}/{MAKE}/{MODEL}`, which lists them (works for motorcycles too). UK: GOV.UK link. Paid manuals (Haynes, Chilton) are out.
- Collect as much *permitted* metadata as possible and keep it in reusable JSON (`data/`), so it can feed later features.
- Saved projects, notes, statuses and checklists live in the visitor's browser (localStorage). No cross-device sync; backup/restore is a JSON file download.
- The earlier Django foundation (Phase 1) was removed from main; it remains in git history at commit `ad7f32f`. Its categories (`data/categories.json`) and design system (`docs/css/craftbook.css`) were kept.

## Hard rules
- No AI/LLM APIs or AI-dependent features inside Craftbook.
- Never spend money, create paid accounts, or add recurring services without explicit approval. Free tiers only.
- Never invent projects, creators, instructions or source links.
- Never claim a feature works unless it is implemented and tested. Report exactly what was and wasn't tested.
- Ask before deleting important data, irreversible changes, or changing product direction.
- Claude merges its own PRs once tests pass (Lime doesn't want to merge).

## Layout
- `scraper/` Python package. `fetch.py` (polite HTTP: robots.txt, delays, request limits, conditional requests, stops when blocked) · `items.py` (entry shape, URL canonicalization, ids) · `jsonld.py` (Schema.org) · `classify.py` (hobby keyword rules) · `store.py` (data files, merge, duplicates) · `run.py` · `build.py` (writes `docs/data/catalog.json`) · `sources/` (one parser class per kind of site, registered by key).
- Sources: Adafruit Learning System (`adafruit_guides`, one JSON request), Wikibooks Cookbook (`mediawiki_category`), Project Gutenberg catalog CSV (`gutenberg_catalog`), Internet Archive search API (`internet_archive_search`; public domain only: year ≤1930, or a public-domain licence URL on a book from ≤1963; title/subjects must name a craft or cooking topic; no lending library), DROPS Design patterns (`drops_patterns`; their copyright note allows picture, materials, name and number only; DISABLED 2026-12-10 after their site answered 403). Openly licensed patterns and guides (added 2026-12-10): FreeSewing (`freesewing_designs`, MIT, one request for designs.json on raw.githubusercontent.com, links to freesewing.eu), Valhalla fiber + sewing patterns by Elena Grandi (`sphinx_searchindex`, CC BY-SA 4.0, one request for each site's searchindex.js; their robots.txt blocks AI bots only), Wikibooks cooking techniques and the crochet/machine knitting/sewing books (`mediawiki_category`, saved with `project_type: "guide"`). Checked and not usable for modern yarn patterns: Knitty (designer copyright, no listing permission), My Crochet Studio (AI-generated, terms forbid bots), wikiHow (couldn't verify terms). NHLBI Healthy Eating Recipes (`nhlbi_recipes`, US federal public domain, ~54 recipes with nutrition facts per serving stored in `nutrition`; feeds the site's Nutrition filter: high protein = 20 g+/serving, light = under 400 calories/serving; Lime chose real printed nutrition facts only, no estimates, 2026-12-11; MyPlate skipped because its robots.txt can't be read). Community suggestions (`github_issue_suggestions`): visitors use `.github/ISSUE_TEMPLATE/suggest-a-project.yml` (label `suggestion`); a reviewer adds `approved`, which triggers scrape.yml for that source only; the workflow downloads approved issues to `build/suggestions.json`; only the visitor's link/name/designer/hobby/summary is stored. The site also links out to Ravelry/DROPS/Lion Brand search pages for knitting and crochet (links only, Lime chose this 2026-12-10). The site has a Type filter (recipe/pattern/book/guide/project) and a "Guides" nav view (#guides = Discover filtered to project_type "guide"); Adafruit uses `force_project_type: project` so Guides stays for learning guides. Fixitbook sources: iFixit (`ifixit_categories`, CC BY-NC-SA 3.0; robots.txt allows /api/2.0/categories*, guides*, wikis* only; one hierarchy request then one request per Car and Truck / Motorcycle category, ~1,500/run at 2 s) and Internet Archive repair manuals (`internet-archive-repair`, same parser as the craft one; each query's `require` regexes must match the title/subjects and the query names the hobby). Rejected: Instructables (terms forbid automation), TheMealDB (public apps need a paid key), Gutenberg website pages (robot policy: catalog file only).
- `data/sources.json` approved sources (only `enabled: true` are contacted; a source's `exclude_patterns` keeps matching entries out of new runs and off the site, e.g. Adafruit 3D printing, per Lime) · `data/cuisines.json` region → cuisine keywords (`scraper/cuisine.py` tags recipes at build time; Wikibooks recipes get their country from Category:Recipes_by_origin) · `data/allergens.json` major-9 allergen keywords + ignore phrases (`scraper/allergens.py`; recipes only; "contains" vs "may contain" keywords, ignore phrases/patterns like "gluten-free flour", and `free_tags` such as Wikibooks "Gluten-free recipes"/"Vegan recipes"; a recipe passes a Diet/allergen filter only if its ingredient list was checked or the source labels it free; the site says to always check the original) · `data/eras.json` era themes (`scraper/eras.py`: decades only from real publication years, i.e. sources with `dated_by_publication` (Internet Archive); sources with `modern_since` are "Modern (2000s to today)"; Gutenberg dates are e-book release dates, never used) · `data/categories.json` · `data/projects/<source>.json` every entry ever found · `data/runs.json` run log with errors and duplicates · `data/http-cache.json` ETags · `data/rejected.json` ids never to show.
- `docs/` the website (GitHub Pages serves this folder): `index.html` (Craftbook), `fixitbook.html` (Fixitbook), `js/app.js`, `css/craftbook.css`, `data/catalog.json` + `data/fixitbook.json` (generated; don't edit by hand).
- `tests/` unittest, with saved HTML/JSON in `tests/fixtures/`. Tests never touch live sites.
- `.github/workflows/tests.yml` (tests on PRs) · `scrape.yml` (weekly + manual + on scraper changes; opens a data PR).

## Scraper rules
- Runs only on GitHub Actions or a person's computer, never from the website.
- Only approved, enabled sources; discover only from each source's configured category pages, API or sitemap. Not a general crawler.
- Respect robots.txt and site terms (record what you checked in `permission_notes`). Never bypass logins, paywalls, CAPTCHAs or anti-bot measures; stop the source if blocked.
- Per-source delay and request limits; conditional requests to skip unchanged pages.
- JSON-LD/Schema.org first, then source-specific parser classes.
- Store metadata + attribution + link only: title, short summary (≤400 chars), creator, URL, hobby, difficulty, time, servings, materials/ingredients, tools, tags, image *link*. Never store method/instruction steps, full patterns, PDFs or image files.
- Merging never deletes entries; blank new values never overwrite saved ones. Duplicates are reported, not removed.
- Review = the data pull request. Nothing reaches the site until it is merged.

## Design
Mobile-first, warm "personal library" look, restrained colors, readable line lengths. Semantic HTML, keyboard navigation, visible focus, labeled controls, good contrast, no hover-only actions. Insert data with `textContent`, never `innerHTML`; only link `http(s)` URLs.

## Commands
- Install: `python -m venv .venv`, activate, `pip install -r requirements.txt`
- Tests: `python -m unittest discover -s tests -t .`
- Collect: `python -m scraper run` (or `--source KEY`); rebuild site data only: `python -m scraper build`; summary: `python -m scraper status`
- Preview the site: `python -m http.server -d docs` → http://127.0.0.1:8000
