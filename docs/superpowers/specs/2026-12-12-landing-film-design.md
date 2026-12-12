# The landing film: one bill, scrubbed by scroll

Status: design, waiting for approval. Calls the designer made on their own are marked *(My call)*. It replaces `docs/LANDING_FILM.md` (generated footage), which is withdrawn.

## 1. Intent

The landing at `/` already tells one bill's story in nine steps, but as a long stack of cards. It needs to feel like one
product moving: a short film that plays as the visitor scrolls, the way a laptop's lid opens as you scroll its product
page, and that explains in under a minute what Vouchsafe does and why a person stays in charge.

The film is built from our own interface, drawn in the page. That is the only way to keep its one rule:

> **One bill is on screen from the first frame to the last.** It moves, tilts and scales. It never disappears, folds,
> splits or turns into anything else. Everything else in the film happens around it or on it.

Generated video could not keep that rule: each generated shot made its own bill, so the bill vanished, folded or changed
between shots, and the cut between shots made the story unreadable.

### Goals

- A visitor who scrolls once, top to bottom, can say what Vouchsafe does: it finds the GST problem on a bill, asks the right
  person in their language, waits for a person to approve, and prepares the return for a person to file.
- Every phase reads as **problem, then fix**.
- Seamless: no cut, no swap, no fade to black. Scroll down plays it, scroll up rewinds it, stopping holds it.
- Light and fast: no video file, no frame sequence. First paint unchanged (CLS stays 0).

### Non-goals

- Explaining every rule, every page or every feature. The film is five ideas, not a tour.
- Being the place the visitor clicks. The hands-on parts move to "Try it yourself", after the film.
- Sound, voice-over or autoplay without scroll.

### Anti-goals (a failure even if it plays perfectly)

- The bill leaves the frame, or something stands in for it.
- A cut, or a moment where one picture is replaced by another.
- The film reads like a stock "AI product" animation: glowing particles, gradient blobs, floating dashboards.
- A big stamp is the climax. The climax is the bill settling into its GSTR-3B row.
- Words that are hard to read because the film moves behind them.

## 2. Constraints

- **Repo is public:** no competitor names or strategy talk in this doc, the code or the commits.
- **Every figure comes from the case** (`b.amount`, `b.tax`, `b.later.gstr3b`, the draft text, the hash). The film never
  shows a number the app did not compute. Fictional data only, labelled.
- **Every case is first-class:** the film follows whichever bill the visitor picks in the hero (on the portal with no
  bill, not on GSTR-2B, registration cancelled). Copy that differs by case is written for each.
- **Every language:** the drafted message is shown in the bill's language (`b.lang`), like the Draft step today.
- **First paint:** `index.html`'s static first paint must still match the page before data arrives. Nothing below the
  hero may appear and then move.
- **Motion only where wanted:** `WANTS_MOTION` (1024 px and wider, motion allowed). GSAP and Lenis stay dynamic imports
  loaded on idle, as today.
- **Accessible:** the film is decorative (`aria-hidden`); the words carry the whole story as real headings and text, in
  order, readable with no motion and no JavaScript. Keyboard users skip it naturally.

## 3. Approaches considered

1. **Generated footage, cut into frames and scrubbed on a canvas.** Tried on 12 Dec. Rejected: the bill could not stay one
   object across shots, every join was a cut, and the footage alone made no sense. Also heavy to load.
2. **A pinned stage beside the words that swaps to each step's real screen.** Rejected: each swap is a cut, which is the
   thing to avoid, and nine full-size screens do not fit one stage.
3. **Our own interface drawn in the page, one GSAP timeline scrubbed by scroll, one bill throughout.** Picked. It keeps the
   one-bill rule by construction, it is seamless because nothing is replaced, it is light, it uses the case's real
   figures and languages, and it looks like nothing but this product.

## 4. Layout

Two columns on desktop, weighted towards the middle so they read as one composition.

```
┌──────────── left column ────────────┬──────────── right column ───────────┐
│                                     │░░░░░░░░░░░░░░░░░░░░░░░░░░░░         │
│        GST on a bill you paid      ░│░        ┌────────┐          ░         │
│        is stuck.                  ░░│░        │  bill  │──┐ GSTR-2B░        │
│                                   ░░│░        └────────┘  └──────  ░        │
│        Vouchsafe reads every       ░│░  (film: blurred, faded,   ░         │
│        bill and checks it…          │░   bleeding left)           ░        │
└─────────────────────────────────────┴─────────────────────────────────────┘
```

- **Left column, the words:** centred within the column. Each phase is a problem line (the larger, display serif) and a
  fix line (body size) under it, with a short "who acts" line under the fix. No eyebrow labels, no capitals labels.
  Phases are a real sequence, so a small phase number before the problem line is allowed.
- **Right column, the film:** pinned while the five phases scroll past. Its box starts at the centre line and runs to the
  page edge. The whole film layer is blurred and faded, and its left edge is masked to a soft fade that runs under the
  words, so the two columns overlap.
- **Proposed values (builder tunes by eye):** film `opacity: 0.45`, `filter: blur(3px)`, left-edge mask fading over the
  last 20% of the left column. The bill must still read as a bill at a glance; if blur hides that, reduce blur before
  raising opacity.
- **Word legibility:** the words sit on the page's paper colour; where the film bleeds under them, a soft paper-coloured
  glow behind the text block keeps contrast at WCAG AA.

## 5. The film

One timeline, five phases, roughly equal scroll length each (about 110vh per phase, 550vh in all, builder tunes). Each
phase's last moments overlap the next phase's first, so something is always moving. Scrub with a short smoothing
(`scrub: 0.6`, as today) and no snapping.

The bill is the hero's `Bill` (`.slip`) for the picked case, same component, same data. Around it, the film draws small
pieces of our own interface, all fed by the case.

| Phase | Problem line (left) | Fix line (left) | What the film does (right) |
|---|---|---|---|
| 1 | Per case: *GST on a bill you paid is stuck.* (not on GSTR-2B) / *The portal shows a purchase your books do not.* (no bill) / *A supplier's registration was cancelled.* (cancelled) | Vouchsafe reads every bill and checks it against what the GST portal holds. | The bill alone, then the portal's record (the GSTR-2B or registration card) slides in beside it. A line joins them; the side that is wrong lights amber with a cross and its words. A figure counts up from zero to the case's own figure: not on GSTR-2B, the GST held back (`b.amount`); no bill, the GST on the portal's invoice (`b.tax`), labelled "GST on it"; cancelled, the GST at risk (`b.amount`). *(My call: the label always says what the figure is; nothing is called "held back" unless it is.)* |
| 2 | Someone has to ask the supplier, in words they will read. (cancelled: *There is no one to ask.*) | It drafts the question in that person's language, and checks every figure against the case. (cancelled: *It gathers the evidence for the CA.*) | A message card grows out of the bill's lit figure, in the bill's language. That same figure in the message gets a check ring: the number guard. |
| 3 | Nothing should go out without a person. | A person approves the exact words. Change one letter and the approval no longer counts. (cancelled: the note to the CA is approved the same way.) | A hold bar under the message fills; the message's fingerprint (its real SHA-256, shortened) appears under it; a small "Approved" mark lands on the message, not on the bill. |
| 4 | Per case: *Answers come slowly, to a CA with many clients.* (no bill, not on GSTR-2B) / *The evidence is scattered across papers and portals.* (cancelled) | Per case: *The shop's answer lands on the case, and the CA decides.* (no bill) / *Vouchsafe checks the portal every day until the bill shows.* (not on GSTR-2B) / *The evidence is gathered on the case, and the CA decides.* (cancelled) | No bill: the message moves into a phone outline and is sent; the shop's reply comes back as "never ordered" (the one reply that needs the CA), then the CA's real choices from `b.later.decision.options` appear beside the bill, none picked: the CA decides, the film does not. Not on GSTR-2B: the message goes to the supplier; a day counter runs through `b.later.timeline`'s portal checks; the GSTR-2B card beside the bill turns from amber to found, with `b.later.outcome`'s words. Cancelled: no phone; the evidence list (`b.evidence`) builds beside the bill, then the CA's choices appear, none picked. *(My calls: the film plays one fixed reply per case; the reply picker stays hands-on in Try it yourself.)* |
| 5 | Return day is when mistakes cost money. | The GSTR-3B figures come from code, ready to check. A person files. | Everything else recedes. The bill moves down into its line of the GSTR-3B Table 4 summary, which lights. Final frame: the bill resting in its row, the total above it, and the line "A person files." |

Rules for the pieces around the bill:

- They enter by moving in from the bill or from the column edge, never by popping in. They leave by receding (scale
  down, fade) while the next piece is already arriving.
- The bill moves only by `x`, `y`, `scale` (0.8 to 1.1) and `rotate` (within ±4°). Its contents never change during the
  film; its lit figure is a highlight drawn over it.
- One piece of motion leads at a time; at most two pieces move together during an overlap.
- Easing: `none` on the scrubbed timeline (the scroll is the easing); short eases only inside a piece's own entrance.

## 6. Look

The film is part of the page's existing paper-trail look. It keeps the brand tokens rather than inventing new ones:

- Paper `#F9F7F2`, ink `#0C2B22`, accent teal `#376769` (tint `#E0EAE9`), amber for "wrong side" (the existing
  `bg-amber-100`/`text-amber-800`), stamp vermilion `#A8321C` used only for the small Approved mark.
- Fraunces for the problem lines (display), the system sans for fix lines and everything in the film.
- The film's pieces use the app's own shapes: the scalloped `.slip`, the record card, the `.handset` phone, the 3B table.
  No new decoration, no gradients, no glow.
- The one bold thing on the page is the bill travelling through the film. The words beside it stay quiet.

## 7. The rest of the page

```
hero (unchanged: question, pick a bill, the bill on the counter)
  ↓  the hero's bill is the film's bill: it moves from the hero into the film's column as the film starts
film (five phases)
try it yourself (compact)
numbers you can check (unchanged)
footer (unchanged)
```

- **Try it yourself:** one compact section after the film, on the bill the visitor picked. Nothing that works today is
  lost; it is regrouped. *(My call: the rule cards and the 3B pack are the proof a CA looks for, so they stay.)*
  - Read the bill photo (`ReadStep`).
  - The rule cards with law citations and deadlines (`CheckStep`'s cards).
  - Switch the message's language (`DraftStep`) and "What if the AI changed the amount?" (`GuardStep`).
  - Hold to approve (`ApproveStep`).
  - The answer: the shop's reply picker (no bill), the supplier's day-by-day checks (not on GSTR-2B), or the evidence list
    (cancelled), followed by the CA's choices (`DecideStep`).
  - The GSTR-3B line and the link to the full return pack (`PrepareStep`).
  - Links to "Open the CA's day" and "Follow this case".
  Laid out tighter than today's chapters, in the same order as the film's phases, each group under its phase's number.
- **The nine chapter cards and the "whose turn" rail go.** "Whose turn" survives as the small line under each phase's
  fix line (Software, the shop or supplier, the CA, you).
- **Phones, tablets, reduced motion:** no pinning and no scrub. Each phase is the words, then one still, sharp picture of
  that phase's last frame (rendered by the same components in their end state, not an image file), stacked.
- **No JavaScript:** the `index.html` fallback story is rewritten to the five phases.

## 8. What changes in the code

- New: the film component (words plus film layer) and its scroll timeline, in `components/landing/`.
- `motion.js`: drop the chapter-panel rise and the frame-scrub hook; start the film timeline instead. Keep Lenis, the
  idle loading and the `ResizeObserver` refresh.
- `Tour.jsx`: hero, then film, then Try it yourself, then Numbers. `STEPS` becomes five phases with ids for anchors.
- Remove: `Film.jsx`, `filmScrub.js`, `src/film.json`, the film CSS in `index.css`, `docs/LANDING_FILM.md`.
- `frontend/index.html`: the first-paint keep-list and the no-JavaScript story follow the new ids.
- `tests/test_landing.py`: its step regex and the keep-list test follow the new phase ids; add a test that every phase has
  copy for every case kind.
- README, CHANGELOG, PLAN as the working rules ask.

## 9. Done when

- Scrolling the desktop page top to bottom plays the film with the bill visible in every frame (checked by screenshots at
  every 5% of the film), and scrolling up plays it back.
- The three case kinds each play with their own figures and copy, and the message shows in the bill's language.
- CLS 0 at 1440 and 390 wide; the page is usable with motion reduced and with JavaScript off.
- `uv run pytest -q` and `npm run build` pass.

## 10. Left to the builder

- Exact scroll lengths, blur, opacity and the bleed mask, tuned by eye with screenshots.
- How far the hero bill travels into the film, as long as it is the same element moving and never duplicated.
- Pixel layout of each piece around the bill.
