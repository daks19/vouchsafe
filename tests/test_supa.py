"""The Supabase Auth client, against an offline fake."""

import pytest

from gstagent import supa
from gstagent.accounts import AccountError


def test_not_configured_without_all_three_keys(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    assert not supa.configured()


def test_sign_in_checks_the_password(supabase):
    supabase.users["a@ca.in"] = "longpass1"
    assert supa.sign_in("a@ca.in", "longpass1")
    with pytest.raises(AccountError) as e:
        supa.sign_in("a@ca.in", "nope")
    assert str(e.value) == "Wrong email or password."


def test_create_user_refuses_a_taken_email(supabase):
    assert supa.create_user("a@ca.in", "longpass1", "CA")
    assert supabase.users["a@ca.in"] == "longpass1"
    with pytest.raises(AccountError) as e:
        supa.create_user("a@ca.in", "longpass1", "CA")
    assert str(e.value) == "An account with this email already exists. Sign in instead."


def test_down_is_a_plain_message_without_keys(supabase):
    supabase.down = True
    with pytest.raises(supa.Unreachable) as e:
        supa.sign_in("a@ca.in", "longpass1")
    assert "sb_secret" not in str(e.value) and "sb_publishable" not in str(e.value)


def test_secret_key_only_on_admin_calls(supabase):
    supa.create_user("a@ca.in", "longpass1", "CA")
    supa.sign_in("a@ca.in", "longpass1")
    keys = dict(supabase.calls)
    assert keys["/auth/v1/token"] == "sb_publishable_test"
    assert keys["/auth/v1/admin/users"] == "sb_secret_test"


def test_demo_email_is_normalised(monkeypatch):
    assert supa.demo_email() == "demo@vouchsafe.app"
    monkeypatch.setenv("DEMO_LOGIN_EMAIL", " Demo@Vouchsafe.app ")
    assert supa.is_demo("demo@vouchsafe.APP ")


def test_ensure_demo_user_creates_it_once(supabase, monkeypatch):
    monkeypatch.setenv("DEMO_LOGIN_PASSWORD", "demopass1")
    supa.ensure_demo_user()
    supa.ensure_demo_user()
    assert supabase.users == {"demo@vouchsafe.app": "demopass1"}
