# Craftbook

A website for discovering, learning, organizing and tracking creative hobbies: fiber arts, cooking and baking, building and making, models and LEGO, and more.

**Status:** Phase 1 (foundation). The site runs, has an admin, the starting hobby categories and the base design. Accounts, the project catalog, the scraper and personal workspaces come in later phases.

## Run it on your computer (Windows)

You need **Python 3.12 or newer** and **Git**.

1. Get the code (one time):
   ```
   git clone https://github.com/Dracadonix/craftbook.git
   cd craftbook
   ```
2. Create a private Python environment for Craftbook and install its libraries (one time):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   On macOS or Linux, the middle line is `source .venv/bin/activate`.
   Using Miniconda? `conda create -n craftbook python=3.12`, then `conda activate craftbook`, then the `pip install` line.
3. Copy the settings template: `copy .env.example .env` (macOS/Linux: `cp .env.example .env`).
4. Create the database: `python manage.py migrate`
5. Create your admin login: `python manage.py createsuperuser`
6. Start the site: `python manage.py runserver`

Then open:
- http://127.0.0.1:8000/ for the home page
- http://127.0.0.1:8000/style-guide/ for the design system
- http://127.0.0.1:8000/admin/ for the admin (log in with step 5's account)

Press `Ctrl+C` in the terminal to stop the server. Next time, you only need to activate the environment (step 2's middle line) and run step 6.

## Run the tests

```
python manage.py test
```

## Project layout

| Folder | What's in it |
|---|---|
| `config/` | Settings (`local`, `test`, `production`) and the site's URL list |
| `core/` | Home page and style guide |
| `accounts/` | User accounts, profiles and per-hobby experience and guidance settings |
| `catalog/` | Hobby categories and hobbies (projects come in Phase 3) |
| `templates/` | HTML page templates |
| `static/` | CSS and JavaScript |

See `CLAUDE.md` for the project rules.
