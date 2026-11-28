# Security hardening spec (between phases 17a and 17b)

## Goal
Nobody who is not the operator can see or change the picture, even on a shared
network. Today `docker compose up` publishes port 8080 on every network
interface with no login: anyone on the same Wi-Fi can open the map, read the
recorded history, and create or delete areas.

## Threat model
- **In scope:** someone on the same network (home, office, café Wi-Fi) who knows
  or scans the machine's IP; a malicious web page open in the operator's own
  browser (cross-site requests, cross-site WebSocket hijacking); password guessing.
- **Out of scope:** an attacker with access to the machine itself or the
  `.env` file; multi-user accounts and roles; public internet hosting (that
  needs HTTPS in front, documented, not built here).

## Measures
1. **Local only by default.** Publish `127.0.0.1:8080:80` instead of `8080:80`.
   Exposing it to the network is an explicit choice (`MINICOP_BIND=0.0.0.0`
   in `.env`), and then the password below is required.
2. **Login (single operator).**
   - The password is set in `.env` (`MINICOP_PASSWORD`); the backend refuses to
     start without one when bound beyond localhost, and keeps only a hash
     (`hashlib.scrypt`, standard library, no new dependency).
   - `POST /login` checks it in constant time and sets a session cookie:
     random 256-bit token, `HttpOnly`, `SameSite=Strict`, `Secure` when served
     over HTTPS, expiring after 12 h; `POST /logout` ends it.
   - Every API endpoint and `WS /live` require a valid session (401 otherwise);
     `GET /health` stays open but says only "ok" (no counters) without a session.
   - A small login screen in the frontend; on 401 the app goes back to it.
3. **Cross-site protection.**
   - `SameSite=Strict` cookie: another site can't send the operator's session.
   - `WS /live` checks the `Origin` header against the app's own origin
     (browsers don't apply CORS to WebSockets).
   - No CORS headers: other origins can't read the API.
4. **Password guessing.** Failed logins are delayed and limited per IP
   (e.g. 5 per minute, then 429), logged with the IP but never the password.
5. **Security headers (nginx).** `Content-Security-Policy` (scripts and styles
   from self; map tiles and fonts from the map provider), `X-Frame-Options: DENY`,
   `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.
   Server version hidden (`server_tokens off`).
6. **Docs.** README section "Security": what is protected, how to set the
   password, why it is local-only by default, and that going beyond the local
   network needs HTTPS (e.g. a reverse proxy) because the password would
   otherwise cross the network in clear.

## Out of scope
Multiple users or roles; HTTPS/certificates inside the stack; audit log of
operator actions; 2FA.

## Acceptance
- With defaults, port 8080 answers on 127.0.0.1 and not on the machine's LAN IP.
- Without a session: every API endpoint and `/live` refuse (401 / closed
  WebSocket); with a session they work as before.
- A WebSocket from another Origin is refused even with the cookie.
- Wrong passwords: 401, then 429 after the limit; the password never appears in logs.
- Headers present on every response (checked with curl).
- Backend starting on a non-local bind without `MINICOP_PASSWORD` fails with a clear message.
- Tests for each rule (each fails without the measure); verified in a real
  browser and in the Docker image; all guardrails pass.
