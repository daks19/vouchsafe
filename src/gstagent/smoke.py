"""Smoke test for a deployed Vouchsafe: is it up, and does it answer as it should?

    uv run python -m gstagent.smoke https://vouchsafe-demo.onrender.com

Prints OK, or each problem found; exits 1 on any problem.
"""

from __future__ import annotations

import sys
from typing import Callable

import httpx

TIMEOUT = 60  # seconds: the free host sleeps when idle, and its first answer can take most of a minute


def check(base_url: str, get: Callable[..., httpx.Response] = httpx.get) -> list[str]:
    """The problems found on the site at base_url; an empty list means healthy."""
    base = base_url.rstrip("/")

    def fetch(path: str) -> httpx.Response:
        return get(base + path, timeout=TIMEOUT)

    def answered(r: httpx.Response, what: str, want: int = 200) -> str | None:
        return None if r.status_code == want else f"{what} answered {r.status_code}, not {want}."

    def json_of(r: httpx.Response):
        try:
            return r.json()
        except ValueError:
            return None

    problems: list[str] = []
    try:
        page = fetch("/")
        if p := answered(page, "The home page (/)"):
            problems.append(p)
        elif "text/html" not in page.headers.get("content-type", ""):
            problems.append("The home page (/) is not a web page. Check that the frontend was built.")

        r = fetch("/api/mode")
        mode = (json_of(r) or {}).get("mode") if r.status_code == 200 else None
        if p := answered(r, "The mode check (/api/mode)"):
            return problems + [p]
        if mode not in ("demo", "real"):
            return problems + [f"The mode check (/api/mode) says {mode!r}, not 'demo' or 'real'."]

        if mode == "demo":
            r = fetch("/api/cases")
            cases = (json_of(r) or {}).get("cases") if r.status_code == 200 else None
            if p := answered(r, "The case list (/api/cases)"):
                problems.append(p)
            elif not (isinstance(cases, list) and cases):
                problems.append("The demo has no cases (/api/cases). Press Reset scenario, or restart the site.")
        elif p := answered(fetch("/api/me"), "Signed out, /api/me", want=401):
            problems.append(p + " Anyone could get in without signing in.")
    except httpx.HTTPError as e:
        problems.append(f"{base} did not answer ({type(e).__name__}). Check the address and that the site is running.")
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: uv run python -m gstagent.smoke <site address>, for example https://vouchsafe-demo.onrender.com")
        return 2
    problems = check(args[0])
    print("\n".join(problems) if problems else "OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
