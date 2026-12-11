# Craftbook

A free, ad-free website for finding fiber arts and cooking projects (recipes, knitting, crochet, sewing and more) and keeping track of the ones you want to make. No accounts: whatever you save stays in your own browser.

Everything runs on GitHub, for free:

- **The scraper** (`scraper/`) runs on **GitHub Actions** once a week. It visits a short list of approved sources, politely, and saves each project's title, short summary, creator, link, ingredients/materials, tools, time and difficulty into JSON files in `data/`.
- **New data arrives as a pull request.** Merging it is the approval step; nothing reaches the website before that.
- **The website** (`docs/`) is plain HTML, CSS and JavaScript served by **GitHub Pages**. It reads `docs/data/catalog.json` and does search and filtering in your browser.
- **My projects** (statuses, notes, dates, materials checklist) are stored in your browser's local storage. Use *Download backup* / *Load backup* to move them between devices.

## Suggesting a project

Visitors can suggest a free pattern, recipe or guide with the [suggestion form](https://github.com/Dracadonix/craftbook/issues/new?template=suggest-a-project.yml) (free GitHub account needed). To accept one, add the `approved` label to the issue. That starts a short collection run, and the suggestion arrives in the data pull request like everything else. Close the issue as "not planned" to turn it down.

## Where the projects come from

Craftbook covers **fiber arts** (crochet, knitting, embroidery, cross-stitch, sewing, weaving, lacemaking), **cooking and baking** (recipes are grouped by region and cuisine, e.g. Asian → Japanese, when their categories or title say where they're from; recipes with an ingredient list are also checked for the nine most common allergens, with Dairy-free and Gluten-free shortcuts, as a helper only; an Era filter shows decades and periods like the Great Depression, using real publication dates), and **electronics** (Adafruit guides).


| Source | What we keep | Why it's allowed |
|---|---|---|
| [Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook:Table_of_Contents) | Recipe title, first paragraph, servings, time, difficulty, ingredient and equipment lists, categories, link | Openly licensed (CC BY-SA) with credit; only public `/wiki/` pages are read |
| [DROPS Design](https://www.garnstudio.com/) | Free knitting and crochet patterns: name, number, picture link, yarn and needles/hooks, sizes, DROPS's one-line description, categories, link | DROPS's copyright note allows sharing a pattern online with its picture, materials, name and number; the full pattern is never copied. **Paused:** their site answered 403 Forbidden on 2026-12-10, so it is disabled. |
| [Internet Archive](https://archive.org/) | Old knitting, crochet, needlework, sewing, weaving and cookery books that are out of copyright (published 1930 or earlier, or marked public domain and published 1963 or earlier; uploaders sometimes mark recent books wrongly): title, author, year, subjects, short description, link, thumbnail link | Public search API; robots.txt allows it; only public-domain items are kept |
| [Adafruit Learning System](https://learn.adafruit.com/) | Electronics guides (3D-printing projects left out): title, short summary, author, link, image link | robots.txt allows all; Adafruit publishes a public JSON list of guides |
| [Project Gutenberg](https://www.gutenberg.org/) | Public-domain books on knitting, crochet, lace, needlework, sewing, weaving and cooking: title, author, subjects, link | Gutenberg publishes its catalog for download and says the catalog data is public domain; only that one weekly file is downloaded |

Method steps, full patterns, PDFs and image files are never copied. Each entry links to the original. The full source settings and the notes on why each is allowed are in `data/sources.json`.

**Adding a source:** check the site's robots.txt and terms of use first. If the site puts Schema.org (JSON-LD) data on its project pages, copy the `example-jsonld-site` block in `data/sources.json`, fill in its sitemap and URL pattern, write what you checked in `permission_notes`, and set `"enabled": true`. Otherwise it needs a small parser class in `scraper/sources/`.

## Run it on your computer (Windows)

You need **Python 3.12 or newer** and **Git**. (Using Miniconda? `conda create -n craftbook python=3.12`, then `conda activate craftbook`.)

1. Get the code (one time):
   ```
   git clone https://github.com/Dracadonix/craftbook.git
   cd craftbook
   ```
   Already cloned it? Run `git pull` instead.
2. Install the scraper's libraries (one time):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   On macOS or Linux, the middle line is `source .venv/bin/activate`.
3. Look at the website:
   ```
   python -m http.server -d docs
   ```
   Open http://127.0.0.1:8000 and press `Ctrl+C` in the terminal to stop. (Opening `docs/index.html` directly won't load the projects; browsers block that.)

## Run the tests

```
python -m unittest discover -s tests -t .
```

The tests use saved copies of web pages in `tests/fixtures/`, so they never contact real sites.

## Run the scraper yourself (optional)

GitHub does this every Monday, but you can also run it on your own computer:

```
python -m scraper run                 # every enabled source
python -m scraper run --source gutenberg-crafts-cooking
python -m scraper status              # counts and the last run's errors
```

It takes a while on purpose: it waits a couple of seconds between requests.

## On GitHub

- **Actions tab → Collect projects → Run workflow** starts a collection run by hand.
- The run's summary shows how many entries were new, updated or failed.
- The data pull request it opens shows exactly what changed. Merge it to publish. To block an entry forever, add its `id` to `data/rejected.json`.

## Project files

| Path | What it is |
|---|---|
| `data/` | Everything collected (the reusable data store) |
| `docs/` | The website |
| `scraper/` | The collector |
| `tests/` | Automated tests |
| `.github/workflows/` | The weekly collection job and the test job |
| `CLAUDE.md` | Standing instructions for Claude sessions working on this project |

The earlier Django version of Craftbook is kept in the git history at commit `ad7f32f`.
