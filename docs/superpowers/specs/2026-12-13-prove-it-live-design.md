# Prove it live, and make it touchable (13 Dec 2026)

## Why

Three outside reviews of the public demo agree: the agent loop (ask the person who received the goods, read their
answer in their language, guard every figure, hand the decision to the CA) is the strongest thing we have, but a
visitor sees (1) "matched by keywords" in Ask and recorded replies, so the AI looks canned; (2) the agent's best
moments only after digging; (3) no money consequence in plain words; (4) claims they have to take on trust.
Goal: the most scoring demo today, without adding breadth. Every change is something a visitor sees or touches.

## Goals

1. **Live AI on the public demo.** With a key set on the host, Ask picks the question with the AI, a reply typed in
   any language is read by the AI, and an Ask answer in another language is translated live. Each live answer says
   which AI read it. When the AI is busy, refused or slow, the recorded path answers and says so.
2. **"See it in 3 minutes."** One button on the landing opens the demo signed in and starts a short guided path:
   the bill on the portal with no bill in the books → a translation with a wrong amount blocked by the guard →
   the Tamil (or any) question approved → the staff answer "never ordered" → the CA's decision → the audit line.
3. **Cash consequence.** Wherever held credit is shown to the owner or CA (Return pack, owner view, Today), one line:
   "₹X more to pay in cash this month while these bills wait", with the assumption stated.
4. **Tamper test in one click.** Audit page: "Change one rupee in a copy and check it" shows where the copy stops
   agreeing, without uploading a file.
5. **Reader README section.** Claim → the test that proves it; real vs simulated; known gaps.

## Non-goals

New pages or modules (notices, cash forecast, Tally export, scorecards). Changing the recorded scripted flow.
Live bill-photo reading on the public demo (photo samples stay replayed: they are slow and cost the most).

## Anti-goals

- Real data through the free tier: the public demo stays fictional only; `--real` keeps its paid-key gate.
- A live answer that changes a figure: the number guard stays on every live output, as today.
- A demo that breaks when the free tier is rate-limited: every live call has a recorded fallback.
- Rival names in repo files, commits or PRs.

## Approaches considered

- **A (picked): prove it live and make it touchable**: the five goals above. Plays to the agent depth every review
  credits; adds no simulated pages.
- **B: breadth** (notice helper, supplier scorecard, cash forecast, Tally export): matches rivals page for page; the
  reviews advise against it and it adds more generated data. Not picked.
- **Add-on, later if time: proactive supplier sweep** before the GSTR-1 date. Not in this design.

## Decided how

**Live AI mode for the fictional demo.** A new flag (`--live-ai`, also `LIVE_AI=1` from the host's environment)
allowed on a public host only when the data is the fictional sample (the existing guard on public hosts stays for
`--live`, channels and real data). In this mode, per workspace:
- **Reading a reply:** the scripted demo sentences and buttons keep their recorded reading (fast, the guided path
  relies on them); any other text goes to the AI's reply reader; on any AI error, the offline word match reads it.
- **Translating:** a recorded translation first; a text with none goes to the AI; on error, as today (English,
  labelled).
- **Ask:** the AI picks the question; on error the keyword match answers and the note says so.
- **Bill photos:** unchanged (replayed samples).
- **Provenance on screen:** Ask shows "Answered with <provider> · figures checked by Vouchsafe" or "Matched by
  keywords (AI busy)". A reply read by the AI shows "Read by <provider>" on the case timeline; a recorded or
  word-matched reading says "Read by the demo's recorded rules".
- **Time limit:** each live call gives up after about 8 s and falls back, so a slow free tier never hangs a click.
- **Host:** Render gets `LIVE_AI=1` and a `GEMINI_API_KEY` (Dakshan adds the key himself; fictional data only, which
  the free tier allows). Without a key, the demo behaves exactly as today.

**See it in 3 minutes.** Reuse the presenter's demo guide (`DemoGuide`, `guide.js` picks the cases): a second, short
step list for visitors that includes the "Try to break it" wrong-amount fault on the W1 case. A landing button signs in
with the demo login and opens it. Each step names the button to press; the visitor presses it (approvals stay a
person's).

**Cash consequence.** The figure is the GST held back on open cases (`credit.breakdown` → `at_stake_parts.held`),
which the Return pack already shows. Words: "₹X more to pay in cash this month while these bills wait (if your GST
due is more than your credit)". Computed in Python, passes the guard where it goes into owner text; translated with
the owner view's other lines.

**Tamper test.** On the Audit page: take the exported copy in the browser, change one rupee figure in one event's
text, call the existing `/api/audit/verify`, show "Changed one rupee in event N: the copy stops agreeing at event N."
and a button to check the untouched copy ("agrees").

**Reader README.** A section near the top of README.md: a table of 8–12 claims, each with the test file and test name
that proves it; a real / simulated table; known gaps (live accuracy unmeasured on real bills, WhatsApp locked,
field run pending).

## Calls made after the builder check (Claude's; Dakshan can override)

1. **A budget on the shared key.** Live AI calls are counted: at most 200 a day for the whole demo and 25 per
   visitor's copy; past either, the recorded path answers with "AI limit reached for today, recorded reading". A
   visitor on the day meets a fresh daily budget; a script cannot drain it for everyone.
2. **A narrow flag, not the live path.** `make_app` gets `live_ai`, separate from `real`. It switches only the reply
   reader, translation and Ask. Audio, saved cases, photo reading and real delivery stay as in the demo today.
3. **Provider label from what answered.** Gemini first; Groq as its backup if its key is set (both free tiers,
   fictional data only). The label shows the one that answered (`llm.LAST`).
4. **The guided path stays on the scripted replies.** Buttons and the scripted sentences keep their recorded reading,
   so the short path never stalls; anything else a visitor types goes to the AI. A step that asks the visitor to type
   their own reply says the AI reads it and the case may go another way.
5. **The visitor button uses the existing demo start** (the private practice copy, as "Use the demo login" does) and
   picks cases the way the presenter's guide does (`guide.js`), so no case id is hard-coded; within the copy limits,
   a visitor who already has a copy reuses it.
6. **Cash line hidden at zero.** Shown only when held credit is above zero, on Return pack, owner view and Today.
7. **Tamper test.** Change the first rupee figure found in the copy's events (else one character of the first
   event); the verifier already reports the first event that stops agreeing.

## Left to the builder

Exact copy on buttons and notes (plain, short); where the provenance tag sits on the case timeline; which visitor-path
steps reuse existing STEPS text; the README's exact claim list (must match tests that exist).

## Done when

- Without a key: the suite passes and the demo behaves as before.
- With a key (local run with `--live-ai`): Ask answers a question phrased oddly ("kitna paisa atka hai?") and says
  which AI answered; a typed reply in Hindi/Tamil not in the script is read by the AI and the case moves; a forced AI
  error falls back with the note.
- A landing button reaches the short path signed in; every step's button exists.
- Return pack, owner view and Today show the cash line with the same figure.
- Audit's one-click tamper shows the break and the clean check.
- README has the claim → test table; every named test exists.
