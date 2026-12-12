"""Supabase Auth, called from our server: the password check and account creation. The browser never sees a key.

Used only when SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SUPABASE_SECRET_KEY are all set (new-style sb_ keys);
otherwise accounts.py keeps checking passwords itself."""

import logging
import os

import httpx

from gstagent.accounts import AccountError

log = logging.getLogger(__name__)
TIMEOUT = 10
TRANSPORT: httpx.BaseTransport | None = None  # tests put a fake here
READY = "Your account is ready. We'll set up your practice and send you the link."
TAKEN = "An account with this email already exists. Sign in instead."


class Unreachable(AccountError):
    def __init__(self):
        super().__init__("Sign-in isn't reachable right now. Try again in a minute.")


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def configured() -> bool:
    return all(_env(k) for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY"))


def demo_email() -> str:
    return (_env("DEMO_LOGIN_EMAIL") or "demo@vouchsafe.app").lower()


def demo_password() -> str:
    return _env("DEMO_LOGIN_PASSWORD")


def is_demo(email: str) -> bool:
    return email.strip().lower() == demo_email()


def _post(path: str, key: str, body: dict, params: dict | None = None) -> httpx.Response:
    try:
        with httpx.Client(transport=TRANSPORT, timeout=TIMEOUT) as c:
            r = c.post(_env("SUPABASE_URL").rstrip("/") + path, params=params, json=body,
                       headers={"apikey": key})
    except httpx.HTTPError:
        raise Unreachable() from None  # never echo the request: it carries a key
    if r.status_code == 429 or r.status_code >= 500:
        raise Unreachable()
    return r


def sign_in(email: str, password: str) -> str:
    """The Supabase user id when the password is right."""
    r = _post("/auth/v1/token", _env("SUPABASE_PUBLISHABLE_KEY"),
              {"email": email.strip().lower(), "password": password}, {"grant_type": "password"})
    if r.status_code != 200:
        raise AccountError("Wrong email or password.")
    return r.json()["user"]["id"]


def create_user(email: str, password: str, name: str) -> str:
    """A new account, already confirmed (no email step). The user id."""
    r = _post("/auth/v1/admin/users", _env("SUPABASE_SECRET_KEY"),
              {"email": email.strip().lower(), "password": password, "email_confirm": True,
               "user_metadata": {"name": name}})
    if r.status_code in (200, 201):
        return r.json()["id"]
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if body.get("error_code") == "email_exists" or "already" in str(body.get("msg", body)).lower():
        raise AccountError(TAKEN)
    raise AccountError("Could not create the account. Check the email and password.")


def ensure_demo_user() -> None:
    """The demo login exists in Supabase with the password the auth page shows."""
    email, password = demo_email(), demo_password()
    try:
        sign_in(email, password)
    except Unreachable:
        raise
    except AccountError:
        try:
            create_user(email, password, "Demo CA")
        except AccountError as e:
            if str(e) == TAKEN:  # it exists with another password: say so, never guess
                log.warning("The demo login %s exists in Supabase with a different password.", email)
            else:
                raise


if __name__ == "__main__":
    from gstagent import llm

    llm.load_dotenv()
    if not configured():
        raise SystemExit("Supabase is not set up: add its three values to .env.")
    ensure_demo_user()
    print(f"Demo login ready: {demo_email()}")
