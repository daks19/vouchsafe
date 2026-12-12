# Landing rework: the product desk

## Why
Dakshan's verdict on the current landing (13 Dec): it takes too long to scroll through, the structure feels all over
the place, there is too much empty space, and the parts don't join up. The details (plain wording, real figures, the
per-case explanations, "what you can check yourself") are good and stay. Measured: the page is 9,764 px tall, about 13
screens at 1024×768; the scroll film is 4,225 px and "Try it" 3,927 px.

## Goal
One continuous surface of about 3 screens at 1024×768 (under 2,600 px), where a visitor sees the whole idea without
scrolling and the rest sits close below it.

## Approaches (picked: A)
- **A. A product desk in the hero.** One fixed frame holds the bill, the question to the shop, the approval and the
  answer; it plays the case's steps in place, on its own, and the visitor can click any step or switch the case.
  Fixes length, structure, empty space and the seams in one move.
- B. A short pinned story: the old film at 1.5 screens. Still scroll-driven, so closer to what was called too slow.
- C. Hero plus a grid of real product pieces. Dense, but a tile grid reads as generated and as separate blocks.

## Non-goals and anti-goals
- No new colours: paper `#F9F7F2`, muted `#3C554E`, forest `#0C2B22`; stamp red and haldi only for statuses.
- No AI or realistic video, no stock imagery, nothing that reads like another team's landing.
- No custom cursor, magnetic buttons or mouse parallax (the motion skill's extras): they fight a page whose job is to
  explain a tax workflow, and they don't work on phones, where CAs and shop owners read.
- Not a scroll-played film again; motion is time-based in the desk and one scroll moment below.
- Not the app pages: those come next, as a separate review (see Order).

## The page, top to bottom
1. **Nav** (sticky, compact): logo and name; "Sign in" (goes to the auth page; the demo opens after the demo login).
2. **Hero, one screen** (left: words; right: the desk; stacked on narrow screens, desk second):
   - Headline: the case's question, as today (`KINDS[k].q`, e.g. "Did this order arrive?"), and its one line.
   - Case switch: the three kinds (on the portal with no bill, not on GSTR-2B, registration cancelled), as today.
   - Primary action: "Open the demo" → `#today` (the auth gate catches it). One primary action only.
   - Small print: "All data is fictional and the GST portal is simulated."
3. **The desk** (the hero's right column, one bordered surface on a deeper paper tint):
   - A step rail across the top: Find the gap · Ask the right person · A person approves · The answer · Prepare and
     file (the five `PHASES`), with the current one marked by fill and weight, not colour alone.
   - One stage below it showing that step's still, reusing FilmStage's pieces: `Record`, `Message`, `Approval`,
     `Answer`, `Decide`/`Table`. The bill (`Bill`) stays pinned at the stage's left the whole time; only the right
     side changes.
   - The step's one-line problem and fix (from `phases.js`) under the stage, in small type.
   - Plays on its own: one step every 4.5 s, looping; pauses on hover, on keyboard focus inside the desk, when the tab
     is hidden, and after any click (stays where the visitor put it). A pause/play button sits on the rail (needed by
     WCAG 2.2.2 for auto-advancing content).
   - At "The answer" step the visitor can answer as the shop (the three answer buttons from `Phone`) and pick the
     message's language (the `NAMES` list); both today live in "Try it", which is folded in here and removed.
4. **What you can check yourself**: the existing `Numbers` rows, laid out as one row of four on wide screens (two by
   two on tablets, a list on phones), with the "What is real and what is simulated" link to `Proof`.
5. **Tagline moment**: two lines, the words lighting from muted to forest one by one as the section scrolls in:
   "Vouchsafe prepares. A person approves and files." / "It never files, and it never moves money."
6. **Short FAQ** (5 questions, native `<details>`; answers from facts already in the product and docs):
   - Does Vouchsafe file returns or move money? (No; it prepares, a person approves and files.)
   - Who does it message, and in which language? (The right person, in the language they chose; 11 languages.)
   - What does the CA approve? (The exact words; change one letter and the approval no longer counts.)
   - What happens to a bill nobody ordered? (The CA decides; nothing is rejected on its own.)
   - Is this real data? (No: every bill is fictional and the GST portal is simulated.)
7. **Footer**: the existing line, and "Sign in" again.

Removed: `FilmStage`'s scroll timeline (`filmTimeline.js`), `TryIt.jsx`, and the hero's "Watch it, step by step".
Kept and reused: `Landing.jsx` helpers, `phases.js`, `Proof.jsx`, the FilmStage still components (moved to a
`DeskStage.jsx` or kept in FilmStage.jsx without the timeline), `Steps.jsx` pieces where the desk needs them.

## Motion (better-motion values; the current motion is rejected)
Dakshan, 13 Dec: the current motion "takes too long, bad transitions, and doesn't check any of the good UI boxes".
What made it so, and what replaces it:
- **Long scroll runways** (the film needed 4,225 px of scrolling to play): gone. Nothing waits on the scroll; the desk
  plays on time and on clicks.
- **Lenis smooth scrolling**: removed. It puts a lag on every wheel turn, which is part of why the page felt slow.
  The browser's own scrolling stays (with `scroll-behavior: smooth` only for in-page links, off under reduced motion).
- **Big, slow transitions** (a stamp landing at 1.8×, long eases): replaced by small, fast ones with exact values.
- **Interruptible**: every change can be reversed mid-way (CSS transitions, not fixed keyframes), and a click always
  wins over the auto-play at once.

The motion that stays, all of it:
- Desk step change: the outgoing still exits in 150 ms (opacity, 4 px blur, −12 px y), the incoming enters in 250 ms
  (opacity, 4 px blur, 12 px y), `ease-out`, overlapping so there is never an empty frame; the bill does not move.
  The rail's marker slides between steps in 250 ms.
- Case switch: the bill cross-fades in 200 ms (no rotation, no scale); the desk goes back to step 1.
- Hero entrance, once on first load: headline, line, case switch, then the desk, 80 ms apart, 300 ms each (opacity,
  12 px y). Total under 600 ms; the page is usable from the first frame (nothing hidden waits for JS).
- Tagline: each word turns from muted to forest as it crosses the middle of the screen, colour only (no movement),
  with CSS scroll-driven animation where supported and an IntersectionObserver fallback; once.
- Sections 4 and 6: no entrance animation. They are just there.
- Buttons press to 0.96 over 150 ms; hover colour changes 150 ms, behind `@media (hover: hover)`.
- Transitions name their properties, never `all`; only `transform`, `opacity`, `filter` and colour animate.
- Reduced motion: no auto-play (the desk shows step 1 and waits for clicks), no blur or movement, 150 ms opacity
  cross-fades only, tagline at full colour.
- GSAP: not needed for any of this, so the landing stops loading it (and Lenis); `motion.js` and `filmTimeline.js`
  go. The packages stay only if something else in the app imports them; otherwise they are removed.
- Every animation is checked slowed to a tenth of its speed (better-motion's slow-motion pass) before it is called done.

## Layout and type (better-layout, better-typography, better-ui)
- One content width (`max-w-6xl`), one set of edges. Space groups things: 8 px within a group, 16–24 px between
  groups, 64 px between sections (down from the current 64–80 px plus tall films). No separator lines where space
  carries the structure.
- Type: keep the current pair, Dakshan's call on 13 Dec (he weighed Anek and chose to keep it): Fraunces for
  headings and big figures, the system sans with the Noto Sans fallbacks for every Indian script. Heading sizes step down by level; body 16 px at 1.5–1.6; headings `text-wrap: balance`, paragraphs
  `pretty`; figures `tabular-nums`; measure capped near 70 characters.
- Desk surface: one radius family; inner radius = outer minus padding; depth by a soft layered shadow on the desk
  only, borders kept for the rail and inputs. Icons stay lucide, stroke matched to text weight.
- Hover styles only under `@media (hover: hover)`. Every control keeps a visible focus ring and a 44 px target.
- Checked at 320, 390, 768, 1024 and 1440 px, and 200% zoom: nothing clipped, no horizontal scroll, the primary
  action in the first screen.

## Success
- Page height ≤ 2,600 px at 1024×768 with the W1 case and English (measured with `document.documentElement.scrollHeight`).
- A visitor sees all five steps of a case without scrolling, at 1024×768 and above.
- No console errors; `npm run build` and `npm test` pass; the landing works with motion reduced and with JS-loaded
  data failing (the existing "could not be loaded" messages).

## Order
1. This landing (its own PR, on `dakshan/landing-desk`, based on `dakshan/auth-page`).
2. Then the app pages: a `better-interface` review of the Today, Cases and a case page, reported as one ranked list
   for Dakshan to pick from before anything changes.

## Calls I made (Dakshan to check)
- Auto-advance at 4.5 s per step, pausing on hover/focus/click, with a pause button.
- "Try it" folds into the desk's answer step rather than staying a section.
- The tagline wording and the five FAQ questions above.
- No custom cursor, magnetic buttons or mouse parallax.
- Lenis and GSAP dropped from the landing (see Motion): plain CSS transitions do everything the desk needs, faster.

## Left to the builder
- Component split, exact rail markup, how the still components are moved, skeletons while data loads.
