"""Back up the product's data folder (accounts, clients' files, every client's cases) into one dated archive.

    uv run python -m gstagent.backup var backups [--keep 14]

SQLite files are copied with SQLite's own backup API, so a copy taken while the server runs is consistent; every
other file is copied as is. Only the newest `--keep` archives are kept. Restore: stop the server, unpack the archive
over an empty `var` folder, start the server.
"""

from __future__ import annotations

import argparse
import sqlite3
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

DB_SUFFIX = ".db"
SKIP = ("-wal", "-shm")  # SQLite's working files: the .db copy already contains what they hold


def backup(var: Path, out: Path, keep: int = 14, now: datetime | None = None) -> Path:
    """Write `out/vouchsafe-<time>.tar.gz` from `var` and delete all but the newest `keep` archives."""
    if not var.is_dir():
        raise FileNotFoundError(f"no data folder at {var}")
    out.mkdir(parents=True, exist_ok=True)
    name = f"vouchsafe-{(now or datetime.now()):%Y%m%d-%H%M%S}.tar.gz"
    with tempfile.TemporaryDirectory() as tmp:
        snap = Path(tmp) / "var"
        for f in sorted(var.rglob("*")):
            rel = f.relative_to(var)
            if f.is_dir() or f.name.endswith(SKIP):
                continue
            dest = snap / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix == DB_SUFFIX:
                src, dst = sqlite3.connect(f), sqlite3.connect(dest)
                with dst:
                    src.backup(dst)
                src.close()
                dst.close()
            else:
                dest.write_bytes(f.read_bytes())
        partial = out / (name + ".part")  # a half-written archive never looks like a good one
        with tarfile.open(partial, "w:gz") as tar:
            tar.add(snap, arcname="var")
        partial.rename(out / name)
    for old in sorted(out.glob("vouchsafe-*.tar.gz"))[:-keep]:
        old.unlink()
    return out / name


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("var", type=Path, help="the server's data folder (--var)")
    ap.add_argument("out", type=Path, help="where archives go")
    ap.add_argument("--keep", type=int, default=14, help="how many archives to keep")
    a = ap.parse_args(argv)
    print(backup(a.var, a.out, a.keep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
