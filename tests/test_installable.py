"""The installable app: the manifest Chrome needs and the icons it names (frontend/public, copied into dist)."""

import json
from pathlib import Path

PUBLIC = Path(__file__).resolve().parents[1] / "frontend" / "public"


def test_the_manifest_names_icons_that_exist_and_opens_the_cas_day_full_screen():
    m = json.loads((PUBLIC / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and m["start_url"] == "/#today" and m["short_name"] == "Vouchsafe"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes and any(i.get("purpose") == "maskable" for i in m["icons"])
    assert all((PUBLIC / i["src"].lstrip("/")).is_file() for i in m["icons"])


def test_the_service_worker_never_caches_the_api():
    sw = (PUBLIC / "sw.js").read_text()
    assert "url.pathname.startsWith('/api/')) return;" in sw
