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

## Vibe Code workflow (Samuel + Vibe Code agent sessions)

- **Branching**: new work goes on a `vibe/<short-slug>-<suffix>` branch cut from `origin/main`
  (the suffix lives in the sandbox git config, `vibe.branch-suffix`), then a **draft PR** with a
  Summary/Verification body.
- **Merging**: when Samuel says "merge", mark the PR ready and merge it through GitHub
  (`gh pr ready` + `gh pr merge`); never push directly to `main`.
- **Deploy na merge**: after every merge to `main`, give Samuel this prompt in the chat. Do not deploy
  without a new explicit approval:
  > Na de merge naar `main` wil ik de productieserver updaten. Controleer eerst de merge-commit op GitHub
  > en toon een plan. Wijzig de server pas na mijn expliciete bevestiging. Gebruik daarna:
  > 1. `cd /opt/In-limbo && git fetch origin main && git pull --ff-only origin main`
  > 2. `docker compose up -d --build`
  > 3. Controleer `docker compose ps`, de backend-healthcheck en `docker compose logs --tail=100`.
  > Stop bij een build- of healthcheckfout en stel een rollback voor.
- **Confirmation first**: always present a plan and get Samuel's explicit approval before writing
  any code — bug reports included (diagnose, propose the fix, wait for the go-ahead).
- **Task list**: feature wishes and completed work live in Samuel's Google Drive to-do document
  ("To do — In Limbo"); move finished items to its "Afgerond" section after merging.

## Organisatiebeschrijvingen in bulk (Vibe Code + productie-API)

Session workflow to fill in organisation pages (descriptions, photos) directly via the
production API, agreed with Samuel on 2026-12-18. It touches **production data** — follow the
safeguards exactly.

- **Access**: Samuel provides the production API URL (`https://inlimbo.brussels/api`) and a
  session admin login **in the chat only** — never in files, commits or logs; rotate the
  password afterwards. Log in with `POST /auth/login` (cookie), verify the account has
  `role: admin` via `/auth/me`. Do not attempt to create or escalate admin rights from the
  session.
- **Per-organisation protocol**:
  1. Samuel gives the organisation name (+ account e-mail if ambiguous); find it via
     `GET /admin/organisations?q=`.
  2. Read the organisation's website and draft a proposal: description in NL **and** FR
     (`description` + `descriptionFr` — the page shows whichever matches the visitor's
     language, with mutual fallback when only one is filled), a photo candidate from their
     own site (resized to ≤1920 px, uploaded via the signed Cloudinary route
     `GET /cloudinary/signature`), the photographer credit as the photo's
     `photoCaptions` entry, and — when no website appears on the description or the
     organisation page and Samuel supplies one — the website in the profile's
     `website` field.
  3. Show the proposal with the current values as a diff. Samuel approves or edits in the
     chat; iterate until approved.
  4. Apply via `PATCH /admin/organisations/{org_id}` **only after Samuel's explicit "push"**
     for that org/batch, and report per-field results afterwards.
- **No defaults**: do not invent facts the website does not state; list uncertainties
  explicitly (as in the dossier format).
- **Direct DB edits are off limits** — only the documented API endpoints.
- **Organisatie-dossiers**: when Samuel asks to improve a poorly filled-in organisation page,
  generate a dossier from the organisation's website following the workflow and format in
  [`docs/org-dossier-werkwijze.md`](./docs/org-dossier-werkwijze.md) — manual, per-organisation
  work in the session (no scraper in the app); Samuel reviews, pastes and saves in the admin panel.
  For organisations Samuel runs through the **bulk API flow** below, that flow replaces the
  paste-and-save step; the dossier doc remains the format/fallback.
