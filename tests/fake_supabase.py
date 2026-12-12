"""An offline stand-in for the two Supabase Auth calls Vouchsafe makes."""

import json

import httpx
import pytest

from gstagent import supa


class FakeSupabase:
    def __init__(self):
        self.users: dict[str, str] = {}  # email -> password
        self.down = False
        self.calls: list[tuple[str, str]] = []  # (path, apikey header)
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.url.path, request.headers.get("apikey", "")))
        if self.down:
            return httpx.Response(503, json={"msg": "down"})
        body = json.loads(request.content or b"{}")
        email, password = body.get("email", ""), body.get("password", "")
        if request.url.path == "/auth/v1/token":
            if self.users.get(email) != password or email not in self.users:
                return httpx.Response(400, json={"error_code": "invalid_credentials"})
            return httpx.Response(200, json={"user": {"id": f"u-{email}"}})
        if request.url.path == "/auth/v1/admin/users":
            if email in self.users:
                return httpx.Response(422, json={"error_code": "email_exists"})
            self.users[email] = password
            return httpx.Response(200, json={"id": f"u-{email}"})
        return httpx.Response(404)


@pytest.fixture
def supabase(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://fake.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_test")
    fake = FakeSupabase()
    monkeypatch.setattr(supa, "TRANSPORT", fake.transport)
    return fake
