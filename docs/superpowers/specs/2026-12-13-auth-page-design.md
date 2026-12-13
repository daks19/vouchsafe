# Auth page with Supabase accounts and a demo login

## Why
The public site has no way to sign in or sign up, and a visitor should see a normal sign-in moment. Accounts made on
the public server today would vanish on every deploy (Render's free disk is wiped). Supabase keeps them.

## Goals
- One auth page: Sign in, Create account, and a demo-login box showing the demo email and password with a
  "Use the demo login" button that fills them in.
- Passwords are checked by Supabase Auth, called from our server (approach B below). The browser never sees a key.
- The demo login opens a private copy of the sample practice for that browser (the existing `/api/demo/start` path).
  Two visitors on the same demo login never see each other's clicks.
- Create account on the public site makes a real Supabase account, then shows "Your account is ready. We'll set up
  your practice and send you the link." No practice opens there.
- On the product server (`--real`), sign-in and sign-up also go through Supabase; sessions, clients and team roles
  stay in the local SQLite store, linked to the Supabase user by email.

## Non-goals
- Google or other social sign-in, password reset emails, email confirmation flow (Supabase setting "confirm email"
  stays off for now).
- Moving clients, files or cases into Supabase (that was approach C).
- Real CA data on the demo server.

## Anti-goals
- A secret key in the frontend, in git, or in an error message.
- A demo login that shares one practice between visitors.

## Approaches (picked: B)
- A. Browser uses the Supabase JS library; server verifies tokens. Easy Google sign-in later; new dependency and a
  rewrite of session handling.
- **B. Server calls Supabase Auth over HTTP (httpx, already installed); our session cookie stays.** Smallest change,
  keys stay server-side. Google sign-in later costs more.
- C. Supabase for accounts and all practice data. Survives redeploys fully; touches every page that reads files.

## Decided
- Env: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `DEMO_LOGIN_EMAIL`, `DEMO_LOGIN_PASSWORD`
  (new-style `sb_publishable_` / `sb_secret_` keys, not the legacy anon/service_role ones).
- Sign in: `POST {URL}/auth/v1/token?grant_type=password` with the publishable key. Sign up: admin create-user
  (`POST {URL}/auth/v1/admin/users`, secret key, `email_confirm: true`) so no confirmation email is needed.
- The server creates the demo user in Supabase on start if missing (secret key), with the env password.
- Demo server: `/api/auth/signin` with the demo email and password → checked by Supabase → `demo_start` (private
  copy). Any other email that signs in on the demo server gets "Your account is ready…" (no practice there).
- `/api/mode` tells the page the demo email and password (public on purpose) and whether sign-up is open.
- Without the Supabase env (tests, offline runs), the current SQLite password check is used unchanged, and the demo
  box signs in without a password check. Tests run offline against a fake Supabase.
- Existing throttle (5 failed tries per 15 min per email) stays in front of Supabase.
- Look: Sprezza palette only (paper, muted, forest); the auth page replaces `SignIn.jsx`'s layout and is reachable
  from the landing's nav.
- Supabase project: `vouchsafe`, region Tokyo (kept; about 100 ms more per sign-in from India).

## Left to the builder
- Exact copy on the page, error wording from Supabase errors (mapped to our plain messages), and component split.

## Changed after the branch review
- The demo login password is public, so it is compared on our server and is never throttled or sent to Supabase: a
  stranger's wrong tries or a Supabase outage can't lock everyone out of the demo. (Supabase still holds the demo
  account, made at start-up.)
- On the product server an account from before Supabase signs in once with its old password and is moved over; Create
  account never re-claims an email that already has a local account; guesses through Create account are throttled.
- Public sign-up is limited per address like the practice copies (10 a day).
