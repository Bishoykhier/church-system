# Orthodox Church System

The plan lives in [SPEC.md](SPEC.md) and [PRD.md](PRD.md). So far, there's a backend with accounts, roles, the register, joining, posts, the schedule and the Bible, and a website for all of them.

**Use made-up data only.** No real member data goes in until the launch conditions in `SPEC.md` are met.

## What you need

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), running
- [uv](https://docs.astral.sh/uv/), which installs the right Python version for you
- [Node.js](https://nodejs.org/), for the website
- GNU gettext, only if you change translations

## First-time setup

Copy `.env.example` to `.env` in this folder, and replace the placeholder values. Keep `DJANGO_DEBUG=true` on your own computer. Then run these from this folder:

```bash
docker compose up -d
```

```bash
cd backend
```

```bash
uv run python manage.py migrate
```

```bash
uv run python manage.py seed_test_data
```

This creates fake churches, one fake user for each role, fake register records, a fake post and a fake weekly Divine Liturgy. It also loads both Bible translations with a fake approval, for testing only. It prints each new user's random password once, so copy any you need.

## Everyday commands

Run these from the `backend` folder, with the database started.

Start the server, then open <http://127.0.0.1:8000/api/health/>:

```bash
uv run python manage.py runserver
```

Run the tests:

```bash
uv run pytest
```

Check code style:

```bash
uv run ruff check .
```

After changing translations in `locale/`, rebuild them:

```bash
uv run python manage.py compilemessages --ignore=.venv
```

Change someone's role. Add `--publisher` to name office staff or a priest as a publisher:

```bash
uv run python manage.py set_role fake.member@example.test servant
```

Read the audit log, newest first. You can filter with `--target`, `--actor`, `--since` and `--until`, and reading it is logged too:

```bash
uv run python manage.py read_audit_log --limit 20
```

Close requests that have run out of time. Once hosted, this needs to run on a schedule:

```bash
uv run python manage.py expire_join_requests
```

## Setting up a real church

Don't do this until the launch conditions in `SPEC.md` are met. This creates the church and invites its first office user:

```bash
uv run python manage.py bootstrap_church "Church name" office@example.com
```

Then load the lawyer-approved consent wording, from one Arabic and one English text file:

```bash
uv run python manage.py set_consent_wording "Church name" arabic.txt english.txt
```

## The Bible

The text is in `backend/bible/data/`, with its licence notes. Load it from the `backend` folder:

```bash
uv run python manage.py import_bible arb-vd
```

```bash
uv run python manage.py import_bible eng-kjv
```

Members of a church see a translation only after its priest approves it. Don't approve one until the priest has really done so. Add `--exclude` to leave out books the priest doesn't approve:

```bash
uv run python manage.py approve_bible "Church name" arb-vd --approved-by "Priest's name"
```

## The website

The first time, install its packages from the `web` folder:

```bash
npm install
```

With the database and the backend server running, start the website from the `web` folder, then open <http://localhost:3000>:

```bash
npm run dev
```

Before committing, check it from the `web` folder:

```bash
npm run lint
```

Run the browser tests. They need Docker running, use a throwaway database called `church_e2e`, and take several minutes. Stop `npm run dev` first. The first time, also run `npx playwright install chromium`:

```bash
npx playwright test
```

## Signing in during development

Emails aren't really sent during development. They're printed in the server's log, including the sign-in codes that staff, priests and servants need. The API is under `/api/auth/`, and `backend/accounts/urls.py` lists its endpoints.

## Backups

Run these from this folder in PowerShell. Backups go into `backups/`, which Git ignores because they hold member data. Any post photos are saved beside the database as a `.photos.zip` file.

```bash
.\scripts\backup.ps1
```

Restore into a separate throwaway database called `church_restore_test`, with photos going to `backups/restored-photos`. The main database and live photos are not touched. Replace the file name with your backup's name:

```bash
.\scripts\restore.ps1 backups\church-YYYYMMDD-HHMMSS.dump
```

These scripts cover your local database only. Production backups depend on hosting, which is waiting on legal clearance, so they don't meet the stage 1 launch condition.
