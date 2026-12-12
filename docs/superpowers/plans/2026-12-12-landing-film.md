# Landing film Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the landing's nine stacked chapters with a five-phase film, scrubbed by scroll, in which one bill stays on
screen throughout, followed by a compact "Try it yourself" section.

**Architecture:** `phases.js` holds the five phases' copy per case kind. `FilmStage.jsx` renders the words column and the
film layer (the bill plus every piece around it) from the case data, and on phones and with reduced motion renders each
phase's end state as a still. `filmTimeline.js` builds one GSAP timeline over the film's pinned runway; `motion.js` starts
it. `TryIt.jsx` regroups today's step components.

**Tech Stack:** React 19, Tailwind 4, GSAP 3.15 (ScrollTrigger, Flip not needed: the bill is one element moved by
transforms), Lenis, pytest for the page-source tests, `node --test` for pure JS.

**Spec:** `docs/superpowers/specs/2026-12-12-landing-film-design.md`

## Global Constraints

- One bill on screen in every frame of the film; it moves only by x, y, scale 0.8 to 1.1, rotate within ±4°.
- No cut, no swap: every piece enters by moving in and leaves by receding while the next arrives.
- Every figure comes from the case data; every case kind (W1 no bill, W2 not on GSTR-2B, W3 cancelled) has its own copy.
- Film layer: `aria-hidden`, `opacity: 0.45`, `blur(3px)` to start; words carry the story as real text.
- Motion only when `WANTS_MOTION` matches; GSAP and Lenis stay idle-loaded dynamic imports.
- CLS 0 at 1440 and 390 wide; first paint in `index.html` matches the page before data.
- No competitor names or strategy in code, docs or commits. No AI attribution in commits.
- Fraunces for problem lines, system sans elsewhere; brand tokens only (`--paper`, `--ink`, `--accent`, amber, `--stamp`).

## Review Focus

- A visitor switches the bill kind in the hero after scrolling into the film: the film must rebuild for the new bill
  without leaving a stale bill or pieces from the old one (Task 3: rebuild the timeline on `b.kind` change).
- A visitor opens `/#answer` directly: the page must land on that phase's words with the film at that phase (Task 3).
- The window is resized across 1024 px mid-scroll: motion starts or stops without leaving pinned or transformed nodes
  (Task 3: revert on media change).
- A W1 bill whose sample has more than one language: the film's message shows `b.lang`'s text, and switching language in
  Try it yourself updates the film's message too (Task 2).
- The film's longest message (Tamil, Telugu) must not overflow its card at 1024 px (Task 4 screenshot check).

---

### Task 1: Phase copy for every case

**Files:**
- Create: `frontend/src/components/landing/phases.js`
- Test: `frontend/src/components/landing/phases.test.mjs`

**Interfaces:**
- Produces: `export const PHASES: Array<{ id, title, problem: {W1,W2,W3}, fix: {W1,W2,W3}, who: {W1,W2,W3} }>` with ids
  `find`, `ask`, `approve`, `answer`, `file`, and titles `Find the gap`, `Ask the right person`, `A person approves`,
  `The answer`, `Prepare and file`; `export const line = (phase, field, kind) => string`.
- Each object literal starts `{ id: '<id>', title: '<title>'` on one line (tests/test_landing.py's `STEP` regex reads it).

- [ ] **Step 1: Write the failing test** `every phase has problem, fix and who for W1, W2, W3, none empty`; and
  `ids are find, ask, approve, answer, file in that order`.
- [ ] **Step 2: Run** `npm test` → FAIL (module missing).
- [ ] **Step 3: Write `phases.js`** with the copy from the spec's table, section 5. `who`: find Software; ask Software;
  approve You; answer the shop (W1), the supplier (W2), the CA (W3); file You.
- [ ] **Step 4: Run** `npm test` → PASS.

### Task 2: The film stage, still and live markup

**Files:**
- Create: `frontend/src/components/landing/FilmStage.jsx`
- Modify: `frontend/src/index.css` (append film styles; delete the old `.film*` rules)

**Interfaces:**
- Consumes: `PHASES`, `line` (Task 1); `Bill` moved out of `Tour.jsx` into `FilmStage.jsx` and exported; case `b`.
- Produces: `export default function FilmStage({ b, a, choice })`. DOM contract for Task 3:
  `section.film#film` > `.film-words` with one `article.phase#<id>` per phase, and `.film-layer` (`aria-hidden`) holding
  `[data-bill]` and pieces `[data-piece="record|link|count|message|guard|hold|hash|approved|phone|reply|days|evidence|choices|table"]`.
  Every piece is rendered in its end state; the timeline animates from hidden states. Each `article.phase` also contains
  `.phase-still`, a sharp, static copy of that phase's end frame, shown only when motion is off.
- Message text comes from `b.text` in `b.lang` (W1 follows the language picked in Try it yourself through `a`).

- [ ] **Step 1:** Build the markup and the CSS: desktop two columns (`.film-words` centred text in the left half,
  `.film-layer` sticky at the header's height, starting at the centre line, `opacity .45`, `blur(3px)`, left-edge mask).
  Without motion (`html:not(.film-live)`), `.film-layer` is hidden and each `.phase-still` shows under its words.
- [ ] **Step 2: Verify** in the browser pane at 1440 and 390 with motion off: every phase readable, stills correct for
  W1, W2, W3; no console errors.

### Task 3: The timeline

**Files:**
- Create: `frontend/src/components/landing/filmTimeline.js`
- Modify: `frontend/src/components/landing/motion.js` (drop chapter-panel rise and `filmScrub` import; call the film)

**Interfaces:**
- Consumes: Task 2's DOM contract.
- Produces: `export default function filmTimeline(root): () => void` (cleanup). Adds `film-live` to `<html>` while running.

- [ ] **Step 1:** Pin `.film-layer` over `#film` (`start: 'top top+=61'`, `end: 'bottom bottom'`, `scrub: 0.6`). One
  timeline with five labelled segments of equal length; each segment's exit overlaps the next's entrance by 30%. The
  bill's tweens only touch x, y, scale, rotate. The count piece tweens a number from 0 to the case figure and writes it
  with the page's `rupees()`.
- [ ] **Step 2:** `motion.js` rebuilds the film when `#film`'s `data-kind` or `data-lang` changes (a `MutationObserver`),
  reverts on `WANTS_MOTION` turning false, and honours a hash to a phase on start (`ScrollTrigger.refresh()` then
  `scrollIntoView`).
- [ ] **Step 3: Verify** in the pane at 1440: screenshot at every 5% of the film for W1, W2 and W3; the bill is in every
  shot; scrolling back reverses; switching kind mid-film rebuilds cleanly.

### Task 4: Page assembly, Try it yourself, first paint, tests, docs

**Files:**
- Create: `frontend/src/components/landing/TryIt.jsx`
- Modify: `frontend/src/components/landing/Tour.jsx` (hero full width; then `FilmStage`, `TryIt`, `Numbers`; remove
  `STEPS`, `Rail`, `PhoneRail`, `Chapter`; `PHASES` replaces `STEPS` for ids)
- Modify: `frontend/index.html` (first paint: remove the phone rail and the rail column; hero link `#find` "Watch it,
  step by step"; keep-list `top|find|ask|approve|answer|file|try|proof`; noscript story by five phases)
- Modify: `tests/test_landing.py` (step count 6; keep-list adds `try`; the link text and `#find`)
- Delete: `Film.jsx`, `filmScrub.js`, `src/film.json`
- Modify: `README.md`, `CHANGELOG.md`, `PLAN.md`

**Interfaces:**
- `TryIt({ b, a, all, pick, choice, setChoice, mine })`: section `#try`, groups in phase order: Read and rule cards;
  language and guard; approve; the answer and the CA's choices; the 3B line and pack link; the two links.
- Tour's `STEP`-regex source: `phases.js` (point `tour()` in the test at it).

- [ ] **Step 1: Update the tests** to the new ids, link and keep-list. Run `uv run pytest tests/test_landing.py -q` → FAIL.
- [ ] **Step 2:** Assemble the page, rewrite first paint and noscript, delete the old film files.
- [ ] **Step 3: Run** `uv run pytest -q`, `npm test`, `npm run build` → all pass.
- [ ] **Step 4: Verify** CLS 0 at 1440 and 390 (PerformanceObserver over a reload and a full scroll), and the page with
  JavaScript off.
- [ ] **Step 5: Commit** one commit: `New landing film: one bill, scrubbed by scroll`.
