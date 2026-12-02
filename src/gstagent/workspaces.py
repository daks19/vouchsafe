"""The real product: CAs sign in and each sees only their own clients. Every client has its own workspace (the
dashboard's `make_app` in real mode) with its own saved cases and its own simulated portal.

    uv run python -m gstagent.dashboard --real          # http://localhost:8000, data in var/

Requests to /api/w/<client id>/... go to that client's workspace, only for the CA the client belongs to.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gstagent import data
from gstagent.accounts import SESSION_DAYS, AccountError, Store, Throttle
from gstagent.mock_gstn.app import make_portal

COOKIE = "vs_session"
SAMPLE_NAME = "Sri Lakshmi Agro Traders (sample)"


class SignUp(BaseModel):
    email: str
    name: str
    password: str


class SignIn(BaseModel):
    email: str
    password: str


def make_real_app(var: Path, workspace: Callable[..., FastAPI]) -> FastAPI:
    """`var` holds the accounts database and one cases database per client. `workspace(**kw)` builds a client's
    workspace (the dashboard's `make_app` with the run's settings)."""
    var.mkdir(parents=True, exist_ok=True)
    store, throttle = Store(var / "accounts.db"), Throttle()
    spaces: dict[int, FastAPI] = {}
    spaces_lock = threading.Lock()

    def space_for(client: dict) -> FastAPI:
        with spaces_lock:
            if client["id"] not in spaces:
                spaces[client["id"]] = workspace(mode="real", db=str(var / f"client-{client['id']}.db"),
                                                 portal_app=make_portal(),
                                                 lang=data.load_profile().preferred_language)
            return spaces[client["id"]]

    def signed_in(request: Request) -> dict:
        user = store.user_for(request.cookies.get(COOKIE))
        if user is None:
            raise HTTPException(401, "Please sign in.")
        return user

    def start_session(request: Request, response: Response, user_id: int) -> dict:
        https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie(COOKIE, store.new_session(user_id), max_age=SESSION_DAYS * 86400, httponly=True,
                            samesite="lax", secure=https)
        return {"ok": True}

    app = FastAPI(title="Vouchsafe")

    @app.exception_handler(AccountError)
    async def account_error(request: Request, e: AccountError):
        return JSONResponse({"detail": str(e)}, status_code=400)

    @app.get("/api/mode")
    def get_mode():
        return {"mode": "real"}

    @app.post("/api/auth/signup")
    def sign_up(body: SignUp, request: Request, response: Response):
        return start_session(request, response, store.sign_up(body.email, body.name, body.password))

    @app.post("/api/auth/signin")
    def sign_in(body: SignIn, request: Request, response: Response):
        throttle.check(body.email)
        try:
            uid = store.sign_in(body.email, body.password)
        except AccountError:
            throttle.failure(body.email)
            raise
        return start_session(request, response, uid)

    @app.post("/api/auth/signout")
    def sign_out(request: Request, response: Response):
        store.end_session(request.cookies.get(COOKIE))
        response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.get("/api/me")
    def me(request: Request):
        return signed_in(request)

    @app.get("/api/clients")
    def clients(request: Request):
        return store.clients_of(signed_in(request)["id"])

    @app.post("/api/clients/sample")
    def add_sample(request: Request):
        """A client made from the sample data, so a new CA can try every step before adding real clients."""
        user = signed_in(request)
        cid = store.add_client(user["id"], SAMPLE_NAME, "sample")
        return store.client_of(user["id"], cid)

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="page")

    async def router(scope, receive, send):
        """/api/w/<client id>/<rest> -> that client's workspace at /api/<rest>, for its own CA only."""
        if scope["type"] != "http" or not scope["path"].startswith("/api/w/"):
            return await app(scope, receive, send)
        _, _, _, cid, *rest = scope["path"].split("/", 4)
        user = store.user_for(Request(scope).cookies.get(COOKIE))
        client = store.client_of(user["id"], int(cid)) if user and cid.isdigit() else None
        if client is None:  # signed out, or not this CA's client: never say which
            status, detail = (401, "Please sign in.") if user is None else (404, "No such client.")
            return await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
        raw = scope.get("raw_path") or scope["path"].encode()
        sub = dict(scope, path="/api/" + (rest[0] if rest else ""),
                   raw_path=b"/api/" + (raw.split(b"/", 4)[4] if raw.count(b"/") >= 4 else b""))
        await space_for(client)(sub, receive, send)

    router.app = app  # for tests and the launcher
    router.store = store
    return router
