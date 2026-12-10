# Campus Lost & Found

Django + HTMX app for posting, moderating and claiming lost and found items on campus.
See `prd/lost-and-found.md` and `plans/lost-and-found.md`.

## Setup

```bash
uv venv .venv                         # or: python -m venv .venv
uv pip install -r requirements.txt    # or: .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py createsuperuser   # creates the Admin account
.venv/Scripts/python manage.py runserver
```

## Tests and linting

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/ruff format .
.venv/Scripts/ruff check .
```
