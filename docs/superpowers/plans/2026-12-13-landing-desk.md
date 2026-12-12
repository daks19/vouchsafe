# Landing rework, the product desk: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 13-screen scroll film with a one-surface landing of about 3 screens whose hero holds a product desk that plays a case's five steps in place.

**Architecture:** A pure state module (`deskPlayer.js`) decides which step shows and whether the desk is playing;
`Desk.jsx` draws the step rail and the stage from the still pieces that today live in `FilmStage.jsx` (moved to
`deskParts.jsx`); `Tour.jsx` becomes hero + desk, the figures row, the tagline, the FAQ and the footer. All motion is
CSS transitions; GSAP, Lenis, the scroll film and the generated placeholder clip are removed.

**Tech Stack:** React 19, Vite, Tailwind 4, lucide icons, `node --test` for frontend logic.

**Spec:** `docs/superpowers/specs/2026-12-13-landing-desk-design.md`

**Worktree:** `/home/dakshan/Projects/GAVS/gst-agent-landing`, branch `dakshan/landing-desk` (based on `dakshan/auth-page`).

## Global Constraints

- Colours: paper `#F9F7F2`, muted `#3C554E`, forest `#0C2B22` (the existing `accent-*` tokens); stamp red and haldi only for statuses. No new hue.
- Type: Fraunces (`.serif`, `--font-display`) for headings and big figures; the system sans with Noto Sans for everything else. No new font.
- No video, no AI imagery. Delete `public/landing/film-placeholder.mp4` and `.jpg`.
- Motion values (exact): step exit 150 ms (opacity 0, `filter: blur(4px)`, `translateY(-12px)`); step enter 250 ms (from opacity 0, blur 4px, `translateY(12px)`); rail marker 250 ms; case swap 200 ms opacity only; hero entrance 300 ms each, 80 ms apart (opacity, 12 px y), once; button press `scale(0.96)` 150 ms; hover colour 150 ms under `@media (hover: hover)`; easing `var(--ease-out)`. Transitions name their properties, never `all`.
- Auto-play: one step every 4500 ms, looping; paused on hover, on focus inside the desk, while the tab is hidden, after any click on a step (held until play is pressed), and from the start under `prefers-reduced-motion: reduce`.
- No Lenis, no GSAP, no scroll-driven film, no custom cursor, magnetic or mouse parallax.
- Page height at 1024×768, W1 case, English: ≤ 2,600 px (`document.documentElement.scrollHeight`).
- Every control: visible focus ring, ≥ 44 px target, an accessible name. Step state shown by fill and weight plus `aria-current="step"`, never colour alone.
- Plain copy, sentence case, no exclamation marks. Commits carry no AI attribution.

Exact copy fixed by the spec:
- Primary button: **Open the demo** (href `OPEN_HREF`, `#today`).
- Small print under it: **All data is fictional and the GST portal is simulated.**
- Tagline, two lines: **Vouchsafe prepares. A person approves and files.** / **It never files, and it never moves money.**
- FAQ (question → answer):
  1. Does Vouchsafe file returns or move money? → No. It prepares the case, the message and the GSTR-3B figures. A person approves every message and files the return.
  2. Who does it message, and in which language? → The person who can answer: the shop staff who received the goods, or the supplier. Each gets the message in the language they chose, in text or voice, in any of 11 Indian languages.
  3. What does the CA approve? → The exact words that will be sent. The approval is tied to those words, so if one letter changes, it no longer counts.
  4. What happens to a bill nobody ordered? → The case goes to the CA with the evidence. Nothing is rejected on its own.
  5. Is this real data? → No. Every bill and business here is fictional, and the GST portal is simulated.

## Review Focus

1. The case switch while the desk is mid-transition or on step 4: the desk lands cleanly on step 1 of the new case, no half-faded piece left behind. → Task 2 test (`case` event) + Task 3 browser check.
2. A visitor who clicks a step, then hovers out: the desk must stay on their step (held), not resume. → Task 1 test.
3. The sample data fails to load (`getSamples`/`getBills` reject): the hero shows the existing "could not be loaded" line, the desk is not drawn, nothing throws. → Task 3 browser check with the API blocked.
4. A long Tamil or Malayalam message in the "ask" and "answer" steps at 390 px and 1024 px: no overflow out of the desk, no horizontal scroll. → Task 4 width checks.
5. Keyboard only: Tab reaches the case switch, each rail step, pause/play, the answer buttons and the language list, in reading order, each with a visible ring; arrow keys are not required. → Task 4 check.

---

### Task 1: The desk's state, as a tested pure module

**Files:**
- Create: `frontend/src/components/landing/deskPlayer.js`
- Test: `frontend/src/deskPlayer.test.mjs`

**Interfaces:**
- Produces:
  - `STEP_MS = 4500`
  - `initial(reduced: boolean) -> State` where `State = { step: 0..4, held: boolean, hover: boolean, focus: boolean, hidden: boolean }`; `held` starts `true` when `reduced`.
  - `desk(state: State, event) -> State`, events: `{type:'tick'}` (advance one step, 4 wraps to 0, only when `playing`), `{type:'go', step}` (set step, `held: true`), `{type:'toggle'}` (flip `held`), `{type:'hover', on}`, `{type:'focus', on}`, `{type:'hidden', on}`, `{type:'case'}` (step 0, `held` unchanged).
  - `playing(state) -> boolean` = `!held && !hover && !focus && !hidden`.

- [ ] **Step 1: Write the failing test** `frontend/src/deskPlayer.test.mjs` (node `assert`, like `phases.test.mjs`):
  - ticks advance 0→1→2→3→4→0 when playing;
  - a tick while `hover`, `focus`, `hidden` or `held` leaves the step unchanged;
  - `go` to 3 then `hover` on and off: still step 3 and `playing` false (Review Focus 2);
  - `toggle` after `go` makes `playing` true again;
  - `case` from step 4 gives step 0 and keeps `held`;
  - `initial(true)` is not playing; `initial(false)` is.
- [ ] **Step 2: Run** `cd frontend && node --test src/deskPlayer.test.mjs` — Expected: FAIL, module not found.
- [ ] **Step 3: Implement** `deskPlayer.js` (no React import; plain functions).
- [ ] **Step 4: Run** `cd frontend && npm test` — Expected: all pass.
- [ ] **Step 5: Commit** `git add frontend/src/components/landing/deskPlayer.js frontend/src/deskPlayer.test.mjs && git commit -m "Landing: the desk's play and pause rules, tested"`

### Task 2: The desk component

**Files:**
- Create: `frontend/src/components/landing/deskParts.jsx` (move `Record`, `Message`, `Approval`, `Answer`, `Decide`, `Table` and their helpers `book`, `shortHash`, `firstSentence` out of `FilmStage.jsx`, unchanged except `film-card` → `desk-card`)
- Create: `frontend/src/components/landing/Desk.jsx`
- Delete: `frontend/src/components/landing/FilmStage.jsx`
- Modify: `frontend/src/index.css` (add the desk block; Task 4 removes the film block)

**Interfaces:**
- Consumes: Task 1's `initial`, `desk`, `playing`, `STEP_MS`; `PHASES`, `line` from `phases.js`; `Phone`, `NAMES`, `tag` from `Landing.jsx`.
- Produces: `Desk({ b, a, bill, all, pick, choice, setChoice })` (same props Tour already has for TryIt, minus `mine`).

What it draws (one `<section aria-label="One case, step by step">`, class `desk`):
- **Rail**: an `<ol>` of five `<button>`s (number and `PHASES[i].title`), the current one with `aria-current="step"`, forest fill and bold; a pause/play `<button>` at the end with `aria-label` "Pause" / "Play" (lucide `Pause`/`Play`). A marker under the current step moves with `transform: translateX(...)` (250 ms).
- **Stage**: two columns at ≥ 640 px — the bill (`bill` prop) fixed on the left; on the right the current step's pieces:
  `find` → `Record`; `ask` → `Message`; `approve` → `Message` + `Approval`; `answer` → W1: `Phone` with `setChoice` and a language `<select>` of the languages in `all` (labels from `NAMES`, `onChange` → `pick`), W2/W3: `Answer`, then `Decide` for all kinds; `file` → `Table`.
  Every step's pieces stay mounted and stacked in one grid cell; the current one is visible, the rest `opacity: 0`,
  `visibility: hidden`, `inert`, so heights don't jump and the swap overlaps (exit 150 ms, enter 250 ms with a 50 ms delay).
- **Caption** under the stage: `line(PHASES[step], 'fix', b.kind)` in Body size, and "Who acts: …" in caption size.
- **Player**: `useReducer(desk, matchMedia('(prefers-reduced-motion: reduce)').matches, initial)`; one `setInterval(STEP_MS)` dispatching `tick` (it no-ops when not playing); `pointerenter/leave` → `hover`; `focusin/focusout` (when focus leaves the section) → `focus`; `visibilitychange` → `hidden`; `useEffect` on `b.kind` → `case`.
- Stamp: `Approval`'s `stamp` keeps its look but not the 1.8× `stamp-in` keyframe; it appears with the step's enter.

- [ ] **Step 1: Write the failing test**: add to `deskPlayer.test.mjs` a check that `PHASES.length === 5` and that `Desk.jsx` maps every `PHASES` id (import a `STAGES` map exported from `Desk.jsx` is not possible under node without JSX, so instead export `STEP_IDS = ['find','ask','approve','answer','file']` from `deskPlayer.js` and assert it equals `PHASES.map(p => p.id)`).
- [ ] **Step 2: Run** `cd frontend && npm test` — Expected: FAIL (`STEP_IDS` missing).
- [ ] **Step 3: Implement** `STEP_IDS`, `deskParts.jsx`, `Desk.jsx`, the `.desk*` CSS; delete `FilmStage.jsx`.
- [ ] **Step 4: Run** `cd frontend && npm test && npm run build` — Expected: tests pass; build fails only on `Tour.jsx` importing `FilmStage` (fixed in Task 3, same commit is fine: do Task 3 Step 1 before committing if the build must stay green).
- [ ] **Step 5: Commit** together with Task 3 (the build is red between them).

### Task 3: The page around the desk

**Files:**
- Modify: `frontend/src/components/landing/Tour.jsx`
- Delete: `frontend/src/components/landing/TryIt.jsx`, `frontend/src/components/landing/Steps.jsx` (only `TryIt` imports it)
- Create: `frontend/src/components/landing/Tagline.jsx`, `frontend/src/components/landing/Faq.jsx`

**Interfaces:**
- Consumes: Task 2's `Desk`.
- Produces: the page described in the spec, sections in this order: nav, hero (words left, `Desk` right at ≥ 1280 px;
  stacked below 1280 px with the desk second), `Numbers` (as one row of four ≥ 1024 px, 2×2 ≥ 640 px, a list below),
  `Tagline`, `Faq`, footer.

Details the implementer can't infer:
- Hero words: `<h1>` stays `KINDS[k].q`; the line `KINDS[k].line`; the case switch as today (three buttons, `aria-pressed`); then **Open the demo** (`primary` class) and the small print. Remove "Watch it, step by step" and "No sign-in…".
- Nav keeps logo, name and "Sign in"; drop the `border-b` and use the paper background at 90% with `backdrop-filter: blur(8px)`.
- `Numbers`: keep its data and copy; section padding 64 px top and bottom (was 64–80); remove its `border-t` and white band (one surface).
- `Tagline`: one `<p>` per line; each word a `<span>`; colour from `gray-400`-equivalent muted (`text-accent-600/40`) to forest. Use CSS `animation-timeline: view()` with `animation-range: entry 40% cover 50%` where `CSS.supports('animation-timeline: view()')`; otherwise an `IntersectionObserver` per line that sets `data-lit` and a 300 ms colour transition with 40 ms per word delay. Under reduced motion: full colour, no animation.
- `Faq`: `<details>`/`<summary>` per question, copy from Global Constraints; summaries are Title-size, answers Body; a 16 px gap between items, no separator lines.
- Section spacing: 64 px between sections; content width `max-w-6xl` (`wrap`).
- Hero entrance: a CSS class on mount (`hero-in`) with the four children staggered 80 ms via `animation-delay`, `animation-fill-mode: both`, once (`sessionStorage` key `vs_hero_seen` skips it on return visits in the same tab).
- Footer: the existing line ("Vouchsafe prepares. A person approves and files. It never moves money.") and a "Sign in" link to `OPEN_HREF`.
- Remove the `motion.js` import effect and `WANTS_MOTION` from `Tour.jsx`.

- [ ] **Step 1: Build** `cd frontend && npm run build` — Expected: clean.
- [ ] **Step 2: Browser check** on the demo server (`uv run python -m gstagent.dashboard --lang hi-IN --port 8018` from the worktree, in the background):
  - at 1024×768: `document.documentElement.scrollHeight` ≤ 2600; all five rail steps visible in the first screen;
  - the desk auto-advances every 4.5 s; hover pauses; clicking step 3 holds it; Play resumes;
  - switch to W2 while on step 4: lands on step 1 with no leftover piece (Review Focus 1);
  - pick Tamil in the answer step (W1): the question and reply change language;
  - block `/api/demo/samples` and `/api/demo/bills` (DevTools request blocking or `javascript_tool` overriding `fetch`) and reload: the "could not be loaded" line shows, no console error (Review Focus 3).
- [ ] **Step 3: Commit** Tasks 2 and 3 together:
  `git add -A frontend/src && git commit -m "Landing: one surface, the case desk in the hero, figures, tagline and FAQ"`

### Task 4: Remove the old motion, check every width, slow-motion pass

**Files:**
- Delete: `frontend/src/components/landing/motion.js`, `filmTimeline.js`, `frontend/public/landing/film-placeholder.mp4`, `film-placeholder.jpg`
- Modify: `frontend/src/index.css` (remove the `.film*`, `.phase*` block and `stamp-in`; keep `.stamp`, `.slip*`, `.handset`, `.screen`), `frontend/package.json` (`npm uninstall gsap lenis` if `grep -rn "gsap\|lenis" frontend/src` finds nothing else)

- [ ] **Step 1:** `grep -rn "gsap\|lenis\|filmTimeline\|FilmStage\|TryIt\|film-" frontend/src` — Expected: no hits after the deletions.
- [ ] **Step 2:** `cd frontend && npm test && npm run build` — Expected: pass; the landing chunk no longer contains GSAP (check `dist/assets` names/sizes: the `motion-*.js` chunk is gone).
- [ ] **Step 3: Width and access checks** (browser): 320, 390, 768, 1024, 1440 px and 200% zoom — no horizontal scroll (`scrollWidth === clientWidth`), the desk's text stays inside, primary button in the first screen; a long Tamil message at 390 and 1024 (Review Focus 4); keyboard-only tab order (Review Focus 5); `prefers-reduced-motion: reduce` emulated: no auto-play, no blur or movement, tagline full colour.
- [ ] **Step 4: Slow-motion pass:** with `javascript_tool`, inject a temporary `<style>` that multiplies the desk's and hero's transition and animation durations by 10, then step through a case switch, a step change and a hover pause; fix any flash, jump or empty frame; then confirm at full speed.
- [ ] **Step 5: Commit** `git add -A frontend && git commit -m "Landing: drop the scroll film, GSAP and Lenis"`

### Task 5: Docs, then the whole-branch review

**Files:**
- Modify: `CHANGELOG.md` (`[Unreleased]` → Changed: the landing is one surface with a case desk; the scroll film, smooth scrolling and the placeholder clip are gone), `PLAN.md` (row + Progress log entry: what changed, what's unverified, next: the app-pages review), `README.md` only if it mentions the film.

- [ ] **Step 1:** Write the docs.
- [ ] **Step 2:** `uv run pytest -q` (landing endpoints unchanged; expect green) and `cd frontend && npm run build`.
- [ ] **Step 3: Commit** `git add CHANGELOG.md PLAN.md README.md docs && git commit -m "Docs: the landing desk"`
