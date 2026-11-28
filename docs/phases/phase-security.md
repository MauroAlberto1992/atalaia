# Security hardening

## Done
Implemented as in `phase-security-spec.md`:
- **Local only by default:** port `127.0.0.1:8080`; `MINICOP_BIND=0.0.0.0` opens it.
- **Login:** `MINICOP_PASSWORD` (>= 10 characters, scrypt hash in memory); `POST /login`,
  `POST /logout`, `GET /auth/status`; session cookie `HttpOnly`, `SameSite=Strict`, `Secure`
  over HTTPS, 12 h. Middleware: every endpoint needs it except the login ones and `/health`
  (which then says only `{"status": "ok"}`). The backend refuses to start on a non-local bind
  without a password.
- **`/live`:** needs the session and an `Origin` equal to the site's own host (else 403).
- **Password guessing:** 5 failures per client per minute, then 429; failures logged with the
  client address, never the password; scrypt runs in a thread.
- **nginx:** CSP, X-Frame-Options, nosniff, Referrer-Policy, `server_tokens off`; the client's
  address (X-Real-IP) and scheme passed to the backend, overwriting anything the client sent.
- **Frontend:** login screen, "Log out" chip, back to the login when `/live` is refused.

## Decisions
- **No new dependency:** `hashlib.scrypt`, `secrets`, `hmac` from the standard library.
- **Sessions in memory:** a backend restart logs the operator out; acceptable for one operator.
- **CSP allows `https:` for images and connections:** the map provider serves style, tiles,
  glyphs and sprites; scripts stay `'self'` only, which is what stops injected code.
- **No login when local without a password:** anyone who can reach `127.0.0.1` is already on
  the machine.

## Verified
- Backend tests (`tests/test_security.py`): every endpoint 401 without a session, cookie flags,
  logout, 401 then 429 on guessing with the password never in the logs, `/live` refused without
  a session and from another Origin, bind/password rules. Frontend: login state tests.
- **Docker, defaults:** `localhost:8080` 200, the machine's network address refused;
  `docker compose port` shows `127.0.0.1:8080`; headers present; map "Live" without a password.
- **Docker, `MINICOP_BIND=0.0.0.0`:** without a password the backend stops with the message;
  with one, the network address serves the page but `/api/tracks` is 401; browser: login screen,
  wrong password refused, right one gives "Live" (`/live` 101 in nginx's log), cookie HttpOnly +
  Strict, logout back to the login; curl: `/live` 101 from the site's Origin, 403 from another;
  forged `X-Real-IP` ignored (6 attempts with 6 forged addresses: blocked at the 6th).
- **Not verified here:** the browser test through the machine's network address (this sandbox's
  proxy intercepts WebSockets to non-local addresses; the same flow was verified on localhost and
  with curl on the network address); the CSP with the real map tiles (the tile host is blocked
  in this sandbox): check the browser console on the developer's Mac.

## How to run
No new dependencies.
```bash
git pull
docker compose up --build        # local only: http://localhost:8080
```
To use it from another device on your network, add to `.env`:
```
MINICOP_BIND=0.0.0.0
MINICOP_PASSWORD=<at least 10 characters>
```

## What the agent got wrong
| Problem | How it was caught | What changed |
|---|---|---|
| In nginx, `proxy_set_header Host` added to `/api/` silently dropped the server-level `X-Real-IP`, so a client-sent `X-Real-IP` reached the backend and could dodge the login limit. | Testing the limit through Docker with a forged header: the log named the forged address. | Headers set in every location; re-tested with six forged addresses (all counted as one client). |
| Used nginx `$host` (no port) for the Origin check; the browser's Origin has the port, so `/live` would always have been refused. | Reading the nginx docs while wiring it, before the first Docker run. | `$http_host`. |
| The CI smoke test (`scripts/smoke_test.py`) opened `/live` without an `Origin` header, so the new check refused it (403) and the docker job went red. The agent had run the unit tests and the browser checks, but not the smoke test, before pushing. | CI on the branch. | The smoke test sends the site's own Origin, as a browser does, and now also checks that another Origin is refused (403); run against the Docker stack before pushing. |
| A test sed inserted a constant above the imports in two test files. | ruff (E402). | Moved below the imports. |
