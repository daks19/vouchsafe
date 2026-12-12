# Landing swap Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The new landing (`components/landing/Tour.jsx`, today only at `/?landing=new`) becomes the page at `/`, drawn
from `index.html` before any script, with the old landing removed and the new one's speed measured.

**Architecture:** `App.jsx` renders `Tour` wherever it now renders `Front`. `index.html`'s first-paint block and its
`<noscript>` story are rewritten to match the new landing. The old landing's own code and CSS go; the pieces the new
one imports from `Landing.jsx` stay there. The proof figures section moves from the old landing into the new one.

**Tech Stack:** React 19, Vite 8, Tailwind 4, FastAPI; Python tests with `uv run pytest`, frontend tests with `node --test`.

**Spec:** the landing design direction, section 6 ("First paint first", "Budget") and section 7 (phases 1 and 3).
Dakshan has the file; it is kept outside the repo. Everything this plan needs from it is copied below.

## Global Constraints

- Branch `dakshan/landing-swap` from an up-to-date `main`. Never push to `main`.
- **One commit for the whole change**, at the end (Task 5). No fix-up commits. No `Co-Authored-By` or any AI
  attribution in the commit or the PR.
- Stage files by name or `git add -u`, never `git add -A`.
- Every PR updates `PLAN.md` (Progress log entry and the G4 row) and `CHANGELOG.md` `[Unreleased]`.
- Plain, short English in anything a person reads. Every language, never one: never default to a regional language.
- All data is fictional; the GST portal is labelled simulated.
- Budget from the spec: **mobile PageSpeed 90 or better, LCP under 2.5 s, CLS 0, TBT under 200 ms.**
- "First paint first: the headline, the three sample-bill buttons and the bill appear from `index.html` before any JS."
- "Every case first-class: the three bills have different outcomes and different trades. The page never funnels to
  one invoice."
- Don't change default models, send messages, or spend on a paid key.
- In replies and the PR, report failures, not pass counts.

## Calls already made (Dakshan reviews these with the plan)

- `Tour` is imported normally in `App.jsx` (not lazy): it is now the first screen, and a lazy chunk would add a
  round trip after first paint.
- The file names stay: `Landing.jsx` keeps only the shared pieces the new landing imports; `Tour.jsx` is the landing.
- The proof figures section ("What you can check yourself", with the "What is real and what is simulated" button)
  moves to the new landing, after step 9. The old landing's other sections (the three-place scroll story, the
  separate number-check section, the language bar, the dark "Run a month…" band) are covered by the nine steps and go.
- The phone's whose-turn bar renders before the bills arrive (on step 0, bill W1), so it never pushes the page down
  when they do. The first paint draws it too.

## Review Focus

1. **Layout shift when the data arrives.** On a phone, the first paint must have the same shape as `Tour` before its
   data: the whose-turn bar, the hero, the skeleton card. Measured in Task 4 (CLS 0).
2. **The first paint drifting from `Tour.jsx`.** Someone edits the hero copy later and the HTML copy goes stale.
   Pinned by `test_the_first_paint_matches_the_landing_before_its_data` (Task 2).
3. **A link straight to a step on a cold load** (`/#decide`). It must keep the first paint, not blank the page, and
   then land on the step. Pinned by the same test (the keep-list in the script equals the step ids) plus a click-through.
4. **A page whose address equals a step id** (say a future `#file` page). It would steal the step's link. Pinned by
   `test_no_page_shares_an_address_with_a_landing_step` (Task 2).
5. **A real install** (`--real`, no sample) must open on sign-in with no landing drawn first. Already pinned by
   `tests/test_workspaces.py::test_a_real_install_opens_without_the_demo_landing_painted_first`. It must stay green
   unchanged.

---

### Task 1: `/` renders the new landing; the old landing's code goes

**Files:**
- Modify: `frontend/src/App.jsx` (lines 7, 19–21, 112, 115)
- Modify: `frontend/src/components/landing/Tour.jsx`
- Modify: `frontend/src/components/landing/Landing.jsx`
- Modify: `frontend/src/index.css` (the `.story` / `.stage*` / `.story-text*` block, about lines 694–709, and any
  reduced-motion rule below that names those classes)

**Interfaces:**
- Produces: `Tour({ clients })` is the landing at `/`. `Landing.jsx` exports only `OPEN_HREF, NAMES, tag, day,
  primary, wrap, useSample, Phone, CaseFace` (and keeps the private `ANSWERS` they use).

- [ ] **Step 1: App.jsx.** Replace the lazy `Tour`, the `tour` flag and `Front` with
  `import Tour from './components/landing/Tour';`. Both `return <Front clients={clients} />` become
  `return <Tour clients={clients} />`. Remove the `Landing` import, and `lazy` / `Suspense` from the React import if
  nothing else in the file uses them. `/?landing=new` then simply shows the same page.

- [ ] **Step 2: Tour.jsx.**
  - Header comment: it is the landing at `/` (drop "opened at /?landing=new while it is built").
  - Render the phone bar before the data: `<PhoneRail on={on} kind={b?.kind ?? kind} />` with no `b &&` guard.
  - Move `Numbers` from `Landing.jsx` into `Tour.jsx` unchanged, except `LANGUAGES.length` becomes
    `Object.keys(NAMES).length` (import `NAMES` from `./Landing`). It needs `getProof` from `../../api`,
    `FileSearch` from `lucide-react` and `Proof` from `./Proof`.
  - In `Tour`, add `const [proof, setProof] = useState(false);`. After `</main>`'s closing grid `</div>` and before
    `<footer>`, render `<Numbers onProof={() => setProof(true)} />`; after the footer,
    `{proof && <Proof onClose={() => setProof(false)} />}`.
    Its section keeps `id="proof"`.

- [ ] **Step 3: Landing.jsx.** Delete the default export `Landing` and everything only it used: `LANGUAGES`, `CARD`,
  `secondary`, `Slip`, `Counter`, `Languages`, `STAGES`, `move`, `Journey`, `Asks`, `Numbers` (moved). Remove the
  imports that become unused (`FileSearch`, `getProof`, `Proof`, `rupees`, `useRef` if unused). Update the file's top
  comment: "Shared pieces of the landing (Tour.jsx): the sample question, the shop's phone, the CA's file."

- [ ] **Step 4: index.css.** Delete the `.story`, `.stage`, `.stage-slip`, `.stage-panel`, `.stage-answers`,
  `.stage-case`, `.story-text` rules and their comment. Keep `.handset`, `.screen`, `.folder-tab`, `.folder`, `.slip*`,
  `.stamp*`. Then `grep -rn "story\|stage-" frontend/src --include=*.jsx --include=*.css` must find no use of the
  deleted classes.

- [ ] **Step 5: Build and lint.**
  Run: `cd frontend && npm run build && npx eslint src/App.jsx src/components/landing/`
  Expected: build succeeds; no `Tour-*.js` chunk in the output (it is in the main bundle now); no lint errors.

### Task 2: Tests for the first paint, the no-JavaScript story and step addresses

**Files:**
- Modify: `tests/test_landing.py`

**Interfaces:**
- Consumes: `Tour.jsx` source text (`STEPS` ids and titles, `KINDS.W1.q`, `KINDS.W1.line`, the three `label`s),
  `frontend/index.html`, `frontend/src/pages.js`, `gstagent.practice.samples()` and `practice.bills()`.

The sample data these tests read (deterministic, from `practice`):
English W1 sample: Dewas Tools Agency, `DTA/4212`, billed to Shree Balaji Hardware, value 64310.00.
W2 bill: Jajpur Agro Chemicals, `JAC/1611`, client Cuttack Agro Centre, amount 12609.00 (GST held back).
W3 bill: Belur Fuse Agency, client Hooghly Electricals, amount 15003.00 (GST at risk), no invoice number.

- [ ] **Step 1: Write the failing tests.** Add a module helper `inr(value) -> str` that formats a decimal string the
  Indian way with no paise (`"64310.00" -> "₹64,310"`, `"12609.00" -> "₹12,609"`), and make the existing
  `test_every_sample_message_carries_its_amount_as_the_page_writes_it` use it. Add helpers `first_paint()` (the text
  between `<!-- first-paint:` and `<!-- /first-paint -->` in `index.html`) and `tour()` (Tour.jsx's text).
  Replace the old `test_the_story_without_javascript_shows_the_sample_invoice_and_its_three_places` and rewrite
  `test_the_story_without_javascript_shows_several_languages_and_names_them_all`:

```python
STEP = re.compile(r"\{ id: '(\w+)', title: '([^']+)'")

def test_the_story_without_javascript_follows_three_bills_through_nine_steps():
    html, src = story(), tour()
    steps = STEP.findall(src)
    assert len(steps) == 10 and all(title in html for _, title in steps)
    en = next(s for s in practice.samples() if s["lang"] == "en-IN")
    for b in [en | {"amount": en["value"]}, *practice.bills()]:
        assert b["supplier"] in html and inr(b["amount"]) in html, b["supplier"]
        assert b.get("invoice_no") is None or b["invoice_no"] in html
    assert all(label in html for label in re.findall(r"label: '([^']+)'", src.split("const KINDS")[1].split("};")[0]))
    assert "CP/7781" not in html  # the old landing's invoice
    assert "fictional" in html and "simulated" in html

def test_the_story_without_javascript_shows_several_languages_and_names_them_all():
    flat = " ".join(story().split())
    shown = [s["lang"] for s in practice.samples() if s["lang"] != "en-IN" and " ".join(s["text"].split()) in flat]
    assert len(shown) >= 3, shown
    assert all(f'lang="{"or" if code == "od-IN" else code[:2]}"' in story() for code in language.LANGUAGES)

def test_the_first_paint_matches_the_landing_before_its_data():
    page, src = first_paint(), tour()
    w1 = src.split("W1: {")[1].split("},")[0]
    q, line = re.search(r"q: '([^']+)'", w1)[1], re.search(r"line: '([^']+)'", w1)[1]
    assert f">{q}</h1>" in page and line in page
    assert all(label in page for label in re.findall(r"label: '([^']+)'", src.split("const KINDS")[1].split("};")[0]))
    assert "Pick a bill to follow" in page and 'href="#read"' in page and "Follow it, step by step" in page
    kept = re.search(r"!/\^#\(([^)]+)\)\$/", (FRONT / "index.html").read_text(encoding="utf-8"))[1].split("|")
    assert sorted(kept) == sorted([i for i, _ in STEP.findall(src)] + ["proof"])

def test_no_page_shares_an_address_with_a_landing_step():
    paths = set(re.findall(r"path: '([^']+)'", (FRONT / "src" / "pages.js").read_text(encoding="utf-8")))
    assert paths and not paths & {i for i, _ in STEP.findall(tour())}
```

  Import `practice` at module level (`from gstagent import data, language, practice`); drop imports that become
  unused (`cases`, `demo` only if no remaining test uses it).

- [ ] **Step 2: Run them and watch them fail.**
  Run: `uv run pytest -q tests/test_landing.py`
  Expected: the two story tests and the first-paint test FAIL (the HTML still tells the old story, the keep-list is
  `top|how|proof`); `test_no_page_shares_an_address_with_a_landing_step` passes already (it guards the future), and
  so do the two unchanged sample tests. If `pages.js` has no `path: '…'` entries in that form, fix the regex to the
  file's real shape before going on (the assert `paths` catches an empty match).

### Task 3: `index.html`: the new first paint and the new no-JavaScript story

**Files:**
- Modify: `frontend/index.html`

**Interfaces:**
- Consumes: `Tour.jsx` as Task 1 left it (the markup before data), the sample facts listed in Task 2.

- [ ] **Step 1: First paint.** Replace everything between `<!-- first-paint:` and `<!-- /first-paint -->` (keep both
  markers and `<div id="root"><div id="first-paint" class="min-h-screen overflow-x-clip">…</div></div>`) with a
  static copy of what `Tour` renders before its data, `className` written as `class`:
  the header (logo link, "Open the CA's day" link); the phone bar (`PhoneRail` on step 0, bill W1: Software
  highlighted, then Shop, CA, You; the step `<select>` with the ten options, "The bill" selected); the grid wrapper
  with its empty `<div class="hidden lg:block"></div>`; `<main>` with `section#top`: the W1 heading and line, the
  "Pick a bill to follow" fieldset with the three buttons **disabled** and none pressed, the "Follow it, step by step"
  link to `#read`, the note line, and the figure holding the skeleton (`skeleton h-64 rounded-2xl`).
  Copy the four lucide icons' `<svg>` from the live page (in the browser,
  `[...document.querySelectorAll('[aria-label="Whose turn it is"] svg')].map(s => s.outerHTML)`) rather than
  drawing them. Update the comment: "a copy of Tour.jsx's header, phone bar and hero before its data; React replaces
  it. tests/test_landing.py keeps it in step."

- [ ] **Step 2: Keep-list.** In the script after the block, the regex becomes
  `/^#(top|read|check|draft|guard|approve|answer|decide|prepare|file|proof)$/`.

- [ ] **Step 3: No-JavaScript story.** Rewrite the `<noscript>` `<main>` (keep the `<style>` line, the "needs
  JavaScript" notice and the styling pattern):
  - `<h1>`: "Did this order arrive?" and the W1 line.
  - "Three bills, three kinds of case": one short paragraph each with the kind's label and the facts from Task 2
    (supplier, invoice number where there is one, client, and the figure with its name: invoice amount ₹64,310,
    GST held back ₹12,609, GST at risk ₹15,003). Say who is asked: the shop, the supplier, no one (the CA gets the
    evidence).
  - "Nine steps, then a person": an ordered list of the nine step titles (Read … File), each with a one-line plain
    description taken from `Tour.jsx`'s generic or W1 text. End with "Vouchsafe prepares. A person approves and files.
    It never moves money."
  - "The shop's question, in the shop's language": three `<p lang="…">` blocks with the exact `text` of three
    non-English samples from `practice.samples()` (pick three different scripts, e.g. hi, ta, bn; print them with
    `uv run python -c "from gstagent import practice; [print(s['lang'], s['text']) for s in practice.samples()]"`).
    Say each is a different shop's own invoice.
  - Keep the "Messages go out in 11 languages" line with every language's `lang` tag, and the fictional/simulated line.

- [ ] **Step 4: Run the tests.**
  Run: `uv run pytest -q tests/test_landing.py tests/test_workspaces.py -k "landing or first_paint or story or step"`
  Expected: PASS, including `test_a_real_install_opens_without_the_demo_landing_painted_first` (unchanged).

### Task 4: Check it in the browser

**Files:** none (fix in the files above if a check fails).

- [ ] **Step 1:** `npm run build`, then restart the `dashboard-main` preview (`.claude/launch.json`, port 8010) and
  open `http://localhost:8010/`. Expected: the new landing (three bill buttons, rail on desktop, phone bar at 375 px),
  no console errors.
- [ ] **Step 2: Layout shift and largest paint.** At 375×812 and at 1440×900, reload, wait 8 s, then run:

```js
await new Promise((done) => {
  const out = { cls: 0 };
  new PerformanceObserver((l) => l.getEntries().forEach((e) => { if (!e.hadRecentInput) out.cls += e.value; })).observe({ type: 'layout-shift', buffered: true });
  new PerformanceObserver((l) => { const e = l.getEntries().at(-1); out.lcp = Math.round(e.startTime); out.el = e.element?.tagName + '#' + e.element?.id; }).observe({ type: 'largest-contentful-paint', buffered: true });
  setTimeout(() => done(out), 300);
});
```

  Expected: `cls` 0 (or under 0.01; anything above means the first paint and `Tour` differ: find the element with
  `layout-shift` entries' `sources` and match the HTML to it), and the largest paint is the `H1#hero-h`.
- [ ] **Step 3: Click-through.** All three bills; the proof section's button opens "What is real and what is
  simulated"; a cold load of `/#decide` shows the hero first, then lands on Decide; `/#today` opens the CA's day with
  no landing flash; Back from the CA's day returns to the landing.
- [ ] **Step 4: JavaScript off.** In the browser, `document.querySelector('noscript').textContent` reads as the new
  story (a real JS-off view isn't possible in the pane; the test covers the content).
- [ ] **Step 5: Contrast.** Copy `Tour.jsx` into an empty scratch folder and run the palette contrast checker on it
  (Dakshan's scratch tool, `contrast.py pal.json <folder>`; if it isn't on this machine, say so and skip).
  Expected: 0 pairs under 4.5.
- [ ] **Step 6:** Reset the viewport to desktop.

### Task 5: Docs, the one commit, the PR

**Files:**
- Modify: `AGENTS.md` (the test count line: the number `uv run pytest -q` reports)
- Modify: `CHANGELOG.md` (`[Unreleased]`, under Changed)
- Modify: `PLAN.md` (new Progress log entry at the top of the log; the G4 row's last cell)
- Add: `docs/superpowers/plans/2026-12-12-landing-swap.md` (this plan)

- [ ] **Step 1: Full checks.**
  Run: `uv run pytest -q` and `cd frontend && npm test && npm run build`
  Expected: no failures.
- [ ] **Step 2: Docs.**
  CHANGELOG, Changed: "**The new landing is the front page.** `/` now follows one of three bills through nine steps
  (it was at `/?landing=new`). The first screen is drawn from `index.html` before any script, and the page without
  JavaScript tells the same story. The old one-invoice landing is gone; its proof figures moved to the end of the new
  one." PLAN Progress log: what changed, the CLS and largest-paint numbers from Task 4, what wasn't checked (a real
  phone, PageSpeed until it deploys), next (Task 6, then phase 4: real phone and Safari, native-speaker pass,
  Lighthouse, `docs/LANDING_QA.md`). G4 row: "New landing at `/` (12 Dec, swap PR). **Left:** PageSpeed after deploy;
  phase 4."
- [ ] **Step 3: Commit, push, PR.**

```bash
git checkout -b dakshan/landing-swap   # if not already on it
git add -u
git add docs/superpowers/plans/2026-12-12-landing-swap.md
git commit -m "The new landing is the front page

/ now follows one of three bills through nine steps. The first screen is
drawn from index.html before any script and matches the page before its data
arrives; the page without JavaScript tells the same story. The old landing's
code is removed and its proof figures move to the end of the new one."
git push -u origin dakshan/landing-swap
gh pr create --repo daks19/vouchsafe --base main --head dakshan/landing-swap --title "The new landing is the front page" --body "<what changed, checked, not checked; no attribution line>"
```

  Then call `mcp__ccd_pr__get_status` and bind the PR if it isn't reported. Dakshan merges.

### Task 6 (after Dakshan merges): PageSpeed on the live demo

**Files:** none. Report the numbers to Dakshan; they are written into `docs/LANDING_QA.md` in phase 4.

- [ ] **Step 1:** Wait for the deploy: `curl -s https://vouchsafe-demo.onrender.com/ | grep -c 'Pick a bill to follow'`
  Expected: `1` (the new first paint is live). Load it once more to wake the server.
- [ ] **Step 2:** Run PageSpeed three times per strategy and take the middle score:

```bash
for s in mobile desktop; do for i in 1 2 3; do
  curl -s "https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=https://vouchsafe-demo.onrender.com/&strategy=$s&category=performance" \
  | jq -r --arg s "$s" '[$s, (.lighthouseResult.categories.performance.score*100), .lighthouseResult.audits["largest-contentful-paint"].displayValue, .lighthouseResult.audits["cumulative-layout-shift"].displayValue, .lighthouseResult.audits["total-blocking-time"].displayValue] | @tsv'
done; done
```

  Expected against the budget: mobile ≥ 90, LCP < 2.5 s, CLS 0, TBT < 200 ms. Last measured (old landing, 12 Dec):
  desktop 96, mobile 83. Report each number and which budget lines are missed. A miss is fixed in phase 4, not here.
