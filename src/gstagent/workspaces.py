"""The real product: CAs sign in and each sees only their own clients. Every client has its own workspace (the
dashboard's `make_app` in real mode) with its own saved cases and its own simulated portal.

    uv run python -m gstagent.dashboard --real          # http://localhost:8000, data in var/

Requests to /api/w/<client id>/... go to that client's workspace, only for the CA the client belongs to.
"""

from __future__ import annotations

import hmac
import itertools
import json
from datetime import date
import logging
import os
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel

from gstagent import data, gstin, language, portfolio, supa
from gstagent import today as today_page
from gstagent.accounts import SESSION_DAYS, AccountError, Store, Throttle
from gstagent.agent.cases import CAFE_HELPER
from gstagent.channels import live, telegram
from gstagent.dashboard import ROLE_HEADER, USER_HEADER, PageFiles, proof, shop_only
from gstagent.mock_gstn.app import make_portal
from gstagent.practice import bill_read, bills, samples, start_up
from gstagent.uploads import UploadError, preview_gstr2b, preview_register, read_gstr2b, read_purchase_register

log = logging.getLogger("gstagent.workspaces")
COOKIE = "vs_session"
AS_COOKIE = "vs_as"  # practice demo only: the visitor tries their own practice as an assistant
# what an owner (read-only) may still POST: questions and calculations that change nothing
OWNER_POSTS = ("/api/transcribe", "/api/ask", "/api/rules/", "/api/eway/draft", "/api/audit/verify")
SAMPLE_NAME = "Sri Lakshmi Agro Traders (sample)"
MAX_UPLOAD = 20_000_000
SCHEMES = ("regular_monthly", "regular_qrmp")
# The public demo: each visitor gets a private copy of the sample practice (15 fictional clients, about 17 MB).
MAX_PRACTICES = 12     # live copies at once, within the demo host's memory; when full, the least recently clicked goes
IDLE = 2 * 3600        # a copy idle this long is dropped
PER_IP = 10            # new copies one address may start in a day
SPARE_AFTER = 90       # seconds after a visitor takes the spare copy before the next one is built
OWNER_READ_ONLY = "An owner's view is read-only: the CA and their assistants make changes."
FIXED = "The sample practice can't be changed."
clock = time.time
NO_PAID_KEY = ("This server has no paid AI key, and a real client's bills never go through a free AI tier. "
               "Put a paid key in .env with PAID_LLM=yes and restart.")


class SignUp(BaseModel):
    email: str
    name: str
    password: str
    code: str = ""   # invite code, when the server asks for one (SIGNUP_CODES)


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


class Member(BaseModel):
    email: str
    role: str                     # assistant | owner
    client_id: int | None = None  # the one client an owner sees


class ActAs(BaseModel):
    role: str  # ca | assistant


class Cancelled(BaseModel):
    gstin: str
    effective_from: date  # the date the cancellation counts from, as the GST portal shows it


def person_of(case_id: str, to: str, ctin: str | None) -> str:
    """Who a case's message is for: the shop's goods receiver (or the café helper), a supplier, or the owner."""
    if to == "owner" or case_id.startswith("W4:"):  # a credit note's question is the owner's (their discount, their return)
        return "owner"
    if case_id.startswith("W1:"):
        return "cafe" if to == CAFE_HELPER else "receiver"
    return f"supplier:{ctin}"


def without_first_paint(page: str) -> str:
    """index.html without the landing's top that it draws before any script (between its first-paint markers)."""
    return re.sub(r"<!-- first-paint:.*?<!-- /first-paint -->", '<div id="root"></div>', page, count=1, flags=re.S)


def make_real_app(var: Path, workspace: Callable[..., FastAPI], channel: str = "none", tg=telegram,
                  ai: bool = False, paid: bool = False, practice: list[dict] | None = None,
                  sample_lang: str | None = None, warm: bool = False, own: bool = False) -> FastAPI:
    """`var` holds the accounts database and one cases database per client. `workspace(**kw)` builds a client's
    workspace (the dashboard's `make_app` with the run's settings). With `channel="telegram"` each person linked to a
    client gets that client's messages in their own chat; `tg` is the Telegram module (a fake in tests). `ai` says the
    workspaces call an AI service; then a real client's cases open only with a `paid` key (free tiers may train on
    the data). The sample client is fictional and may use any tier.

    With `practice` (the specs in data/synthetic/practice.json) this is the public demo instead: no sign-up, and each
    visitor gets their own copy of the sample practice, its workspaces in demo mode, each client started mid-month.
    `sample_lang` is the sample shop's language there; `warm` builds a new copy's workspaces in the background;
    `own` (local only) lets the visitor add their own client beside the sample ones."""
    var.mkdir(parents=True, exist_ok=True)
    store, throttle = Store(var / "accounts.db"), Throttle()
    spaces: dict[int, FastAPI] = {}
    spaces_lock = threading.Lock()
    building: dict[int, threading.Lock] = {}  # client id -> held while its workspace is built
    practice_lock = threading.Lock()  # the practice copies' bookkeeping below
    report_lock = threading.Lock()  # scenario.json is read, changed and written back
    specs = {s["slug"]: s for s in practice or []}
    visits: dict[int, dict] = {}  # practice copies: user id -> {"seen": time}
    starts: dict[str, list[float]] = {}  # address -> when it started copies today
    signups: dict[str, list[float]] = {}  # address -> when it made public accounts today
    asked: dict[tuple[int, str], int] = {}  # on stage: (client id, case id) -> order its question went to the phone
    order = itertools.count()

    def shop_of(client: dict) -> data.Shop:
        if client["kind"].startswith("practice:"):
            return data.Shop(data.DEFAULT_DIR / "clients" / client["kind"].removeprefix("practice:"))
        return data.SAMPLE if client["kind"] == "sample" else data.Shop(var / "clients" / str(client["id"]))

    def fictional(client: dict) -> bool:
        return client["kind"] == "sample" or client["kind"].startswith("practice:")

    def sender(client: dict) -> Callable[[dict], str] | None:
        """Approved messages go to the right person's linked chat, and only there."""
        if channel != "telegram":
            return None

        def send(item: dict) -> str:
            person = person_of(item.get("case_id", ""), item["to"], item.get("ctin"))
            chat = store.chat_for(client["id"], person)
            if chat is None:
                raise tg.TelegramError(f"{item['to']} hasn't linked Telegram yet. Share their link from this "
                                       "client's People page, then press Try again.")
            ids: list[int] = []
            how = live.deliver(item, tg, chat_id=chat, to=item["to"], sent=ids)
            if item.get("case_id"):
                store.remember_sent(chat, ids, client["id"], item["case_id"])
            return how
        return send

    def ai_ok(client: dict) -> bool:
        """A real client's cases go through an AI service only with a paid key; the sample is fictional."""
        return not ai or paid or fictional(client)

    def inbox_sender(client: dict):
        if channel != "telegram":
            return None
        def send(person: str, text: str) -> str:
            chat = store.chat_for(client["id"], person)
            if chat is None:
                raise tg.TelegramError("This person is no longer linked.")
            tg.send_text(text, chat_id=chat)
            return "Telegram text"
        return send

    def owner_phone(client: dict):
        """Ask this client's owner on their own linked chat, with buttons; None without Telegram."""
        if channel != "telegram":
            return None

        def ask(text: str, buttons: list[tuple[str, str]]) -> str:
            chat = store.chat_for(client["id"], "owner")
            if chat is None:
                raise tg.TelegramError("The owner hasn't linked Telegram yet. Share their link from the People page.")
            tg.send_buttons(text, buttons, chat)
            return "Telegram, the owner's chat"
        return ask

    def build(client: dict) -> FastAPI:
        shop = shop_of(client)
        if practice is None:
            return workspace(mode="real", db=str(var / f"client-{client['id']}.db"), portal_app=make_portal(shop),
                             shop=shop, send=sender(client), channel=channel, lang=shop.profile.preferred_language,
                             ask_owner=owner_phone(client), client_id=client["id"], phone_send=inbox_sender(client))
        lang = sample_lang if client["kind"] == "sample" and sample_lang else shop.profile.preferred_language
        on_stage = [False]  # the start-up's messages stay simulated; the presenter's go to the demo chat

        def send(item: dict, cid: int = client["id"]) -> str:
            if not on_stage[0]:
                return "simulated channel (start-up)"
            with spaces_lock:
                asked[(cid, item.get("case_id", ""))] = next(order)
            return shop_only(live.deliver)(item)
        ws = workspace(mode="demo", portal_app=make_portal(shop), shop=shop, lang=lang, channel=channel,
                       client_id=client["id"], send=send if channel == "telegram" else None)
        if (spec := specs.get(client["kind"].removeprefix("practice:"))) and "start" in spec:
            start_up(TestClient(ws), spec, lang)
        on_stage[0] = True
        return ws

    def space_for(client: dict) -> FastAPI:
        """A client's workspace, built on first use. Each client builds once, under its own lock, so other clients
        and other visitors carry on meanwhile."""
        if not ai_ok(client):  # every way in (pages, People, Telegram) builds the workspace here, and opening it
            raise HTTPException(403, NO_PAID_KEY)  # translates the first questions
        cid = client["id"]
        with spaces_lock:
            if (ws := spaces.get(cid)) is not None:
                return ws
            gate = building.setdefault(cid, threading.Lock())
        with gate:
            with spaces_lock:
                if (ws := spaces.get(cid)) is not None:
                    return ws
            ws = build(client)
            with spaces_lock:
                gone = practice is not None and store.client_by_id(cid) is None  # its copy was dropped meanwhile
                if not gone:
                    spaces[cid] = ws
            if gone:
                ws.state.scenario["agent"].close()
                raise HTTPException(404, "No such client.")
            return ws

    def refresh(client: dict, recheck: bool = False) -> None:
        """New files: the cases are worked out again from them. Each case keeps its history; a case no longer a
        mismatch is marked settled. With `recheck` (a GSTR-2B came in), a case waiting on its supplier looks at it at
        once; a new purchase register is no reason to count a portal check."""
        with spaces_lock:
            old = spaces.pop(client["id"], None)
            if old is not None:
                old.state.scenario["agent"].close()
        if not (recheck and shop_of(client).ready() and ai_ok(client)):
            if shop_of(client).ready() and ai_ok(client):
                space_for(client)  # open the cases now, so the next page load is quick
            return
        st = space_for(client).state
        with st.lock:
            for cid in st.scenario["cases"]:
                if (st.scenario["agent"].view(cid)["waiting"] or {}).get("type") == "event" \
                        and not st.scenario["cases"][cid].get("settled"):
                    try:
                        st.scenario["agent"].answer(cid, {"type": "files_uploaded"})
                    except Exception:  # noqa: BLE001 - one case failing must not lose the upload
                        log.exception("re-checking %s after an upload failed", cid)

    def summary(client: dict) -> dict:
        if fictional(client):
            return {**client, "ready": True, "period": shop_of(client).period, "files": {"gstr2b": True, "books": True}}
        shop = shop_of(client)
        return {**client, "ready": shop.ready(), "period": shop.period,
                "files": {"gstr2b": shop.gstr2b_file().exists(), "books": (shop.dir / "books.csv").exists()},
                "cancelled": [{"gstin": g, "effective_from": d} for g, d in shop.cancellations]}

    def own_client(request: Request, client_id: int, looking: bool = False) -> dict:
        """A client this person may change (`looking`: only check a file against it, which even the sample allows)."""
        client = store.client_of(signed_in(request)["id"], client_id)
        if client is None:
            raise HTTPException(404, "No such client.")
        if fictional(client) and not looking:
            raise HTTPException(409, "The sample client's files can't be changed. Add your own client.")
        if client["role"] == "owner":
            raise HTTPException(403, OWNER_READ_ONLY)
        return client

    def signed_in(request: Request) -> dict:
        user = store.user_for(request.cookies.get(COOKIE))
        if user is None:
            raise HTTPException(401, "Please sign in.")
        return user

    def touch(user_id: int) -> None:
        """A click (not a page's polling) keeps a practice copy."""
        with practice_lock:
            if (v := visits.get(user_id)) is not None:
                v["seen"] = clock()

    def day() -> date:
        """Today; in the sample practice, its fixed demo date."""
        return data.SAMPLE.today if practice is not None else date.today()

    def fixed() -> None:
        if practice is not None and not own:
            raise HTTPException(403, FIXED)

    def drop(user_id: int) -> None:
        """A practice copy goes: its workspaces closed, its visitor and clients deleted."""
        with practice_lock:
            visits.pop(user_id, None)
        for c in (c for c in store.clients_of(user_id) if c["role"] == "ca"):  # never a team client of another CA
            with spaces_lock:
                old = spaces.pop(c["id"], None)
                for k in [k for k in asked if k[0] == c["id"]]:  # questions of a copy that is gone
                    del asked[k]
            if old is not None:
                old.state.scenario["agent"].close()
        store.drop_user(user_id)

    def start_session(request: Request, response: Response, user_id: int) -> dict:
        https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie(COOKIE, store.new_session(user_id), max_age=SESSION_DAYS * 86400, httponly=True,
                            samesite="lax", secure=https)
        return {"ok": True}

    # --- Telegram: who is who, and incoming messages ------------------------------------------------------------
    def people(client: dict) -> list[dict]:
        """Everyone Vouchsafe may message for this client: the shop's goods receiver, the owner, the café helper,
        and each supplier with an open case."""
        shop = shop_of(client)
        rows = [("receiver", shop.receiver, "Answers whether goods arrived"),
                ("owner", f"Owner of {shop.profile.trade_name}", "Hears the read-back before filing"),
                ("cafe", CAFE_HELPER, "Checks in person when the shop can't answer")]
        if shop.ready() and ai_ok(client):
            seen = set()
            for c in space_for(client).state.scenario["cases"].values():
                f = c["facts"]
                if c["workflow"] == "W2" and f["ctin"] not in seen:
                    seen.add(f["ctin"])
                    rows.append((f"supplier:{f['ctin']}", f["supplier"], "Supplier asked to fix their filing"))
        linked = store.linked(client["id"])
        bot = tg.bot_username() if channel == "telegram" else None
        return [{"person": p, "label": label, "role": role, "linked": p in linked,
                 "link": f"https://t.me/{bot}?start={store.invite(client['id'], p, label)}" if bot and p not in linked
                 else None} for p, label, role in rows]

    def say(chat: str, text: str) -> None:
        try:
            tg.send_text(text, chat)
        except tg.TelegramError:
            log.exception("could not answer chat %s", chat)

    def waiting_on(client_id: int, person: str) -> list[str]:
        """The cases of this client waiting for a reply from this person."""
        client = store.client_by_id(client_id)
        if client is None or not shop_of(client).ready() or not ai_ok(client):
            return []
        st = space_for(client).state.scenario
        out = []
        for cid in st["cases"]:
            if st["cases"][cid].get("settled"):
                continue
            v = st["agent"].view(cid)
            if (v["waiting"] or {}).get("type") == "reply" and \
                    person_of(cid, (v["facts"] or {}).get("to", ""), (v["facts"] or {}).get("ctin")) == person:
                out.append(cid)
        return out

    def on_message(m: dict) -> None:
        """A Telegram message: a link being used, or a reply to the right case."""
        chat = m["from"]
        if m["type"] == "button":  # the owner tapped Send / Don't send: only the client's own owner chat counts
            _, cid_s, rest = (m["data"].split(":", 2) + ["", ""])[:3]
            token, _, yes = rest.partition(":")
            client = store.client_by_id(int(cid_s)) if cid_s.isdigit() else None
            if client is None or store.chat_for(client["id"], "owner") != chat or not ai_ok(client):
                note = "This button isn't for this chat."
            else:
                note = space_for(client).state.on_button(token, yes == "y")
            try:
                tg.answer_button(m["callback_id"], note)
            except tg.TelegramError:
                log.exception("could not answer a button tap")
            return None
        if m["type"] == "text" and m["text"].startswith("/start"):
            token = m["text"].partition(" ")[2].strip()
            got = store.link(token, chat) if token else None
            if got is None:
                return say(chat, "This link isn't valid any more. Ask your accountant for a new one.")
            name = store.client_by_id(got["client_id"])["name"]
            return say(chat, f"Linked to {name} as: {got['label']}. Questions about bills will come to this chat; "
                             "you can answer by typing or by voice.")
        roles = store.roles_of(chat)
        if not roles:
            return say(chat, "This chat isn't linked to a business yet. Ask your accountant for your link.")
        waiting = [(r["client_id"], cid) for r in roles for cid in waiting_on(r["client_id"], r["person"])]
        swiped = store.case_of_message(chat, m["reply_to"]) if m.get("reply_to") else None
        if swiped:
            waiting = [(swiped["client_id"], swiped["case_id"])] if (swiped["client_id"], swiped["case_id"]) in waiting else []
            # A reply to a closed question must never be attributed to some other waiting invoice.
        if len(waiting) > 1:
            return say(chat, "Several questions are waiting for you. Swipe the one you are answering and reply to it.")
        if waiting:
            client_id, case_id = waiting[0]
            return space_for(store.client_by_id(client_id)).state.on_message(m, case_id)
        for r in (roles if len(roles) == 1 and not swiped else []):  # supplier note, never an ambiguous cross-client message
            c = store.client_by_id(r["client_id"])
            if not (r["person"].startswith("supplier:") and c and shop_of(c).ready() and ai_ok(c)):
                continue
            ws, ctin = space_for(c).state, r["person"].removeprefix("supplier:")
            for cid, case in ws.scenario["cases"].items():
                if case["workflow"] == "W2" and case["facts"]["ctin"] == ctin:
                    try:
                        if m["type"] not in ("text", "audio"):
                            break
                        said = live.heard(m, tg)
                    except live.ERRORS:
                        return say(chat, "Could not read the message. Please type it instead.")
                    ws.note(cid, "supplier.replied", f"{r['label']} wrote: {said}")
                    return say(chat, "Thank you. Your message is with the accountant.")
        if len(roles) == 1:
            r = roles[0]
            c = store.client_by_id(r["client_id"])
            if c and shop_of(c).ready() and ai_ok(c) and space_for(c).state.phone_inbox(r["person"], r["label"], m, reader=lambda item: live.heard(item, tg)):
                return say(chat, "Your message is in the accountant's inbox.")
        say(chat, "Nothing is waiting for your answer. If linked to several businesses, contact your accountant directly.")

    def on_stage(m: dict) -> None:
        """The sample practice on stage: the phone is the one demo chat. An owner's tap goes to its client; a reply
        goes to the case, in any client, whose question went out last."""
        if m["type"] == "button":
            _, cid_s, rest = (m["data"].split(":", 2) + ["", ""])[:3]
            token, _, yes = rest.partition(":")
            client = store.client_by_id(int(cid_s)) if cid_s.isdigit() else None
            note = space_for(client).state.on_button(token, yes == "y") if client else "This button isn't for this chat."
            try:
                tg.answer_button(m["callback_id"], note)
            except tg.TelegramError:
                log.exception("could not answer a button tap")
            return
        with spaces_lock:
            opened = list(spaces.items())
        waiting = []  # (order its question went to the phone, workspace, case)
        for client_id, ws in opened:
            st = ws.state.scenario
            with ws.state.lock:
                for cid in st["cases"]:
                    if (client_id, cid) in asked and (st["agent"].view(cid)["waiting"] or {}).get("type") == "reply":
                        waiting.append((asked[(client_id, cid)], ws, cid))
        if not waiting:
            log.info("Telegram message with no case waiting for a reply: ignored")
            return
        _, ws, cid = max(waiting, key=lambda x: x[0])
        ws.state.on_message(m, cid)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if practice is not None and supa.configured() and not supa.demo_password():
            log.error("DEMO_LOGIN_PASSWORD is empty: nobody can sign in with the demo login.")
        if practice is not None and supa.configured():  # the demo login exists in Supabase; a failure only logs
            def demo_user():
                try:
                    supa.ensure_demo_user()
                except AccountError as e:
                    log.warning("Demo login not made in Supabase: %s", e)
            threading.Thread(target=demo_user, daemon=True).start()
        if practice is not None and warm:  # the first visitor after a restart gets a copy already built
            threading.Thread(target=make_spare, daemon=True).start()
            threading.Thread(target=lambda: (samples(), bills()), daemon=True).start()  # the landing's questions and bills: seconds to build, once
        if channel == "telegram" and practice is not None:
            threading.Thread(target=tg.poll, args=(on_stage,), daemon=True).start()  # the demo chat only
        elif channel == "telegram":
            threading.Thread(target=tg.poll, args=(on_message,), kwargs={"everyone": True}, daemon=True).start()
        yield

    app = FastAPI(title="Vouchsafe", lifespan=lifespan)


    @app.exception_handler(AccountError)
    async def account_error(request: Request, e: AccountError):
        return JSONResponse({"detail": str(e)}, status_code=503 if isinstance(e, supa.Unreachable) else 400)

    app.get("/api/proof")(proof)  # the same for every client, and public: no sign-in

    @app.get("/api/mode")
    def get_mode():
        if practice is not None:
            return {"mode": "real", "sample": True, "signup_code": False, "lang": sample_lang,  # the stage's language
                    "demo_login": {"email": supa.demo_email(), "password": supa.demo_password()},  # public on purpose
                    "signup_open": supa.configured(), **({"own": True} if own else {})}  # own: the visitor adds a client
        return {"mode": "real", "signup_code": bool(os.environ.get("SIGNUP_CODES", "").strip())}

    @app.post("/api/demo/start")
    def demo_start(request: Request, response: Response):
        """The public demo: a private copy of the sample practice for this visitor, signed in."""
        if practice is None:
            raise HTTPException(404, "Not found")
        return start_session(request, response, new_practice(request))

    def new_practice(request: Request) -> int:
        """A private copy of the sample practice (the user id of its visitor), within the per-address limit."""
        now = clock()
        # behind the host's proxy every visitor shares its address: the first X-Forwarded-For entry is the visitor
        ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or getattr(request.client, "host", "")
        with practice_lock:
            recent = starts[ip] = [t for t in starts.get(ip, []) if now - t < 86400]
            if len(recent) >= PER_IP:
                raise HTTPException(429, "You have started several demo practices today. Keep using the last one, "
                                         "or try again tomorrow.")
            recent.append(now)
            old = [u for u, v in visits.items() if now - v["seen"] > IDLE]
            # never "busy": when full, the copy clicked least recently makes room (its visitor gets a fresh one)
            by_click = sorted((u for u in visits if u not in old), key=lambda u: visits[u]["seen"])
            old += by_click[:max(0, len(by_click) - MAX_PRACTICES + 1)]
            uid, spare["uid"] = spare["uid"], None  # the spare copy: built (or being built) before anyone asked
            took_spare = uid is not None
            uid = uid if took_spare else new_copy()
            visits[uid] = {"seen": now}
        for u in old:
            drop(u)
        if took_spare:
            spare_ready.clear()
            later = threading.Timer(SPARE_AFTER, make_spare)  # not at once: this visitor's first clicks come first
            later.daemon = True
            later.start()
        elif warm:  # the first page then opens at once
            threading.Thread(target=warm_up, args=(uid,), daemon=True).start()
        return uid

    spare: dict = {"uid": None}  # a practice copy no visitor has yet
    spare_ready = threading.Event()  # set once the spare's 15 clients are built

    def new_copy() -> int:
        uid = store.add_visitor("Demo CA practice")
        for spec in practice:
            store.add_client(uid, spec["trade_name"], "sample" if "folder" in spec else f"practice:{spec['slug']}")
        return uid

    def make_spare() -> None:
        uid = new_copy()
        with practice_lock:
            spare["uid"] = uid
        warm_up(uid)
        spare_ready.set()

    def warm_up(uid: int) -> None:
        for c in store.clients_of(uid):
            try:
                space_for(c)
            except HTTPException:  # the copy was dropped meanwhile
                return

    @app.get("/api/demo/samples")
    def demo_samples():
        """The landing page's phone: a real first question in each language, from a client served in it."""
        if practice is None:
            raise HTTPException(404, "Not found")
        return samples()

    @app.get("/api/demo/bills")
    def demo_bills():
        """The landing's other two bills: one the supplier must fix, one supplier whose registration was cancelled."""
        if practice is None:
            raise HTTPException(404, "Not found")
        return bills()

    @app.get("/api/demo/bill-read")
    def demo_bill_read():
        """The landing's example of a bill photo, read by the AI (a recorded reply)."""
        if practice is None:
            raise HTTPException(404, "Not found")
        return bill_read()

    @app.post("/api/demo/reset")
    def demo_reset(request: Request):
        """Every client of this visitor's practice back to how it started."""
        if practice is None:
            raise HTTPException(404, "Not found")
        user = signed_in(request)
        touch(user["id"])
        for c in store.clients_of(user["id"]):
            with spaces_lock:
                old = spaces.pop(c["id"], None)
                for k in [k for k in asked if k[0] == c["id"]]:  # questions of a copy that is gone
                    del asked[k]
            if old is not None:
                old.state.scenario["agent"].close()
        return {"ok": True}

    @app.post("/api/auth/signup")
    def sign_up(body: SignUp, request: Request, response: Response):
        if practice is not None:  # the public site makes the account only; the practice is switched on by the team
            if not supa.configured():
                fixed()
            if supa.is_demo(body.email):
                raise AccountError(supa.TAKEN)
            store.check_sign_up(body.email, body.name, body.password, body.code)
            with practice_lock:  # each call makes a real account: the per-address limit the copies have
                now = clock()
                ip = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or getattr(request.client, "host", "")
                recent = signups[ip] = [t for t in signups.get(ip, []) if now - t < 86400]
                if len(recent) >= PER_IP:
                    raise HTTPException(429, "Too many accounts made from here today. Try again tomorrow.")
                recent.append(now)
            supa.create_user(body.email, body.password, body.name)
            return {"ok": True, "ready": True}
        if supa.configured():  # the password lives in Supabase; the local row only holds the practice
            store.check_sign_up(body.email, body.name, body.password, body.code)
            if store.user_id(body.email) is not None:  # an account from before Supabase: never re-claimed here
                raise AccountError(supa.TAKEN)
            try:
                supa.create_user(body.email, body.password, body.name)
            except AccountError as e:
                if str(e) != supa.TAKEN:
                    raise
                throttle.check(body.email)  # made on the public site: this invite turns it on, with its password
                try:
                    supa.sign_in(body.email, body.password)
                except AccountError as e2:
                    if not isinstance(e2, supa.Unreachable):
                        throttle.failure(body.email)
                    raise
        return start_session(request, response, store.sign_up(body.email, body.name, body.password, body.code))

    @app.post("/api/auth/signin")
    def sign_in(body: SignIn, request: Request, response: Response):
        demo_login = practice is not None and supa.is_demo(body.email)
        if demo_login:
            # a public password: compared here, never throttled (a stranger could lock everyone out) and never
            # sent to Supabase (its per-address limits and outages must not close the demo)
            if supa.configured() and not hmac.compare_digest(body.password, supa.demo_password() or "\0"):
                raise AccountError("Wrong email or password.")
            while True:
                user = store.user_for(request.cookies.get(COOKIE))
                uid = user["id"] if user is not None else None
                with practice_lock:
                    if uid in visits:
                        visits[uid]["in"] = True
                        break
                uid = new_practice(request)  # no live copy (never made, or dropped meanwhile)
                with practice_lock:
                    if uid in visits:
                        visits[uid]["in"] = True
                        break
            return start_session(request, response, uid)
        if practice is not None and not supa.configured():
            fixed()
        throttle.check(body.email)
        try:
            if practice is not None:
                supa.sign_in(body.email, body.password)
                return {"ok": True, "ready": True}
            if supa.configured():
                try:
                    supa.sign_in(body.email, body.password)
                except supa.Unreachable:
                    raise
                except AccountError:
                    uid = store.sign_in(body.email, body.password)  # an account from before Supabase: moves over now
                    try:
                        supa.create_user(body.email, body.password, "")
                    except AccountError:
                        pass
                else:
                    uid = store.user_id(body.email)
                    if uid is None:
                        raise AccountError(supa.READY)
            else:
                uid = store.sign_in(body.email, body.password)
        except AccountError as e:
            if not isinstance(e, supa.Unreachable) and str(e) != supa.READY:  # not the visitor's wrong tries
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
        user = signed_in(request)
        if practice is None:
            return user
        with practice_lock:
            return {**user, "demo_in": bool(visits.get(user["id"], {}).get("in"))}  # signed in with the demo login

    def my_clients(request: Request) -> tuple[list[dict], list]:
        """This CA's portfolio rows, and the cases of each client already opened since the server started. Never
        opens a workspace: that would send a real client's text to the AI just to list it."""
        rows, opened, today = [], [], day()  # one today for every row
        for c in store.clients_of(signed_in(request)["id"]):
            shop = shop_of(c)
            with spaces_lock:
                ws = spaces.get(c["id"])
            if ws is None and practice is not None and (fictional(c) or shop.ready()):  # a visitor's client: once its files are in
                ws = space_for(c)  # fictional and offline: open every client of the practice
            cases = None
            if ws is not None:
                with ws.state.lock:
                    cases = ws.state.today()
            rows.append(portfolio.row(c["name"], None if cases is None else [st for _, st, _ in cases],
                                      shop.profile.scheme.value, shop.profile.state_code, shop.period, today,
                                      None if cases is None else [v["workflow"] for v, _, _ in cases],
                                      client_id=c["id"], ready=shop.ready(), link=f"#case/{c['id']}/",
                                      language=sample_lang if c.get("kind") == "sample" and sample_lang
                                      else shop.profile.preferred_language))
            if cases is not None:
                opened.append((rows[-1], cases))
        return rows, opened

    @app.get("/api/portfolio")
    def my_portfolio(request: Request):
        """This CA's clients, needing you first, then by GSTR-3B date. Counts only clients already opened."""
        rows = portfolio.ranked(my_clients(request)[0])
        return {"today": day().isoformat(), "clients": rows, **portfolio.board(rows)}

    @app.get("/api/today")
    def my_today(request: Request):
        """This CA's morning across clients: what needs them, the next GSTR-3B dates, the latest replies."""
        rows, opened = my_clients(request)
        return today_page.build(portfolio.ranked(rows), opened, day())

    @app.get("/api/clients")
    def clients(request: Request):
        return [summary(c) for c in store.clients_of(signed_in(request)["id"])]

    @app.post("/api/clients")
    def add_client(body: NewClient, request: Request):
        """A real client: their business details now; their GSTR-2B and purchase register are uploaded next."""
        fixed()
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
    async def upload_gstr2b(client_id: int, request: Request, preview: bool = False):
        """With `preview`, what the file would load and nothing written; without, the file replaces the month's."""
        if not preview:
            fixed()
        client = own_client(request, client_id, preview)
        shop, raw = shop_of(client), await request.body()
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "That file is over 20 MB.")
        if preview:
            later_ok = shop.gstr2b_file().exists()
            out = preview_gstr2b(raw, shop.profile.gstin, shop.period, later_ok)
            replaces = out["ok"] and (shop.dir / f"gstr2b_{out['period']}.json").exists()
            return {**out, "replaces": replaces}
        try:
            doc = read_gstr2b(raw, shop.profile.gstin, shop.period, later_ok=shop.gstr2b_file().exists())
        except UploadError as e:
            raise HTTPException(422, str(e)) from None
        later = doc["data"]["rtnprd"] != shop.period  # a later month: where late-reported bills show up
        (shop.dir / f"gstr2b_{doc['data']['rtnprd']}.json").write_text(json.dumps(doc))
        refresh(client, recheck=True)
        return {**summary(client), "later": doc["data"]["rtnprd"] if later else None}

    @app.put("/api/clients/{client_id}/books")
    async def upload_books(client_id: int, request: Request, preview: bool = False):
        """With `preview`, the bills accepted and the rows skipped, nothing written; without, the register is loaded."""
        if not preview:
            fixed()
        client = own_client(request, client_id, preview)
        raw = await request.body()
        if len(raw) > MAX_UPLOAD:
            raise HTTPException(413, "That file is over 20 MB.")
        if preview:
            return {**preview_register(raw), "replaces": (shop_of(client).dir / "books.csv").exists()}
        try:
            text, n = read_purchase_register(raw)
        except UploadError as e:
            raise HTTPException(422, str(e)) from None
        (shop_of(client).dir / "books.csv").write_text(text)
        refresh(client)
        return {**summary(client), "bills": n}

    @app.post("/api/clients/{client_id}/cancelled")
    def report_cancelled(client_id: int, body: Cancelled, request: Request):
        """The CA saw on the GST portal that a supplier's registration was cancelled from a past date: a W3 case opens
        to keep the evidence for that supplier's bills. A report can't be taken back; the CA closes the case instead."""
        fixed()
        client = own_client(request, client_id)
        if not ai_ok(client):  # the case, and who reported it, could not be recorded
            raise HTTPException(403, NO_PAID_KEY)
        with report_lock:
            return report(client, body, request)

    def report(client: dict, body: Cancelled, request: Request) -> dict:
        shop, g = shop_of(client), gstin.check(body.gstin)
        if not shop.ready():
            raise AccountError("Upload this client's GSTR-2B and purchase register first.")
        if not (g.valid and not g.repaired):
            raise AccountError("That GSTIN isn't valid. Copy it from the supplier's bill or the GST portal.")
        if g.gstin == shop.profile.gstin:
            raise AccountError("That is this client's own GSTIN. Enter the supplier's.")
        if body.effective_from > date.today():
            raise AccountError("The cancellation date can't be in the future.")
        if any(c == g.gstin for c, _ in shop.cancellations):
            raise AccountError("This supplier is already reported. Its case is in the list.")
        mine = shop.books() + space_for(client).state.scenario["seen"]  # register and bill photos
        if not any(gstin.check(b.supplier_gstin_raw).gstin == g.gstin and b.invoice_date >= body.effective_from
                   for b in mine):
            raise AccountError("This client has no bills from that supplier dated on or after that day. "
                               "Check the GSTIN and the date.")
        f = shop.dir / "scenario.json"
        scenario = json.loads(f.read_text())
        scenario["cancelled_suppliers"] = [*scenario.get("cancelled_suppliers", []),
                                           [g.gstin, body.effective_from.isoformat()]]
        part = f.with_suffix(".part")  # written aside, then swapped in
        part.write_text(json.dumps(scenario))
        part.replace(f)
        refresh(client)  # the W3 case opens with the client's files
        who = signed_in(request)
        space_for(client).state.note(f"W3:{g.gstin}", "ca.reported",
                                     f"Reported by {who['name']} ({who['email']}) from the GST portal: "
                                     f"registration cancelled from {body.effective_from:%d-%m-%Y}")
        return summary(client)

    @app.get("/api/clients/{client_id}/people")
    def client_people(client_id: int, request: Request):
        client = store.client_of(signed_in(request)["id"], client_id)
        if client is None:
            raise HTTPException(404, "No such client.")
        return {"telegram": channel == "telegram", "people": people(client)}

    @app.delete("/api/clients/{client_id}/people/{person}")
    def unlink_person(client_id: int, person: str, request: Request):
        """Stop messages to this person's chat for this client; a fresh link can be shared again."""
        fixed()
        client = store.client_of(signed_in(request)["id"], client_id)
        if client is None:
            raise HTTPException(404, "No such client.")
        if client["role"] == "owner":
            raise HTTPException(403, OWNER_READ_ONLY)
        store.unlink(client_id, person)
        return {"ok": True}

    # --- the CA's team -------------------------------------------------------------------------------------------
    def team_view(user: dict) -> dict:
        return {"members": store.members_of(user["id"]), "acting": None,
                "clients": [{"id": c["id"], "name": c["name"]} for c in store.clients_of(user["id"]) if c["role"] == "ca"]}

    @app.get("/api/team")
    def team(request: Request):
        """Who works with this CA: assistants (every client, no approving) and owners (one client, read-only)."""
        view = team_view(signed_in(request))
        view["acting"] = request.cookies.get(AS_COOKIE) if practice is not None else None
        return view

    @app.post("/api/team")
    def add_member(body: Member, request: Request):
        user = signed_in(request)
        store.add_member(user["id"], body.email, body.role, body.client_id)
        return team_view(user)

    @app.delete("/api/team/{email}")
    def remove_member(email: str, request: Request):
        user = signed_in(request)
        store.remove_member(user["id"], email)
        return team_view(user)

    @app.post("/api/demo/as")
    def act_as(body: ActAs, request: Request, response: Response):
        """Practice demo only: try your own practice as an assistant would see it, and back."""
        if practice is None:
            raise HTTPException(404, "Not found")
        signed_in(request)
        if body.role == "assistant":
            response.set_cookie(AS_COOKIE, "assistant", httponly=True, samesite="lax")
        else:
            response.delete_cookie(AS_COOKIE)
        return {"acting": "assistant" if body.role == "assistant" else None}

    @app.post("/api/clients/sample")
    def add_sample(request: Request):
        """A client made from the sample data, so a new CA can try every step before adding real clients."""
        fixed()
        user = signed_in(request)
        cid = store.add_client(user["id"], SAMPLE_NAME, "sample")
        return summary(store.client_of(user["id"], cid))

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist.is_dir():
        if practice is None:  # a real install opens on sign-in, so not on the demo landing drawn ahead of the script
            page = without_first_paint((dist / "index.html").read_text(encoding="utf-8"))
            for path in ("/", "/index.html"):
                app.get(path, include_in_schema=False)(lambda: HTMLResponse(page, headers={"Cache-Control": "no-cache"}))
        app.mount("/", PageFiles(directory=dist, html=True), name="page")

    async def router(scope, receive, send):
        """/api/w/<client id>/<rest> -> that client's workspace at /api/<rest>, for its own CA only."""
        if scope["type"] != "http" or not scope["path"].startswith("/api/w/"):
            return await app(scope, receive, send)
        _, _, _, cid, *rest = scope["path"].split("/", 4)
        user = store.user_for(Request(scope).cookies.get(COOKIE))
        client = store.client_of(user["id"], int(cid)) if user and cid.isdigit() else None
        if client is not None and scope["method"] != "GET":
            touch(user["id"])
        if client is None:  # signed out, or not this CA's client: never say which
            status, detail = (401, "Please sign in.") if user is None else (404, "No such client.")
            return await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
        role = client["role"]
        if practice is not None and role == "ca" and Request(scope).cookies.get(AS_COOKIE) == "assistant":
            role = "assistant"
        here = "/api/" + (rest[0] if rest else "")
        if role == "owner" and scope["method"] != "GET" and not here.startswith(OWNER_POSTS):
            return await JSONResponse({"detail": OWNER_READ_ONLY}, status_code=403)(scope, receive, send)
        if not shop_of(client).ready():
            detail = "Upload this client's GSTR-2B and purchase register first."
            return await JSONResponse({"detail": detail}, status_code=409)(scope, receive, send)
        if not ai_ok(client):
            return await JSONResponse({"detail": NO_PAID_KEY}, status_code=403)(scope, receive, send)
        raw = scope.get("raw_path") or scope["path"].encode()
        headers = [(k, v) for k, v in scope["headers"]
                   if k.lower() not in (USER_HEADER.encode(), ROLE_HEADER.encode())]  # never the browser's
        named = f"{user['name']} ({user['email']})" if role == "ca" else f"{user['name']} ({user['email']}, {role})"
        headers += [(USER_HEADER.encode(), named.encode()), (ROLE_HEADER.encode(), role.encode())]
        sub = dict(scope, path=here, headers=headers,
                   raw_path=b"/api/" + (raw.split(b"/", 4)[4] if raw.count(b"/") >= 4 else b""))
        await (await run_in_threadpool(space_for, client))(sub, receive, send)  # a build never holds up the server

    router.app = app  # for tests and the launcher
    router.store = store
    router.spare_ready = spare_ready
    router.on_message = on_stage if practice is not None else on_message
    return router
