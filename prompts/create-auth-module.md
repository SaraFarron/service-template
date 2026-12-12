# Prompt: create the `auth` module

You are adding the `auth` module to this service template. Build it as a pluggable module: a project that keeps it gets working authentication with no further code, and a project that drops it with the `remove-modules` skill still passes `make check`.

Do not build anything else. Do not create other module folders.

## Read first

1. `AGENTS.md`. Follow its Layout, Patterns, Modules, Deployment contract, and Decisions sections.
2. `.claude/skills/remove-modules/SKILL.md`. The removal procedure must keep working for `auth`.
3. `app/modules/registry.py`, `app/core/config.py`, `app/core/db.py`, `app/core/templates.py`, `migrations/env.py`, `tests/conftest.py`, `docker-compose.yml`, `pyproject.toml`, `app/templates/base.html`.

## Scope

Build:

- **Users model** with generic fields, plus two supporting tables: `OAuthAccount` and `RefreshToken`.
- **HTML pages** (server-rendered, Jinja2 and htmx): sign in, sign up, sign out, and an account page that requires login. Form errors come back as htmx partials.
- **JSON API**: sign up, token (login), refresh, sign out (revokes the refresh token), and me. Access tokens are sent as `Authorization: Bearer`.
- **OAuth login** with GitHub and Google, through authlib's Starlette client. A provider is enabled only when its client id and secret are set.
- **Dependencies**: `get_current_user` reads the access token from the bearer header or the session cookie. `require_user` wraps it and rejects anonymous requests.
- **Tests** for all of the above.

Out of scope. Do not build these. List them as follow-ups in your report: email verification, password reset (needs an email sender), admin roles or UI, rate limiting, 2FA, and other OAuth providers. Adding a provider later is a config entry.

## Decisions already made

Follow these. If one conflicts with the code or with AGENTS.md, stop and ask.

- **Token auth** means two tokens. The access token is a short-lived JWT (`AUTH_ACCESS_MINUTES`, default 15). The refresh token is a random opaque string. Only its SHA-256 hash is stored, in `refresh_tokens`, so sign out and rotation can revoke it. Each refresh rotates the token and invalidates the old one.
- **Browser sessions** use one httpOnly cookie, `session`, holding a JWT signed with the same secret. Its lifetime is `AUTH_SESSION_DAYS` (default 14). It is `SameSite=Lax`, and `Secure` follows `AUTH_COOKIE_SECURE` (default true). Session cookies cannot be revoked server-side. State this in `MODULE.md`.
- **Password hashing**: `pwdlib[argon2]`, using `PasswordHash.recommended()`. Check the current API in its docs before you use it.
- **JWT**: PyJWT, HS256. The secret comes from `AUTH_JWT_SECRET`.
- **Emails** are stored lowercased and unique.
- **Password sign in** for a user with no password (`password_hash` is NULL) fails with the same message as a wrong password.
- **OAuth linking**: a provider identity links to an existing user only when the provider reports the email as verified. If the email is unverified and a user with that email exists, refuse and say so. Otherwise create a new user with `password_hash` NULL.
- **OAuth redirect URIs** are built from `AUTH_PUBLIC_URL` (for example `https://app.example.com`), not from request headers. This keeps the entrypoint's uvicorn settings unchanged.
- **Tests** use an in-memory SQLite engine. Override `get_db` with `app.dependency_overrides` and call `Base.metadata.create_all` on it. This keeps `make test` free of a database. Use only column types that SQLite and Postgres both support.
- **Provider calls** are never made in tests. Test the linking logic with a fake provider profile.

## Module layout

```
app/modules/auth/
  MODULE.md        5 to 10 lines. The first line is `Requires: none`.
  router.py        exports `router`: pages, JSON API, and OAuth routes
  models.py        User, OAuthAccount, RefreshToken
  service.py       hashing, token creation and checks, user lookup, OAuth linking. No FastAPI imports.
  deps.py          get_current_user, require_user
  templates/auth/  auth/sign_in.html, auth/sign_up.html, auth/account.html, auth/partials/... (module prefix on every name)
  tests/           test_*.py
```

Split `router.py` into sub-modules only if it gets large. Keep one exported `router`.

**User**: `id`, `email` (unique), `password_hash` (nullable), `name` (nullable), `is_active` (default true), `is_superuser` (default false), `created_at`, `updated_at`.

**OAuthAccount**: `id`, `user_id` (foreign key to users), `provider`, `provider_user_id`, unique on (`provider`, `provider_user_id`).

**RefreshToken**: `id`, `user_id`, `token_hash` (unique), `expires_at`, `revoked_at` (nullable), `created_at`.

## Shared-file footprint

Every line you add outside `app/modules/auth/` carries the tag `module:auth`, in the file's comment syntax. Use the conventions in AGENTS.md ("Modules"). Keep each addition to one line where you can.

- `app/modules/registry.py`: import `router as auth_router`, and add `auth_router` to `ROUTERS`.
- `migrations/env.py`: add `from app.modules.auth import models  # noqa: F401` to the import block.
- `app/core/config.py`: add these fields to `Settings`:
  - `auth_jwt_secret: str`, required, no default
  - `auth_public_url: str`, required, no default
  - `auth_access_minutes: int = 15`
  - `auth_refresh_days: int = 30`
  - `auth_session_days: int = 14`
  - `auth_cookie_secure: bool = True`
  - `github_client_id: str | None = None`, `github_client_secret: str | None = None`
  - `google_client_id: str | None = None`, `google_client_secret: str | None = None`
- `.env.example`: `AUTH_JWT_SECRET` and `AUTH_PUBLIC_URL`, each with a `# module:auth` line above it. Add the OAuth variables as commented-out lines.
- `docker-compose.yml`: under `web.environment`, add `AUTH_JWT_SECRET: ${AUTH_JWT_SECRET:?set AUTH_JWT_SECRET}` and the same for `AUTH_PUBLIC_URL`, each tagged. Do not add the OAuth secrets there. They are optional.
- `pyproject.toml`: add `pwdlib[argon2]`, `pyjwt`, `authlib`, `httpx`, and `python-multipart` as tagged dependency lines. `httpx` is needed at runtime by authlib's Starlette client. Confirm it installs next to the dev-only `httpx2`. Run `uv lock`.
- `tests/conftest.py`: give `AUTH_JWT_SECRET` a test default, tagged. Settings reads the environment at import time, so the default has to be here.
- `app/templates/base.html`: add the sign in, account, and sign out links, each tagged with `<!-- module:auth -->`.

Do not change `scripts/entrypoint.sh`, the Dockerfile, or the Caddy-related config.

## Migration

Run `uv run alembic heads` and branch from the current head. Use `make db-up`, then `uv run alembic revision --autogenerate -m "auth users"`. Put `# module:auth` on the first line of the revision file, and review what autogenerate wrote. If Docker is not available, write the revision by hand and say so in your report.

## Verification

1. `make check` passes. mypy strict covers the module code under `app/`.
2. `uv run alembic heads` shows exactly one head.
3. Tests cover these:
   - sign up, including a duplicate email
   - sign in: success, wrong password, and a user with no password
   - token endpoint: access and refresh tokens are issued
   - refresh rotation: the old refresh token is rejected after use
   - sign out revokes the refresh token
   - bearer dependency: a bad or expired token is rejected
   - session cookie: the account page works with it and rejects anonymous requests
   - OAuth linking: a verified email links, an unverified one is refused, and a new user is created when no email matches
4. **Removal test.** Copy the project to a scratch directory. Follow the `remove-modules` skill for `auth`. Then check that `grep -rn "module:auth"` finds nothing, that `make check` passes, and that `uv run alembic heads` shows one head.
5. If Docker is available: `make db-up`, `make migrate`, `make dev`, then exercise the sign-up, token, refresh, and me endpoints with curl, and open `/sign-in`. If not, say so.

Do not commit.

## Stop and ask if

- A decision above conflicts with AGENTS.md or the existing code.
- A library's current API differs from what this prompt describes.
- You would need real OAuth credentials to test. Do not guess. Skip the live check and say so.
- You would need to change something outside the tagged footprint or the files listed above.

## Report

Finish with:

- files created and changed, grouped by the footprint above;
- choices you made that this prompt did not cover, so the human can redirect you;
- what you verified, and the output of `make check`;
- what you did not verify (Docker, live OAuth, anything else);
- the follow-ups from the out-of-scope list.
