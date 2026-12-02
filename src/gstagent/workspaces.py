"""The real product: CAs sign in and each sees only their own clients. Every client has its own workspace (the
dashboard's `make_app` in real mode) with its own saved cases and its own simulated portal.

    uv run python -m gstagent.dashboard --real          # http://localhost:8000, data in var/

Requests to /api/w/<client id>/... go to that client's workspace, only for the CA the client belongs to.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gstagent import data, gstin, language
from gstagent.accounts import SESSION_DAYS, AccountError, Store, Throttle
from gstagent.mock_gstn.app import make_portal
from gstagent.uploads import UploadError, read_gstr2b, read_purchase_register

COOKIE = "vs_session"
SAMPLE_NAME = "Sri Lakshmi Agro Traders (sample)"
MAX_UPLOAD = 20_000_000
SCHEMES = ("regular_monthly", "regular_qrmp")


class SignUp(BaseModel):
    email: str
    name: str
    password: str


class SignIn(BaseModel):
    email: str
    password: str


class NewClient(BaseModel):
    trade_name: str
    gstin: str
    period: str      # the GSTR-2B month to check, MMYYYY
    language: str    # the language the shop speaks
    receiver: str    # who receives goods at the shop (asked about bills the shop doesn't have)
    scheme: str = "regular_monthly"


def make_real_app(var: Path, workspace: Callable[..., FastAPI]) -> FastAPI:
    """`var` holds the accounts database and one cases database per client. `workspace(**kw)` builds a client's
    workspace (the dashboard's `make_app` with the run's settings)."""
    var.mkdir(parents=True, exist_ok=True)
    store, throttle = Store(var / "accounts.db"), Throttle()
    spaces: dict[int, FastAPI] = {}
    spaces_lock = threading.Lock()

    def shop_of(client: dict) -> data.Shop:
        return data.SAMPLE if client["kind"] == "sample" else data.Shop(var / "clients" / str(client["id"]))

    def space_for(client: dict) -> FastAPI:
        with spaces_lock:
            if client["id"] not in spaces:
                shop = shop_of(client)
                spaces[client["id"]] = workspace(mode="real", db=str(var / f"client-{client['id']}.db"),
                                                 portal_app=make_portal(shop), shop=shop,
                                                 lang=shop.profile.preferred_language)
            return spaces[client["id"]]

    def start_over(client: dict) -> None:
        """New files: the client's cases are opened again from them (the old ones are dropped)."""
        with spaces_lock:
            old = spaces.pop(client["id"], None)
            if old is not None:
                old.state.scenario["agent"].close()
            (var / f"client-{client['id']}.db").unlink(missing_ok=True)

    def summary(client: dict) -> dict:
        if client["kind"] == "sample":
            return {**client, "ready": True, "period": data.SAMPLE.period, "files": {"gstr2b": True, "books": True}}
        shop = shop_of(client)
        return {**client, "ready": shop.ready(), "period": shop.period,
                "files": {"gstr2b": shop.gstr2b_file().exists(), "books": (shop.dir / "books.csv").exists()}}

    def own_client(request: Request, client_id: int) -> dict:
        client = store.client_of(signed_in(request)["id"], client_id)
        if client is None:
            raise HTTPException(404, "No such client.")
        if client["kind"] == "sample":
            raise HTTPException(409, "The sample client's files can't be changed. Add your own client.")
        return client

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
        return [summary(c) for c in store.clients_of(signed_in(request)["id"])]

    @app.post("/api/clients")
    def add_client(body: NewClient, request: Request):
        """A real client: their business details now; their GSTR-2B and purchase register are uploaded next."""
        user = signed_in(request)
        g = gstin.check(body.gstin)
        if not body.trade_name.strip():
            raise AccountError("Enter the client's business name.")
        if not (g.valid and not g.repaired):
            raise AccountError("That GSTIN isn't valid. Check it on the client's registration certificate.")
        if not re.fullmatch(r"(0[1-9]|1[0-2])20\d\d", body.period):
            raise AccountError("Pick the GSTR-2B month to check.")
        if body.language not in language.LANGUAGES or body.scheme not in SCHEMES:
            raise AccountError("Pick a language and a filing type from the list.")
        if not body.receiver.strip():
            raise AccountError("Enter who receives goods at the shop (a name and role, e.g. Manju, store keeper).")
        cid = store.add_client(user["id"], body.trade_name.strip(), "client")
        folder = var / "clients" / str(cid)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "profile.json").write_text(json.dumps({
            "gstin": g.gstin, "legal_name": body.trade_name.strip(), "trade_name": body.trade_name.strip(),
            "state_code": g.state_code, "scheme": body.scheme, "holder_type": g.holder_type,
            "prior_year_turnover": "0", "preferred_language": body.language}, indent=2))
        (folder / "scenario.json").write_text(json.dumps({"period": body.period, "receiver": body.receiver.strip()}))
        return summary(store.client_of(user["id"], cid))

    @app.put("/api/clients/{client_id}/gstr2b")
    async def upload_gstr2b(client_id: int, request: Request):
        client = own_client(request, client_id)
        shop, raw = shop_of(client), await request.body()
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "That file is over 20 MB.")
        try:
            doc = read_gstr2b(raw, shop.profile.gstin, shop.period)
        except UploadError as e:
            raise HTTPException(422, str(e)) from None
        start_over(client)
        shop.gstr2b_file().write_text(json.dumps(doc))
        return summary(client)

    @app.put("/api/clients/{client_id}/books")
    async def upload_books(client_id: int, request: Request):
        client = own_client(request, client_id)
        raw = await request.body()
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "That file is over 20 MB.")
        try:
            text, n = read_purchase_register(raw)
        except UploadError as e:
            raise HTTPException(422, str(e)) from None
        start_over(client)
        (shop_of(client).dir / "books.csv").write_text(text)
        return {**summary(client), "bills": n}

    @app.post("/api/clients/sample")
    def add_sample(request: Request):
        """A client made from the sample data, so a new CA can try every step before adding real clients."""
        user = signed_in(request)
        cid = store.add_client(user["id"], SAMPLE_NAME, "sample")
        return summary(store.client_of(user["id"], cid))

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
        if not shop_of(client).ready():
            detail = "Upload this client's GSTR-2B and purchase register first."
            return await JSONResponse({"detail": detail}, status_code=409)(scope, receive, send)
        raw = scope.get("raw_path") or scope["path"].encode()
        sub = dict(scope, path="/api/" + (rest[0] if rest else ""),
                   raw_path=b"/api/" + (raw.split(b"/", 4)[4] if raw.count(b"/") >= 4 else b""))
        await space_for(client)(sub, receive, send)

    router.app = app  # for tests and the launcher
    router.store = store
    return router
