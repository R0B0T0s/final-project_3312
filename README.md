# Campus Lost & Found

Django + HTMX app for posting, moderating and claiming lost and found items on campus.
See `prd/lost-and-found.md` (requirements) and `plans/lost-and-found.md` (build phases).

## Features

- **Browse** approved posts without logging in: search, filter by type, category, location
  and status, sort, and paginate without page reloads. The URL keeps the current filters.
- **Post** Lost or Found items with a description, location, date, tags and optional photo.
- **Review queue:** every new or edited post waits for a different Faculty member or Admin to
  approve it. Rejected posts are deleted and the poster gets a notice saying why.
- **Claim** an open item ("I found this" on Lost posts). The poster and claimant then see each
  other's email. Claims can be cancelled or released, and finished items are marked Returned.
- **Reports and suspensions:** users can report accounts. Admins suspend for 1, 7 or 30 days or
  permanently, and can lift a suspension early.
- **Notices** in the sidebar for rejections, claims, releases and suspensions.

## Roles

| Role | How the account is created | Extra access |
|---|---|---|
| Student | Sign up | – |
| Faculty | Sign up with a one-time invite code made in `/admin` | Review queue |
| Admin | `manage.py createsuperuser` | Review queue, account reports, suspensions, `/admin` |

## Look and feel

Bootstrap 5 with a maroon `#4A0012`, white `#FFFFFF` and charcoal `#332C2C` palette. The theme
CSS lives in `templates/base.html`. The **🌙 Dark mode** button at the bottom of the sidebar
switches colour modes and is remembered per browser. Design prototypes are in `prototypes/`.

## Setup

```bash
uv venv .venv                         # or: python -m venv .venv
uv pip install -r requirements.txt    # or: .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py createsuperuser   # creates the Admin account
.venv/Scripts/python manage.py runserver
```

## Demo data

```bash
.venv/Scripts/python manage.py seed_demo
```

Creates demo users of every role (`demo_admin`, `prof_rivera`, `prof_chen`, `jordan`, `maya`,
`sam`, `priya`, and `casey`, who is suspended), all with the password `demo-pass-123!`, plus items
in every status, claims, pending reports, invite codes and notices. Running it again does nothing.

## Project layout

- `accounts/`: users, roles, invite codes, reports, suspensions, notices
- `items/`: posts, review queue, claims, browsing and filters
- `templates/`: base layout (sidebar, theme, dark mode) and login
- `tests/`: shared test helpers, also used by `seed_demo`

## Tests and linting

```bash
.venv/Scripts/python -m pytest
.venv/Scripts/ruff format .
.venv/Scripts/ruff check .
```

`PROMPTS.md` logs every AI-assisted session on this codebase.
