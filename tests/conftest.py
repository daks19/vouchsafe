import pytest

from fake_supabase import supabase  # noqa: F401  (the fixture, for every test file)


@pytest.fixture(autouse=True)
def no_real_supabase(monkeypatch):
    """A developer's .env must never make a test call the real project."""
    for k in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY", "DEMO_LOGIN_EMAIL",
              "DEMO_LOGIN_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
