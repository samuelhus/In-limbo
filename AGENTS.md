# AGENTS.md

## Start here

Read [`CLAUDE.md`](./CLAUDE.md) first — it is the authoritative technical guide to this
codebase: architecture (FastAPI + MongoDB backend in `backend/`, React/CRA frontend in
`frontend/src/`), file map, conventions, and the deliberate distinction between the three
separate messaging/notification systems (Notificaties, Meldingen, Berichten — see the
explanation in CLAUDE.md before touching any of them).

## What this project is

In Limbo — a Brussels platform that connects organisations with surplus material to
organisations/individuals who can use it. User-facing product language is Dutch
(primary) with French via i18next.

## Conventions

- **Commits**: Dutch commit messages, conventional-prefix style (`scope: beschrijving`) —
  follow `git log`.
- **User-facing strings**: always in both `nl` and `fr` (`frontend/src/locales/`).
- **Backend tests** (`backend/tests/`) run against a live API with `SEED_TEST_DATA=true`
  in the environment.
- **Secrets**: never commit `.env` or credentials. `.env.example` at the repo root
  documents every required variable. `firmware/ledscherm/secrets.h` is gitignored by
  design — keep it that way.
- **Security-sensitive areas**: `backend/seed.py` (admin/kiosk account seeding),
  `backend/auth.py` + `backend/game_auth.py` (two deliberately separate token systems),
  public write endpoints (`backend/routes/checkout.py`). Understand the existing
  guarantees in a file before changing it.
