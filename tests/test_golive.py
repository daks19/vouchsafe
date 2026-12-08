"""Going live: the product runs on a server only invite-only and with a paid AI key; backups are complete and pruned."""

import sqlite3
import tarfile
from datetime import datetime

import pytest

from gstagent import backup, dashboard


@pytest.fixture
def no_dotenv(monkeypatch):
    monkeypatch.setattr(dashboard.llm, "load_dotenv", lambda: None)  # only the test's environment counts
    for name in ("SIGNUP_CODES", "PAID_LLM", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_the_product_on_a_public_host_needs_invite_codes(no_dotenv, capsys):
    with pytest.raises(SystemExit):
        dashboard.main(["--real", "--host", "0.0.0.0"])
    assert "invite-only" in capsys.readouterr().err


def test_the_product_on_a_public_host_needs_a_paid_key_for_ai(no_dotenv, capsys):
    no_dotenv.setenv("SIGNUP_CODES", "abc")
    with pytest.raises(SystemExit):
        dashboard.main(["--real", "--host", "0.0.0.0", "--live"])
    assert "paid AI key" in capsys.readouterr().err


def test_the_product_starts_when_both_hold(no_dotenv):
    no_dotenv.setenv("SIGNUP_CODES", "abc")
    no_dotenv.setenv("PAID_LLM", "yes")
    started = {}
    no_dotenv.setattr(dashboard.uvicorn, "run", lambda app, **kw: started.update(kw))
    assert dashboard.main(["--real", "--host", "0.0.0.0", "--live", "--var", "/tmp/vs-test-var"]) == 0
    assert started["host"] == "0.0.0.0" and started["proxy_headers"] is True


def test_the_demo_on_a_public_host_still_refuses_keys(no_dotenv):
    with pytest.raises(SystemExit):
        dashboard.main(["--host", "0.0.0.0", "--live"])


def test_a_backup_holds_every_file_and_a_consistent_database(tmp_path):
    var = tmp_path / "var"
    (var / "clients" / "1").mkdir(parents=True)
    (var / "clients" / "1" / "books.csv").write_text("a,b\n")
    db = sqlite3.connect(var / "accounts.db")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE users (id INTEGER)")
    db.execute("INSERT INTO users VALUES (7)")
    db.commit()  # still open, with a WAL file beside it: like a running server
    out = backup.backup(var, tmp_path / "backups", now=datetime(2026, 12, 8, 21, 0))
    db.close()
    with tarfile.open(out) as tar:
        names = tar.getnames()
        tar.extractall(tmp_path / "restored", filter="data")
    assert "var/clients/1/books.csv" in names and not any(n.endswith(("-wal", "-shm")) for n in names)
    restored = sqlite3.connect(tmp_path / "restored" / "var" / "accounts.db")
    assert restored.execute("SELECT id FROM users").fetchall() == [(7,)]


def test_only_the_newest_backups_are_kept(tmp_path):
    var = tmp_path / "var"
    var.mkdir()
    (var / "x.json").write_text("{}")
    for day in range(1, 6):
        backup.backup(var, tmp_path / "b", keep=3, now=datetime(2026, 12, day))
    assert [p.name for p in sorted((tmp_path / "b").glob("*.tar.gz"))] == [
        "vouchsafe-20261203-000000.tar.gz", "vouchsafe-20261204-000000.tar.gz", "vouchsafe-20261205-000000.tar.gz"]


def test_a_missing_data_folder_is_an_error_not_an_empty_backup(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup.backup(tmp_path / "nope", tmp_path / "b")
