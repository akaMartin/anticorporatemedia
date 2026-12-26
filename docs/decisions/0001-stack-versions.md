# 0001: Django 5.2 LTS, custom user model, first dependencies

- **Date:** 2026-11-12
- **Status:** Accepted (Martin and Tristan, in person, 2026-12-26)
- **Implemented in:** _(link the PR that builds the project skeleton)_

## Decision

- **Django 5.2 LTS** (latest 5.2.x patch, pinned). Supported with security fixes until April 2028.
- **Python 3.14** (amended 2026-12-26; originally 3.12). The newest Python that Django 5.2 supports (added in 5.2.8), with security fixes until October 2030. Production runs in Docker, so the image sets the Python version, not the server's operating system.
- **PostgreSQL 18** (version added 2026-12-26) locally and in production, via `psycopg` 3. Supported until November 2030, matching Python 3.14; Django 5.2 supports PostgreSQL 14 and higher. PostgreSQL 19 (November 2026) was too new to adopt, and 17 ends a year sooner. Major-version upgrades need a full dump and reload, so starting on a recent version keeps them rare. No SQLite, even in development, so tests run against the same database as production.
- **Custom user model** (`accounts.User`, subclassing `AbstractUser`) created before the first migration, even though it starts with no extra fields.
- **First dependencies,** pinned in `requirements.txt`:
  - `Django` (BSD-3)
  - `psycopg[binary]` (LGPL-3.0)
  - `django-environ` (MIT): reads settings and secrets from `.env`
  - `pytest` (MIT) and `pytest-django` (BSD-3): test runner

All of these are open source, and their licenses are compatible with AGPL-3.0.

## Why

This is a volunteer project with a few hours a week of maintenance. An LTS release only needs patch upgrades until April 2028, instead of a feature-release upgrade every eight months. Phase 1 needs nothing from Django 6.x.

Swapping in a custom user model after the first migration is a known Django pain point. Doing it up front costs nothing, and phase 1 needs it anyway for the "confirmed 18+" fields.

## Alternatives considered

- **Django 6.1** (August 2026): newer features (built-in background tasks, CSP support, template partials), but support ends December 2027, so an upgrade is needed sooner.
- **Python 3.12** (the original choice): chosen to match Ubuntu 24.04's built-in Python, but that doesn't matter when the app runs in Docker. Security support ends October 2028, two years before 3.14's.
- **Python 3.15** (October 2026): not supported by Django 5.2. It would require Django 6.x and giving up the LTS release.
- **SQLite for development:** simpler to set up locally, but behaves differently from Postgres in ways that can hide bugs.
- **`python-dotenv`:** fine, but `django-environ` also parses database URLs and typed settings, so it saves glue code.

## Tradeoffs

- No Django 6.x features until the next LTS upgrade (6.2, expected April 2027).
- Developers need Postgres running locally, a little more setup than SQLite.
