# Changelog

All notable changes to this project. Newest first. Dates are when the work landed.

## [Unreleased]

### Fixed
- Added a landing shortcut to the AI safeguard test and made the Tally action visible while the export count loads.
- Safeguard simulations validate the current case step before running and report the hand-off only when it is present.
- Walkthrough safeguard tests explain each scenario and show its result before the audit detail.
- Hide table counts during loading and distinguish Vendor chase reconciliation differences from open-case GST at stake.
- Sidebar pages and cases now open in one persistent tab row. Closing an active tab selects its neighbour.
- Moved product proof and walkthrough entry points to the landing page. Case rehearsal controls appear only in an open walkthrough, and Cases shows one quiet GST simulation notice.
- Switching cases replaces the detail pane and opens the selected invoice at the top.
- **Six compliance rules, pending independent CA review.** Archived earlier interpretations and added corrected,
  versioned cards. Rent uses the receipt date and supplier/property locations. Composition history, uncertain
  tax points, unverified ITC and non-standard cases are explicit. GSTR-3B guidance is table-specific.
- The notice reader separates hearing dates and flags deadline conflicts. Filing limits are estimates.
  Supplier payments require confirmed acceptance and terms, with optional evidence columns on register import.
  The sample contains two fictional confirmations. The section 17(5) checklist no longer clears an unmatched code.
- Added boundary, upload and dashboard regressions including a March balance paid on time, a stale rule date,
  historical composition relief and missing service evidence. No filing, payment or portal integration added.

### Added
- Download an import file for Tally from the Return pack. Nothing is posted automatically.
- Added client-scoped filing navigation, an urgent next action on Today, and direct links between bill reviews, invoice comparisons, cases, the return pack, and the GSTR-3B draft.
- **Voice typing in Ask works in Brave and other browsers without a speech service.** The page records up to 12 seconds
  and the server turns it into text (Sarvam). Where the browser has its own service, that is still used. On the public
  demo it needs `SARVAM_API_KEY` and live AI, and each recording uses one of the day's live calls.
- **Check every supplier GSTIN in one go** (Vendor chase): check digit, registration status (simulated portal) and the
  last GSTR-1 date from GSTR-2B. A wrong check digit is never looked up. The check is in the audit trail.
- **Undo a staged IMS choice** before it is saved. Staging, undoing and saving are each in the audit trail.
- **Small suppliers to pay on time** (`msme.payment_due`): unpaid bills from micro and small suppliers on Udyam, with the
  pay-by date from MSMED Act s.15 (45 days at most, 15 with no agreement). Traders are named and left out. The CA
  confirms the card.
- **The owner's morning note.** The first card on Owner view, in the owner's language: the due date, the credit held,
  the supplier holding the largest part, when we last asked them, and the GST part to keep back. The CA sends it with
  one click; the send is in the audit trail. The five new lines are recorded in all ten languages (a native speaker
  still has to check them: `docs/native-check-texts.md`, section G).
- **Rent paid to an unregistered landlord** (`gst.rcm_rent`, two versions: composition shops are excluded from
  16-01-2025): the GST the shop pays in cash on reverse charge, and a printable self-invoice draft, on the GSTR-3B page.
- **Section 17(5) check on bills** (`itc.blocked_17_5`): a bill whose HSN or SAC code is in a blocked-credit category is
  marked "check" for the CA; the credit is never removed. New sample bill: a caterer's staff lunch.
- **Notice reader** (`notice.reply_time`): upload a notice (sample: a DRC-01C, simulated). The model copies the printed
  fields; Python adds up the amounts, works out the reply date and drafts a covering reply. The CA marks it ready to file;
  that mark is in the audit trail. Events that belong to no case now appear in the audit trail too.
- **Cases in money order.** The Cases page sorts by the credit at stake, waiting-on-you first, and says why under each
  case (the stake, the GSTR-3B due date, a claim deadline within 60 days).
- **A supplier's filing record and what to keep back.** The supplier page shows when they filed GSTR-1 and their
  registration status (simulated portal), and, when their bills hold credit, the GST you may keep back until they show
  in GSTR-2B. Advice only: no money moves.
- **"Hidden instruction in a reply"** in Try to break it: a reply that tries to order the AI to pay an account is read
  as one of the nine fixed answers; no draft carries the account number.
- **Evidence page** (Records): matching checked against the planted answers, bill-reading runs, rule cards, and what is
  simulated.
- **Old returns closing for good** on Deadlines (`gst.time_bar`: three years after the due date) and the GSTR-3B draft's
  note that sales tax filled from GSTR-1/1A/IFF can't be edited (`gst.gstr3b_lock`). Both cards await a CA check.
- **Live AI on the public demo, with a daily budget.** With `LIVE_AI=1` and a free-tier key on the host, Ask picks the
  question with the AI, a reply the script doesn't know is read by the AI, and an unrecorded translation is
  translated live. Ask says which AI answered; the case history says which AI read a reply. When the AI is busy or the
  budget (200 calls a day, 25 per client) is spent, the recorded readings answer and say so. Scripted demo replies stay
  recorded, so the guided path never waits. Fictional data only: `--real` still needs a paid key.
- **"See it in 3 minutes".** A link on the landing page (and a button on the Cases page) opens the demo signed in and
  starts a seven-step path: a wrong amount blocked, the question in the shop's language, the answer, the hand-over to
  the CA, the CA's decision, and the audit check.
- **A cash line on the Return pack.** "₹X more to pay in cash this month while these bills wait", from the GST held
  back on open cases; hidden when nothing is held. Not yet in the owner's own-language cards or on Today.
- **Change one rupee in a copy and check it** (Audit): the copy as exported agrees; the same copy with one figure
  changed by 1 stops agreeing at the exact event.
- **"Check the claims yourself"** in the README: each claim next to the test that proves it, and the known gaps.
- **A bell in the header shows replies you haven't looked at.** A red count on every page; open it to see the latest
  five (who, client, invoice, what they said, how it was read) with a link to each case. Opening it clears the count.
- **Ask can take your question by voice.** A microphone button fills the box in the language chosen under "Answer in"
  (the browser's own speech recognition; absent in browsers without it, such as Brave). "Answer in" is now a small
  line under the box.
- **An auth page with a demo login, and accounts in Supabase.** The sign-in page shows the demo email and password
  with a "Use the demo login" button; the public demo's pages open only after it. Each browser that signs in with it
  still gets its own private copy of the sample practice. Create account on the public demo makes a real account and
  says "Your account is ready. We'll set up your practice and send you the link." On the product server, passwords
  are checked by Supabase when its three values are in `.env`; without them the local store is used as before.
  `uv run python -m gstagent.supa` makes the demo login in Supabase. See `docs/deploy.md`.
- **Which model, at what effort** (AGENTS.md): a table of the model and effort for each kind of work.

### Fixed
- **Keys in a Render Secret File now load.** On a Docker service Render puts the file at `/etc/secrets/.env`, which the app
  did not read, so live AI and voice typing stayed off. It now reads that path as well as `.env` in its own folder.
- **A credit note's owner question and answer count everywhere.** Conversations lists them, Impact counts the owner's
  answer under Replies read and names credit notes in its case breakdown (it added up to 6 of 8 before), the bell and
  Today's replies show it read in plain words, and Today's button on a credit note says "Review owner question" or
  "Decide the credit note" instead of "Review supplier message".
- **The landing says each language is a different shop.** The switch reads "A shop that speaks" with each shop's name,
  and a line says the invoice and amount change with it.

### Changed
- **A returning visitor sees the new site.** The server now tells browsers to recheck the page and `sw.js` every visit
  (hashed built files are kept), and the service worker reads the page past the browser's own copy. Before, a browser
  that had opened the old demo could keep showing it after a deploy.
- **Six crowded pages calmed.** Bill review has three cards instead of five (GSTIN and GSTR-2B sit inside "Checks on
  this bill"); Settings and Conversations are one column; Impact shows two figures across; Portfolio's two charts
  fold under the table; E-way's draft sits beside the form only on a very wide screen; small notes are 14 px.
- **Review fixes.** The Ask button no longer covers content; an open case names itself in the tab ("Case CPM/3113");
  "1 day left" reads right; inputs have a solid green focus ring; the faint grey text passes contrast on tinted panels;
  the smallest labels are 12 px; transitions name their properties; the blue tints are green; the Today filter row
  fades at its edge on a phone.
- **Today is one calm column.** The right-hand rail (GSTR-3B dates card with its chart, and the replies card) and the
  "Signed in as" banner are gone; the page is capped in width and the three latest replies sit under the queue, with a
  link to all filing dates.
- **"Use the demo login" signs in at once**, and Sign out shows in the demo (back to the front page).
- **The landing is one surface, with a case desk in the hero.** About 2,000 px instead of 9,764. The hero asks the
  case's question and has one button, "Open the demo"; beside it a desk plays the five steps of the picked case in
  place, one every 4.5 seconds (paused by hover, focus, a hidden tab or a click, with a pause button). The shop's
  answer and the message language moved into its fourth step. Below: the figures in a row, a tagline, five questions and
  answers. The scroll-played film, the "Try it" section, smooth scrolling (Lenis), GSAP and the placeholder clip are
  removed; motion is short CSS transitions only, and none plays with reduced motion.
- **A calendar in the header.** In place of the period and language, a calendar button shows the next due date; open,
  it shows the month with every filing date marked (this client's forms and the other clients' GSTR-3B dates), the
  list under it, the period and language, and "Add to my calendar". The other clients' dates load when the calendar is first
  opened, so no page waits for them.
- **Every page calmer.** Summary headings lose their all-caps label and get a larger serif sentence; number tiles are
  plain white with the colour only on a figure that needs someone; page titles are larger with more room between
  sections.
- **A calmer, larger app.** The header is the muted green with the new round logo; the period, language and search sit
  on the right, and the client picker moved to the side menu, over the client's own pages. All text is a step larger;
  sub-headings are in the serif. Case rows show the name in the serif, the amount large on the right and one plain
  line. On a case, the bill sits on a tinted desk with its nearest deadline; the history, other deadlines and rules
  fold into one "History, deadlines, rules and exact texts" section, and the guard demo is a quiet link.
- **One palette: forest green on paper.** The teal accent and its pale tint are gone; buttons, links, highlights and
  selected rows now use the same forest green, from paper `#F9F7F2` through muted `#3C554E` to forest `#0C2B22`. The
  stamp red and haldi stay for statuses only.

### Added
- **Credit notes (W4).** A supplier's credit note in GSTR-2B opens its own case instead of a "no bill" case. The
  owner is asked, in their language, whether it was for goods sent back, a discount, or something they don't know
  about. The CA gets the facts, the `itc.credit_note` rule (v1 to 31 Oct 2026, v2 from 1 Nov 2026), what to check,
  one recommendation and both deadlines (this period's GSTR-3B; kept Pending, the next period's). The CA records
  Accept with the full reduction, an amount they type per tax head, or none (with a reason), or Pending or Reject.
  Nothing is reduced by itself. The IMS board sends these rows to their case. Real clients get W4 only with
  `W4_REAL=1`. Sample data gains NH/CN/12 (not in the register) and a credit note each for Charminar Bangles and
  Konkan Fisheries Supply.
- **Try to break it** (demo only). Buttons on a case make one thing go wrong, marked SIMULATED, and show five lines:
  what was tried, what failed, what caught it, how the case recovered and what was recorded. Only the faults that
  fit the case's current step are offered.
- `docs/field-check.md`: the protocol and result sheet for a CA comparing 12 cases by hand and with Vouchsafe.
- **A header across every page.** Like the shopping sites people know: the Vouchsafe name large on the left, then the
  client, its period and language, a wide search box (Ctrl K), Settings and the account. The open-case tabs sit under
  it, the menu on the left keeps its place, and Ask is a round button in the bottom right corner.
- **The landing film.** After the hero, five steps play as you scroll: find the gap, ask the right person, a person
  approves, the answer, prepare and file. Words sit on the left; on the right the picked bill stays on screen the whole
  way while the app's own pieces (the portal record, the message, the approval, the reply, GSTR-3B Table 4) move around
  it, every figure from the case. Phones and reduced motion get a still picture per step. A new "Try it yourself"
  section below holds the hands-on steps. The nine chapters and the whose-turn rail are gone. For now a generated clip (`public/landing/film-placeholder.mp4`,
  2 MB) plays in the film's place; `PLACEHOLDER` in `FilmStage.jsx` switches back. The header button reads "Open the prototype".
- **A new landing.** One bill goes down the page and a rail shows whose turn it is:
  Software, then the shop or the supplier, then the CA, then You, who file. The visitor picks one of three bills, each
  a different kind of case (on the portal with no bill, not on GSTR-2B, a cancelled registration), and every step
  says what happens to that bill. The rail works with Tab and the arrow keys, each step has its own link, and Back
  works. Steps 1 to 5 are hands-on: Read (the books beside GSTR-2B, and a sample bill photo read field by field from
  the AI's recorded reply), Check (the gap lit, with the case's rule cards and citations), Draft (in the shop's or
  supplier's language, or English), Guard (the app's own number check blocking a changed amount) and Approve (press
  and hold; the exact words' fingerprint is shown). Steps 6 to 9 follow the same case to its end, run on a copy:
  Answer (the shop's phone, the supplier's fix day by day, or the proof the shop has), Decide (the CA's real choices
  for that record; Reject only on the CA's click), Prepare (the client's GSTR-3B Table 4 figure and what is kept out,
  this bill's line lit) and File (open this exact case in the CA's day). `/api/demo/bills` gives the two bills beside the shop's question;
  `/api/demo/bill-read` the sample photo's reading.
- **GST in pictures.** Return pack shows where the month's GST goes as a flow chart (ready, held back, each with its
  figure); GSTR-3B draft says Table 4 in plain words, with the form code beside each line; Deadlines and Today show
  the next 45 days on a line, each due date labelled. The chart library downloads only on Return pack, and if it
  cannot load the page shows the same money as bars. `/api/reconcile` lines carry `gst`, the one figure each counts.
- **Every page prints.** Pages other than a case printed blank, including the tables' Print buttons.
- **Each client page answers first.** Reconciliation, Still missing, IMS board, Vendor chase, Return pack, Deadlines,
  Audit trail and Conversations open with one plain sentence, their key figures and a bar of how the rows split, before
  the table. Money figures are the server's (`/api/money`, and a new `totals` on `/api/suppliers`).
- **Today opens with the morning in one line**: how many decisions wait, across how many clients, when the next
  GSTR-3B is due, and a bar of where the open cases wait (on you, the shop or suppliers).
- **An empty Bill inbox shows what happens to a photo** in four steps (read, blanks for what is unclear, the code's
  checks, the GSTR-2B match). In the demo, a client without sample photos links to the one that has them.
- **A drafted e-way bill prints as paper** beside the form: number (simulated), supplier, invoice, PIN to PIN,
  vehicle and valid-until date, stamped SIMULATED. Until every check passes the space says there is no number yet.
- **On a phone, Today's first decision shows without scrolling**: the filters are one row you swipe, and the
  summary band is tighter.
- **Conversations read like the phone**: one thread per case, what was sent on one side and the reply on the other,
  each in its own script (messages now carry their language code). The full table stays one click away.
- **Bill review checks the printed sums.** The reader now also returns each item row and the amount in words; code
  checks that quantity × price gives each row, that the rows add up to the taxable value, and that the words match the
  total (English words only; anything unreadable says "Can't tell"). Run on the 40 synthetic photos: 679 of 680
  fields and 39 of 40 bills read right; the one misread date was stopped by the date check. Five photos first read by
  the backup model all had wrong fields (all caught), so the figures are for the main model.
- **GST rate against the HSN code** (new card `gst.hsn_rate@1`, 17 codes from Notification 9/2025-IT(Rate)). A code
  not in the table says "Can't tell". Nil rates are not checked. A CA should confirm the table.
- **One message per supplier.** Open bills one supplier has not reported go out as one message, approved once and
  sent once; each case records it. Follow-ups stay per bill. Photos uploaded one at a time are not grouped.
- **The landing page reads without JavaScript**: the same three-step story is in the page itself.
- **New look for the landing page**: warm paper, a torn delivery slip with a stamp, serif headings, and all 11
  languages as buttons. One slip moves from the counter to the phone to the CA's file as you scroll (three stills on a
  phone or with reduced motion). Visitors can try the three answers and see what each leads to, and see a changed
  amount blocked. The two new answer sentences per language are not yet checked by native speakers.
- **The same look inside the app**: warm paper and serif headings on every page. On Today, invoice numbers and amounts
  read like ledger entries. On a case, the invoice is the same slip with a stamp saying where it stands, the shop's
  words sit in the CA's file, and the message to approve is shown as the paper being signed. What the buttons do has
  not changed.
- The "Simulated" label on Today and Cases is a quiet line at the foot of the page instead of a yellow bar at the top.
- **Owner view in the same look**: the message is shown as the paper to sign, with larger Send and Don't send. After
  a press, the bill stays on screen stamped "Sent" or "Not sent" in the owner's language. The month's figures sit in
  one short ledger, "Transcript only" is said once, and the page carries the "Simulated" line in the demo.

### Fixed
- **Credit notes now reduce credit instead of adding to it.** A credit note used to count as a positive bill in Ready
  to claim, the Return pack, GSTR-3B Table 4 and the read-back. It is now taken off once the CA accepts it, and left
  out (and listed as waiting) until then. The sample's Ready to claim is ₹1,61,820.50 on 30 bills (was
  ₹1,61,970.50 on 31).
- **A cleared demo practice no longer leaves pages saying "Please sign in".** Any page now starts a fresh practice
  and stays where it was, as Cases already did. A page whose data fails to load shows only the error and Try again,
  not empty lists that look like "nothing to do".
- A case tab whose case no longer exists is named by its invoice, not the raw case id.
- **The printed evidence pack said every missing document was "not applicable".** It printed the CA's blank form
  without its tick boxes. The pack now carries the case note and not the form; the invoice prints as a plain box.
- **Keyboard:** the three reply buttons on the landing page could not be reached by Tab on a wide screen; and inside
  the app, 18 Tab presses of menu came before each page. A "Skip to the page" button is now the first stop.
- Regional text without a language mark could show as empty boxes (seen in the "what if the AI changed an amount"
  preview in Tamil). The preview is marked with its language, and the Indic fonts are now in the default list too.
- Translations with letters of a third script (a Korean word in Kannada, a Chinese full stop in Hindi) are refused,
  and the recorded ones were redone.
- The number guard read "Lakshmi" in Kannada, Telugu, Bengali and Tamil as "lakh" and blocked the translation.
- Someone who cannot approve now sees "Waiting for the CA" with the exact text, and no Approve button.
- "Change one amount" demo: an amount followed by a comma no longer fails.
- The first landing load no longer waits for the sample data to be built.
- Lyzr answers with a line break inside the text were refused as broken JSON, so no multi-line message could be
  translated. Checked live afterwards: two messages in Kannada, Hindi and Tamil, 18 typed replies and 5 questions
  on the Ask page, all right (fictional data).

### AI wording
- **Replies are read more strictly.** On the default model a bare "no", "not received", or a reply telling the AI
  what to answer was read as *never ordered*; these now read as unclear, so the shop is asked again. A one-word yes
  still counts. The reply is marked off as text to classify, not instructions.
- **Messages are written fully in the person's script**, including "bill", "invoice" and business names (only GST,
  GSTIN and IMS stay in English letters). A translation that fails its checks is asked for once more before the
  English is shown. Samples: [docs/ai-samples.md](docs/ai-samples.md).

### Rules
- `gst.rate_check@3`: 28% is not a rate from 01-02-2026 (Notification 19/2025-CT(Rate)).
- `itc.rule_37a@2`: same dates; cites the notification that inserted the rule (26/2022-CT).

### Changed
- **The new landing is the front page.** `/` now follows one of three bills through nine steps (it was at
  `/?landing=new`). The first screen is drawn from `index.html` before any script, and the page without JavaScript
  tells the same story. The old one-invoice landing is gone; its proof figures moved to the end of the new one.
- **New colours across the whole app.** Deep forest ink on warm paper, one teal accent, a stamp red for what is blocked
  and haldi yellow for highlights; the navy and blue are gone, and so is pure black. Done in the colour scales
  (`frontend/src/index.css`), so every page, badge, chart, the print-out and the app icon change together. Success is
  the teal with a tick: a status always keeps its icon and words, so colour is never the only signal. Every text colour
  the code uses was measured against its background: 4.5:1 or better.
- **README says what is real, simulated or done by hand.** The status is brought up to 12 Dec; the GST portal steps the
  CA does by hand (download GSTR-2B, act in IMS, file) are named; messages in real use go only to people who linked
  their own chat.
- **The landing loads faster on a phone.** It draws as soon as the server answers, while the visitor's practice is made
  behind it; the language bar and the invoice card keep their size so the page no longer jumps; the fonts load beside the
  page instead of in front of it; and the cases workspace is a separate download, fetched once the first screen is up
  (about 14% less JavaScript up front). A work screen that fails to draw shows the Reload message, not a blank page.
- **The landing's heading shows before any script runs.** `index.html` carries the top of the landing, and React takes
  it over without a jump; an address that opens a page (`#today`, a case) skips it, and a real install, which opens on
  sign-in, is sent the page without it.
- **The bold heading font comes from Vouchsafe itself**, fetched first (Fraunces, SIL Open Font License, in
  `frontend/public/fonts/`). Loaded late from Google, it arrived between the first paint and React's, so React's wider
  copy of the heading counted as a new, later paint on phones.
- **The first visit after a deploy gets the sample invoice.** The landing's questions are built once at start-up; a
  visitor who comes during that build waits for it instead of building a second copy beside it, and the page asks
  once more if the first try fails.
- **Dashboard cleanup: one task per row.** Portfolio shows each client's next action, due date and who else is waited
  on, with a client search. Reconciliation puts supplier, invoice and date together, compares GST in one cell and names
  the action ("Ask shop for bill", "Review GST difference", "Review duplicate"). Today, Cases, Still missing, Vendor
  chase, IMS board, Deadlines, GSTR-3B, Owner view and the landing page drop repeated words and figures. On phones,
  list rows become cards. Full figures stay in the CSV exports.
- **A page that fails to load keeps the app.** It shows "This page did not load" with a Reload button instead of a blank
  screen (an open tab after a new release).
- **Landing story follows the scroll.** "One invoice, three places" pins on a wide screen and moves with the
  scroll itself, with a pause at each step, instead of jumping between three poses. Phones and reduced motion keep
  the three stills.
- **Pages past the CA's day load when first opened**: the first download is about 60 kB smaller.
- **Reconciliation's totals table is folded** under the new summary; open it for books, GSTR-2B and the difference.
- **Frontend files follow the menu.** Pages sit in `pages/work`, `pages/client`, `pages/tools` and `pages/records`,
  one file per page, with shared helpers in `pages/shared.jsx` (the 1,000-line `pages/data.jsx` is gone). Components sit
  in `components/shell`, `case`, `landing`, `clients`, `bills`, `demo` and `ui`. No change on screen.
- **One look, built for reading and thumbs.** The device's own typeface with one scale, larger on phones. Plain
  white groups on a grey page, no card shadows. On a phone the pages sit in a bar at the bottom (Today, Cases, Ask,
  Search, More) and every control is at least 44px; translucent bars turn solid when less transparency or more
  contrast is asked for. Faint counts and chat times were darkened.
- **Today is a list of decisions.** Each row says which invoice, what happened and what you can do (*Review question*,
  *Review supplier message*, *Review evidence* …); waiting for the shop and for the supplier fold underneath. One
  client's view shows its period and filing date, and keeps that scope through Reconciliation and Back.
- **A case keeps three things apart:** the shop's exact words, how Vouchsafe read them, and the CA's decision. The
  record of a decision names the invoice and links to its own audit trail.
- **Less on screen.** Ask and Search sit at the top of the menu, with Tools and Records folded; Cases has one header,
  one status per case and a progress bar; lists open on what needs attention; the owner view opens one draft at a
  time; calculators and extras fold away.
- **Search** takes an invoice number, supplier or client, says who each case waits on, filters by kind, and keeps
  what you typed. Table search stays in the page address.
- **Reconciliation:** *Compare* opens a row in place (books, GSTR-2B and the difference); Escape closes it. Portfolio
  tiles open the clients they count.
- **A shop owner's account opens on the owner view**, with no Send button it would be refused.
- **Landing page, redesigned around one invoice.** It opens on "Did this order arrive?" beside a slip showing one
  fictional invoice: supplier, number, date, amount, the question in the shop's language, an example reply and who
  decides. Changing language changes the whole slip, and "Follow invoice …" is a real link to that case (it also
  opens in a new tab). The four cards and the separate language section became ruled lists. Further down, the same
  invoice is shown on the counter, on the phone and in the CA's case. Marathi, Gujarati and Odia samples now have an
  open case to follow.

### Added
- **Trace a bill (Records → Trace a bill, and "Trace this bill" on every case).** One page per case, from the bill to
  the audit trail: bill photo, purchase register, GSTR-2B (or the supplier's registration for W3), the question
  (who, language, time), the reply and how it was read (W1) or the supplier's correction on each portal check (W2),
  the CA's decision, the Return pack line it sits in now, and the audit trail. Each step shows its source and time,
  and says "Not yet" until it happens. Built only from what is recorded (`trace.py`, `/api/cases/{id}/trace`).
- **Vendor chase: credit at risk by age.** Three columns per supplier, 0–30, 31–60 and 61+ days since the invoice
  date, adding up to the supplier's credit at risk. A bucket opens that supplier's bills of that age; the supplier's
  problem bills show how many days old each is.
- **Bill review: every check on the bill, with Pass / Fail / Check / Can't tell.** The reading checks (fields, date
  as printed, buyer GSTIN, supplier GSTIN, tax split, arithmetic, e-invoice QR when there is one) are listed in the
  order they run; a check after one that stopped the read says "Can't tell", never "Pass". New: not already in the
  books (duplicate), HSN has enough digits (new card `gst.hsn_digits`, Notification 78/2020-CT), e-way bill needed
  (new card `ewb.threshold`, Rule 138: over ₹50,000; within a state, "check the state's limit"), usual GST rate.
  On the 40 synthetic photos nothing fails and the e-way answer matches each bill's true total (`bill_checks.py`).
- **Installable app.** A manifest, icons and a service worker: Chrome and Brave offer "Install", and the installed
  app opens the CA's day full-screen. The service worker never caches `/api/` (cases, money and sign-in are always
  fresh); pages are network first, with the last copy when offline. Checked in headless Chromium: no installability
  errors.
- **Bill inbox: samples only where they belong, and a failed photo says why.** The three sample bills are made out
  to Sri Lakshmi Agro Traders, so only that client offers them (elsewhere they only failed "made out to this shop").
  A photo that fails its checks keeps its file name and shows the failed check in its own words, with how to send a
  clearer one.
- **Case history says who or what caused each line**: Shop replied, Reading of the reply, Bill photo, Message sent,
  Owner, CA, Portal (simulated), Vouchsafe, each in its own colour, so a shop's reply, a bill photo and the CA's
  decision never look alike.
- **GSTR-3B draft** (Client → GSTR-3B draft). The form's Table 4 rows: 4(A)(5) "All other ITC" is the Return pack's
  Ready to claim, split by IGST/CGST/SGST, and opens its bills; 4(C) is shown before reversals; every other row says
  "No data in Vouchsafe" instead of a number. Below it, what is not in 4(A)(5) and why, and tables 3.1 to 6.1 with the
  data each needs (the sales register for outward supply). CSV and Print on each table. Nothing is filed
  (`gstr3b.py`, `GET /api/gstr3b`).
- **Draft an e-way bill from a bill** (Tools → E-way bill). Pick a purchase bill (largest first, each marked whether
  it needed one), add HSN, vehicle, PINs and distance; every field is checked by a rule card, the validity is worked
  out, and only when nothing fails a 12-digit number marked SIMULATED and the portal's bulk-upload JSON (exact
  decimals) are given. For goods held without one: the shop, as the buyer, may make it (Rule 138(1)). New cards:
  `ewb.vehicle_no@1`, `ewb.pin@1`, `ewb.distance@1` (`ewaybill.py`, `GET /api/eway/bills`, `POST /api/eway/draft`).
- **Team and roles** (Settings → Team). A CA adds people by the email they sign in with: an **assistant** works every
  client but their Approve, decision, ask-owner, read-back send and IMS actions are refused ("Only the CA approves what
  goes out"); an **owner** sees one client, read-only. An invited email signs up without an invite code. The history
  names who did each step, with the role. The top bar says when you work as an assistant or in an owner's view. The
  practice demo can be tried as an assistant and back (`accounts.py` members table, `workspaces.py` router,
  `dashboard.ca_only`).
- **Bring your books: see a file before it replaces anything.** Choosing a GSTR-2B or purchase register now shows a
  preview first: the GSTR-2B's month, invoices, suppliers and GST, or the bills read cleanly, every row with a problem,
  the first problem and its fix, and the first bills. A wrong month or a bad row is explained and nothing changes;
  "Use this file" appears only for a clean file and says when it replaces the last one (`?preview=1` on the upload
  endpoints; `uploads.preview_register`, `uploads.preview_gstr2b`).

### Changed
- **The demo date is 19 Nov 2026, the day before October's GSTR-3B is due** (was 26 Nov, when most clients read
  "GSTR-3B 6 days ago"). Today now shows the deadline coming up, "GSTR-3B in 1 day", and 8 clients due this week.
- **Ask: "How much is at stake" ends with a total row** that matches the sentence above it (held back + on the
  portal with no bill); each row opens the Return pack.
- **E-way: the trip check names its three checks** (number, invoice age, how long it is valid), shows Pass / Fail /
  "Until <date>" for each, and *Try a sample trip* fills the form with a fictional trip.

### Added
- **Landing: *Follow this invoice*** under the phone opens the case the phone shows, in the visitor's own copy of the
  sample practice.

### Fixed
- **Case history is dated on the demo's day.** In the demo every history line, audit row and reply time showed the
  server's real date; it now shows the demo date (19-11-2026) at the real time of day. The product still uses today.
- **Bill inbox: looking at an example no longer adds a bill.** "A bill already reviewed" imported the Chamundi sample
  into an empty inbox (a later Chamundi sample then counted as a duplicate). It now only shows when the client has a
  reviewed bill, and only opens it. The sample buttons say they add a bill to this client.
- **Impact shows a loss too.** With more minutes per case under Vouchsafe it said "0.0 hours saved"; it now says how
  many minutes more a month, under the numbers entered.
- **Audit: an empty filter says so.** "No events by Supplier for this client this month", with *Clear the filter*,
  instead of "Nothing recorded yet".
- **Today's latest replies read in plain words** ("read as “never ordered”", not `never_ordered`).

### Added
- **TDS page (Tools → TDS).** Whether this business has to deduct TDS on contract work at all (last year's turnover
  against ₹1 crore, with a warning when it is close), and how much to deduct on a contractor's bill (the single-bill
  and yearly limits, PAN or no PAN, the small-transporter exemption, the payment code). Both from the existing
  `tds.deductor_gate` and `tds.contractor` rule cards, each with its examples to try.

### Changed
- **The public demo's first visitor no longer waits 20–30 seconds.** The server builds one practice copy at start-up,
  before anyone asks, and hands it to the next visitor (Today opens in about 0.02 s instead of about 4 s locally).
  The next spare is built 90 seconds later, so that visitor's first clicks don't compete with it. A visitor who
  arrives when no spare is ready gets a copy built as before.

### Fixed
- **On a wide screen (1440px and up) the practice's Cases page squeezed the case list into a 224px column** and left
  the right third empty: the three-column layout was meant for the demo's client list, which the practice doesn't
  show. It now uses two columns.
- **Scrolling felt slow.** The sticky top bars blurred the page behind them on every frame; they are solid now. The
  Cases page's 2-second poll no longer re-renders when nothing changed, and stops while the tab is in the background.
- **The IMS board crashed (500) for a client whose supplier had filed a correction.** The supplier's GSTR-1A adds an
  IMS record on the portal that the downloaded GSTR-2B lacks; the IMS board now reads the portal's current GSTR-2B.
- **A page opened scrolled down** (its heading under the top bar) when you came from a scrolled page or the landing
  page. Every page now opens at its top; picking a case in the list keeps your place.
- **Today's GSTR-3B dates opened the wrong client's return pack.** Each date now lists its clients, and each name
  opens that client's own return pack (`#return-pack?client=<id>`). A counted-only fictional client has no link.

### Changed
- **The CA's IMS buttons say they record, not file:** "Record: Keep Pending in IMS" (and Accept, Reject), with a line
  that Vouchsafe saves the choice on the simulated portal only and the CA applies it on the GST portal themselves.
- **Same money words where a bill is followed.** *Still missing* shows Book GST, GSTR-2B GST and Held back, as the
  supplier page does. The Return pack's line is now "Claimable as filed, if your CA agrees" and says why it is not in
  the GSTR-3B figure yet.
- **Today's rows say less twice.** In a list that already says who it waits on, rows no longer repeat it.

### Added
- **Slow first opens say so.** On the public demo, Today's first load and a client's first case can take several
  seconds while that client's month is set up. Today now says "Loading every client's cases…" and a case says
  "Opening the case…" with a spinner, instead of an empty panel that looked broken.
- **Every client speaks its own language in the demo.** Each client's messages are recorded in that client's
  language, and the sample shop's in every language the app serves, so the offline demo never falls back to
  English. The landing page's phone shows a real
  first question from a different client in each language, and its buttons open Today. The demo guide picks its cases
  from Today, one workflow per client (W1 on a client served in the stage's `--lang`, since its question goes to the
  phone-holder), and keeps its place when you switch clients.
- **The public demo is a whole CA practice.** No sign-in: each visitor gets a private copy of a fictional practice
  of 15 clients across 13 states. Every client and every case opens; Today and Portfolio cover all of them. Clients
  start mid-month (some cases waiting for the owner, some on the shop or supplier, some with the CA, many resolved),
  each moved there by the agent's own steps. Reset starts the whole practice over. Copies are dropped after 2 hours
  without a click.
- **A whole sample practice of data.** Fourteen more fictional clients across 13 states, each with its own suppliers,
  purchase register, GSTR-2B and problems to work (bills the shop never got, suppliers who haven't filed or filed a
  different amount, a cancelled supplier): 58 cases in all, in each client's own language. Made by
  `uv run python -m gstagent.synth.practice` from `data/synthetic/practice.json`. The demo starts using them in the
  next change.

### Fixed
- **The client line named the previous client** when a case was opened from Today. It follows the client on
  screen now.
- **Portfolio opened to a blank page** (it called a retry function it didn't have). It loads again, and its error
  state's Retry works.

### Changed
- **Pages and cases move instead of jumping.** A new page slides up into place and an opened case slides in from the
  right (about a quarter of a second), using the browser's view transitions; the menu, tabs and header stay still. A
  filter change or a refresh of the same case doesn't move anything. Off for anyone who asks for reduced motion, and
  browsers without view transitions keep the old fade-in.
- **Client context and Reconciliation.** Every client page shows one line under the menu: client · period (`MM-YYYY`) ·
  the language messages go out in, linking to Settings (Today and Portfolio span clients, so they have none).
  *Reconciliation* has a bar chart of invoices by result with a data-table toggle; a bar filters the table and the
  address (`#reconcile?status=...`) keeps the choice. The *Bill inbox* has "A bill already reviewed", which opens a
  bill's review.
- **Tool pages.** A supplier's page lists its problem bills side by side (invoice, book GST, GSTR-2B GST, held back)
  and the latest contact; one message per case, so one approval per text. *Deadlines* rows name the client and the rule
  card version, and a past date says Vouchsafe does not know if it was filed. A case with a supplier GSTIN and tax shows
  "Check 37A for this bill", which opens the 37A form filled from that case (editable) with what the CA still checks.
  *E-way bill* leads with one form, "Is this e-way bill valid for this trip?", that runs number format, validity and
  invoice age together; the single rule cards sit under "Other e-way checks".
- **Records pages.** *Still missing* shows who acts on each row (shop, supplier or CA) and the duplicate links to
  Reconciliation with both entries marked ("The copy is never claimed"). The *IMS board* Decide panel shows the shop's
  latest reply and the matcher's advice for that invoice, with a link to the case; saved IMS events say "(simulated
  portal)". The *Audit trail* has When, Who, Action, Invoice, Reason columns, filters by case (a closed case links
  there) and by who, a hash per row under *Show*, and a line saying what verifying proves and what it does not. An
  empty *Conversations* page shows one example marked "Example, recorded 30 Nov 2026, fictional".
- **Motion only where state changes.** One set of motion tokens (`--ease-out`, `--dur-quick/base/slow/exit`) in
  `index.css` drives every transition. Removed: the pulsing badge, the glow ring, the demo guide's endless pulse (it
  pulses twice, then stays outlined) and staggered entry on page wrappers (only the Today queue keeps it, 30 ms
  apart). Dialogs, the Ask panel and the More menu now ease in from where they open and leave faster. One
  reduced-motion block at the end of the stylesheet switches every animation and transition off. The page background
  is a neutral `#F6F7F9`.
- **Ask works during real work.** It opens with questions for the page on screen (a case page leads with *What is
  happening with {that case}?*), says whose month it is (*Ask about {client}, {MM-YYYY}*), and starts clean when you
  switch client. A failed question keeps its words and shows *Retry*; only the newest answer counts and is announced.
  Every answer names its sources (cases, pages, the filing-calendar rule) or says no record backs it, shows its rows
  as a small table with links, and a needs-you answer offers *Show these on Cases*. A link such as
  `#missing?row=BE/6074` opens the page with that row marked and focused.
- **First use.** The landing page has one heading and one main action, *Follow invoice CP/7781*, which opens that sample
  case; *Explore the CA workspace* goes to Today. The phone shows every message at once with the note *Recorded
  translation (30 Nov 2026), fictional bill*; the floating phone, the glow and the scroll reveal are gone, and the
  "three people" row is folded into the steps (each names who acts). Sign-in has one heading and Today says once
  *Signed in as …, N decisions you can open*. A bill photo ends with a summary (fields read, GSTIN check, links to
  review the bill, open the case, add another photo); on the sample case the quick replies say what each one does.
  Empty lists say what to do next, a search with no hits says so and offers *Clear search*, and a failed load shows
  *Try again*. Adding a client defaults to last month and shows the state code read from the GSTIN; the file steps
  are numbered 1 to 3.
- **The case first, on a phone.** A case link opens the case before any scrolling, with *← Back to the cases*; Back
  returns to the filter you had (`#cases?show=you`). The tools under the queue (bills not chased, IMS list, costs)
  sit in one closed *More for this client* section. Each case says whose move it is with an icon and words (you, the
  owner, the shop, a supplier, the portal), a failed step shows as *Blocked* beside Try again, status badges carry an
  icon, and the approval buttons stay in view at every width. A closed case says what happened and links the next
  case that needs you (or Today).
- **Owner view** leads with the messages waiting to be sent, each showing who it goes to and in which language; one
  language selector (kept for the tab, with a button back to the saved language) replaces the grid of buttons. Settings
  now shows the language messages actually go out in.
- **Work queue first.** Today opens with "6 decisions you can open" and says how many more are only counted (the
  fictional sample clients sit in a closed *Counted, not open here* list). Each row shows who waits (you, the shop, a
  supplier) as an icon and words, with days to the GSTR-3B date; the soonest date and the larger amount come first.
  A tile at zero is grey, not a warning colour. Latest replies show three, the rest under *All replies*; each GSTR-3B
  date links to *Prepare the return pack*. Tiles no longer count up.
- **Filters live in the address** (`#today?show=shop`, `#portfolio?priority=overdue`): Back returns to the filter,
  and a hand-typed bad address (`#supplier/100%`) no longer crashes the page.
- **Portfolio** gives a reason beside each priority ("GSTR-3B was due 20-11-2026; 1 case needs you") and links the
  client that is open; fictional ones say "Sample, counted only".
- **Narrow screens** keep Search, Ask, the daily pages and the page you are on in the row; the rest are under *More*
  (Escape closes it and focus goes back to its button).
- **Ctrl K** finds pages by name or by the words people use (2B, ITC, 3B, 37A, IMS, e-way), and the open cases by
  supplier or invoice. Before typing it suggests cases waiting on you, two shortcuts and the pages of the current
  group. Arrow keys, Enter and Escape work; focus returns to where it was.
- **One name and one figure for each money total** (`gstagent/credit.py`, `GET /api/money`). Before, "8 bills held"
  meant different bills on the Owner view and the Return pack, and Cases and Impact gave different "at risk" totals.
  Now: *Ready to claim* ₹1,61,970.50 on 31 bills; *Claimable as filed* ₹8,100 (TSW/1489, GSTR-2B's figure on a bill
  with a different amount; the CA decides, new rule card `itc.amount_mismatch@1`); *Held back* ₹27,477 on 7 bills;
  *On the portal, no bill* ₹11,160; *Duplicate entry* ₹3,285; *GST at stake on open cases* ₹38,637 (held back plus
  portal invoices with no bill). The Return pack lists each with book GST, GSTR-2B GST and held amount side by side;
  Reconciliation adds a Held back column; the owner's held card counts 7 book bills, with the portal invoice on its own
  card; Cases, Impact and Ask name the same totals. Amounts on the data pages show two paise digits (₹41,439.50).

### Added
- **Loading lists**: a list that is still loading shows four placeholder rows with a slow sheen instead of the word
  *Loading…* (screen readers still hear "Loading…").
- **Counting tiles**: the number tiles (Today, Cases, Portfolio, Supplier) count up from zero the first time they show,
  in 0.6 s; screen readers get the final figure, and the final figure always lands, even in a background tab. The
  case journey's steps arrive in order and change colour smoothly when one is done.
- **Landing page depth**: a soft light behind the phone and a faint dot grid on the first screen, the phone floats
  slowly, the section titles and cards below rise into place as they scroll into view, and *Open the demo* lifts on
  hover. Nothing moves under reduced motion, and printing shows everything.
- **Motion**: pages fade in; tiles, cards and the Today work queue arrive one after another (40 ms apart); chart bars
  grow from zero to their count; table rows tint under the pointer. All of it stops under the system's reduced-motion
  setting. CSS only, no new library.
- **Settings page** (`#settings`, menu group *Admin*): the client's business details from its profile, the people
  Vouchsafe asks with each one's language, which AI service reads bills and replies (or none, offline) and whether
  the server has a paid key, with the note that real client data needs one. Real mode adds whether sign-up is
  invite-only and the client's People screen (Telegram links). Invite codes themselves are not shown.
- **Supplier page** (`#supplier/<name>`, from Vendor chase): the supplier's bills this month (in the books, in
  GSTR-2B or both), how many of their bills GSTR-2B shows, their open cases with the GST at stake and the total, and
  every message and reply on their cases, each with a link to its case. Replaces the History side panel.
- **Bill review** (`#bill/<id>`, from *Review* in the Bill inbox): the bill photo beside each field read from it,
  unclear fields left blank and marked, the GSTIN check, the checks that failed, how it matched GSTR-2B (with the
  GSTR-2B line when there is one) and a link to its case. Each photo and its read result are now kept (real mode:
  in the client's data folder, so they survive a restart). Photos sent before this have no review.
- **Portfolio as a priority board**: four tiles (clients, clients needing you, GSTR-3B past due with cases open, open
  cases) and two bar charts: clients by priority (a bar lists those clients) and open cases by type across clients.
  Each chart has *View data table*. Every count comes from `portfolio.board()`; the charts are plain SVG, no new library.
- **Ask Vouchsafe**: a question box on every page. It answers from the client's own figures only (GST in question,
  what can be claimed, what needs you, a supplier's cases, missing bills, due date), links to the page each answer
  comes from, and refuses to file, pay or send. The AI only picks the question; every figure comes from Vouchsafe.
- Today and Ask say "Approve the hand-off to the CA" instead of "Approve ca handoff".
- **GST at stake** in the case list: each open case shows its figure (GST on the portal bill, GST at risk, or GST on
  exposed bills) and the list shows the open total.
- **Case journey**: four steps at the top of each case: what is done, where it waits, what comes next.
- **Tabs of open pages**: each page or case you open gets a tab above the page; close it with × or Delete, move
  with the arrow keys. Each client keeps its own tabs, and they survive a reload. Not shown on phones.
- **Reconciliation summary**: one line per status with bills, taxable value and GST in the books, in GSTR-2B and the
  difference, plus a total. Pick a status to see its invoices.
- **Impact page** (`#impact`): what Vouchsafe did for the month, counted from the cases, each figure with how it was
  counted, its sample size and whether it comes from the demo or a real client. A time-saved estimate uses numbers the
  CA can change and says it is an estimate. The real-CA result is marked as not measured yet.
- **Bill inbox** (`#bills`): every bill photo the shop sent and what came of it, newest first, with *Open case*
  where one exists. A photo that can't be read shows as "Needs a clearer photo". The demo has three fictional samples to try.
- **Return pack** bill counts open the bills behind them. The matched count now equals the read-back's (31 bills in the demo).
- **W3 evidence checklist**: the cancelled-supplier case lists each document from para 103(vi) and the other useful
  proof, marked Have (n of N) or Not found yet.
- The new pages (Today, menu, Cases, Owner view, data pages) now carry the real-mode month fixes: the read-back never
  counts an invoice the CA rejected, and the portfolio uses the client names the CA gave.
- The offline demo now has all 11 languages: the Owner view, its buttons, the read-back and the first messages no longer fall back to English.
- **Data pages**: Portfolio, Reconciliation, Still missing, IMS board (push is simulated), Vendor chase, Return pack, Deadlines with calendar file and late-fee calculator, 37A and notice checks, E-way bill checks, Conversations, Audit trail with Verify. Lists have search, sorting, CSV and Print. The offline demo shows the recorded Tamil, Hindi and Kannada.
- **Owner view** (`#owner`): the shop owner's phone screen in the language they pick: next return due, bills held back, credit not claimed, messages waiting for their yes with big Send / Don't send, and the read-back. Every figure is computed; a translation must carry the same numbers or the card stays English.
- **Cases page** shows the issue in plain words, who acts next and one main button; rules, hashes and long texts sit behind *Details*. Changes are announced to screen readers. The demo guide no longer reads as if a step already happened.
- **Page menu**: Today and Cases in a left menu (a row on phones) with Ctrl K page search. Pages are listed once in `frontend/src/pages.js`. The case list starts higher on a projector.
- **Today page** (`#today`, `GET /api/today`, `today.py`): the CA's first screen. Four filter tiles (Needs you, Due this week, Waiting on shop, Waiting on supplier), a work queue with one reason line and an *Open case* button per case, the next 3 GSTR-3B dates from `gst.filing_calendar`, and the latest shop and supplier replies with how each was read. Case links are `#case/<client>/<case>`. Real mode details only clients already opened.
- **Report a cancelled supplier** (real mode, the client's Files screen): when the GST portal shows a supplier's
  registration cancelled from a past date, the CA enters the GSTIN and the date; a W3 case opens for that client's
  bills from that date, with the evidence pack. The history says who reported it. Several suppliers per client.
- Going live: `deploy/compose.yml` runs the product on one server (app in real mode, Caddy for HTTPS, a daily backup keeping 14), with a step-by-step guide for an Oracle Cloud free VM in `docs/deploy.md`. `python -m gstagent.backup` archives the data folder (SQLite copied consistently while the server runs). The product may now run on a public address, but only with `SIGNUP_CODES` set (invite-only) and, with real AI or messages, `PAID_LLM=yes`; the public demo keeps refusing keys. Behind the proxy, sign-in cookies are marked Secure.
- `GET /api/portfolio`: the CA's clients in one list, needing you first, then by GSTR-3B date (from `gst.filing_calendar`), with how many cases wait on the CA or owner, the shop and the supplier. The demo lists the live sample shop with 14 fictional clients across states and languages (`data/synthetic/portfolio.json`); real mode lists the CA's own clients and counts only those already opened, so listing never sends a real client's text to the AI. No screen yet: the look waits for the redesign brief.
- Landing page for the public demo: what Vouchsafe does in ten seconds, a phone showing the same question to shop staff in English, Hindi, Tamil and Kannada (the recorded translations), every language by its own name, and the measured accuracy read live from `/api/proof`. **Open the demo** goes to the sample workspace (`#demo`); the back button returns.
- **Cost meter** (`meter.py`, `GET /api/costs`, a *Costs and jobs* card): tokens per AI call and Sarvam characters and audio, counted per case from each provider's reply; rupees only from the `PRICE_INR_...` settings (no price is guessed). Kept in memory.
- **JanAI Café helper's work** on the same card: visits asked and answered, and earnings when `CAFE_FEE_PER_VISIT_INR` is set.
- **Case history with a fingerprint** (`GET /api/cases/<id>/history`, in the audit tab): the events as a hash chain, downloadable; any change to an earlier event changes the fingerprint.
- **Excel purchase registers** (.xlsx, first sheet), read with the standard library; Excel day-number dates are understood.
- **E-invoice QR check** (`einvoice.py`, new packages `zxing-cpp` and `pillow`): the QR code on an e-invoice is read from the photo without any AI. Fields the AI left blank are filled from it; a field the AI read differently stops the bill with both values named. The QR's signature isn't verified yet (needs the invoice portal's public key), and PDFs aren't scanned for a QR.
- **The owner approves on their own phone** (Telegram): *Ask the owner on their phone* sends the draft with Send / Don't send buttons; only the client's own owner chat counts, and only while the case still waits for that exact text.
- **Send it yourself on WhatsApp** (real mode): opens WhatsApp with the approved text; the case records it as sent by hand.
- Staff answers *only part came*, *sent back* and *another branch's order* go to the CA with what each means.
- PDF bills (Gemini or Claude read them as documents).
- The purchase register also accepts the column names Tally, Busy and Excel registers use (e.g. GSTIN/UIN, Supplier Invoice No., Central Tax).
- **Proof page** (button in the top bar, `GET /api/proof`, public): what is real and what is simulated, every rule card with its versions and worked examples, and the accuracy runs on the server.
- **IMS list for the real portal** (`GET /api/ims-list`, a printable card): every invoice kept Pending or decided by the CA, with the last return that can still claim it.
- **Check again** on a case waiting on its supplier (both modes; each look counts towards the hand-off). A later month's GSTR-2B can be uploaded; bills the supplier reported late close with the month they appeared in.
- **Not chased yet**: a supplier is asked about a bill missing from GSTR-2B only once they are late (their GSTR-1 date has passed); bills of other months are never chased. Each skipped bill is listed with its reason. Optional `supplier_filing` column (monthly / quarterly) in the purchase register.
- Demo: four one-tap answers as the person at the shop (Arrived, Still coming, Never ordered, Let me check), so anyone can play Manju without a phone.
- Accuracy: `--hard` (faded thermal ink, grain, a crease, more blur and darkness) and `--baseline` (a one-line prompt with no checks); the report gives silent errors for both.
- Bill photos: a bill made out to another GSTIN is stopped; multi-rate bills and freight, packing, round-off or TCS after the tax pass the arithmetic check.
- Every approval, CA decision and read-back confirmation records who pressed it.
- Telegram links expire after 48 hours; a linked person can be unlinked. `SIGNUP_CODES` limits sign-up to invited CAs.


### Fixed
- Real mode: a bill photo that later appears in the purchase register keeps its one case; a current-month GSTR-2B
  holding only amendments is refused; the read-back no longer calls an earlier month's bill unreported; a typed reply
  keeps its author if the step fails; reporting a cancelled supplier needs bills on or after the cancellation date.
- "Open case" on Reconciliation, Still missing, IMS board, Conversations and the audit trail opens the right client
  in real mode (it always opened the first one).
- Conversations shows a supplier's reply, not only the shop's.
- Conversations: the person a message went to and the message itself (was the supplier's name and a log line).
- Deadlines: a late return reads "N days late", not a minus number.
- E-way, notice and late-fee forms: plain field names and Yes/No answers; dates as dd-mm-yyyy.
- Audit trail: each event in plain words, with what was recorded beside it.
- Owner view opens in the owner's own language (was English, or the last language picked for any client).
- Real mode: the client bar (People, Files, Add client) wraps on a phone instead of running off the screen.
### Changed
- **Number guard:** translations never see a figure (amounts, dates, invoice numbers go as tokens and come back in place); digits glued to letters (`Rs.83160`) and scale words (`lakh`, `crore`, in each script) the facts don't use are blocked; a translation must carry exactly the English draft's figures.
- A real client's text can no longer reach a free AI tier through the People page or an incoming Telegram message; with `PAID_LLM=yes` a busy model never falls back to another provider's free tier.
- Uploading a file again keeps each case's history (register rows get ids from supplier, invoice and type); a case the new files settle is marked so instead of deleted.
- A bill listed once per GST rate in the register is read as one bill.
- A real client's agent uses the real date at every step (the sample keeps its demo date).
- The public demo stays awake: a GitHub workflow opens it every 10 minutes, so a first visit no longer waits about a minute.
- Field-run plan (`docs/field-run.md`) with two measurement sheets: time today vs with Vouchsafe, errors the CA had missed, staff answers read right, and the CA's choice of three prices.
- A real client's cases open with live AI or Telegram only when a paid AI key is set (`PAID_LLM=yes`); the sample client may use any tier.
- `docs/purchase-register-template.csv`: a purchase register CSV with the right columns, one invoice and one credit note, for CAs to copy.
- `python -m gstagent.smoke <address>`: checks a deployed site (page, mode, demo cases, signed-out refused) and prints OK or each problem.
- After each case action a short confirmation quotes what happened (e.g. who it was sent to and how); the header stays at the top while scrolling, with the case panel just below it; pages fade in when you switch.
- Dashboard feel: a clean readiness ring that fills as cases resolve; loading placeholders; gentle fades and a pop on changed counts; a spinner on the approve button while sending; case search, filter chips with counts and sorting; the summary tiles filter the list; the landing page eases in. All motion switches off with the device's reduce-motion setting.
- **Real messaging** (real mode, `--channel telegram`): a People page per client with a one-time Telegram link for each person; approved messages go only to linked chats; replies (typed or voice) come back to the right case, including a swipe-reply to a specific question; suppliers' messages land in their case.
- `LLM_PROVIDER=lyzr`: Lyzr Agent Studio for text (translation, reading replies); bill photos use Gemini.
- **Client setup** (real mode): add a client and upload their GSTR-2B JSON and purchase register CSV; bad files get a plain error naming what to fix; the client's cases open from their own files, in their own name. Credit notes in the register (optional `doc_type` column) match correctly.
- **Real mode** (`--real`): a landing page with sign-in and sign-up for CAs; each CA sees and changes only their own clients; every client has its own workspace whose cases are saved and survive a restart; a sample client to try every step; demo-only actions hidden and refused. The demo is unchanged.
- Dashboard spacing: one padding and gap size for every card, the readiness ring and counts in one summary card with equal tiles, the client list only from 1440 px wide, two columns from 900 px.
- Dashboard look and feel for the projector: 12 px minimum labels, a clear selected case, a two-column queue that fits all six cases at 1280×720, readable stat tiles with *Waiting on you* first, visible focus everywhere, a *Working…* sign while a request runs (UI only, no server change).
- Dashboard structure: an app header with the client and mode, the case queue first, and the case panel split into *Overview* and *Rules and audit trail* tabs (both still print).
- The demo script and the demo guide show the W2 side-by-side on Tumkur Steel Works (guide step 9 of 14).
- **W2 bill vs filed, side by side:** when a supplier filed a different amount, the case shows the shop's bill beside what they filed in GSTR-2B, the differing cells marked, and says what differs in words.
- **Demo guide** on the dashboard: walks the 5-minute script step by step, opens the right case and highlights the button the presenter presses next (they still click it).
- Each case shows its **conversation as a phone** (question, voice note, the transcribed reply, how it was read, the café visit), so the room sees what happened on the phone.
- Wider case panel that stays in view while the queue scrolls; larger queue text for a projector.
- Times in the audit trail and the W3 "observed" dates are shown in Indian time (stored in UTC; they showed 5½ hours early).
- Real-case loader for the CA field test: `scenario.json`, `books.csv` and the portal's GSTR-2B JSON in a git-ignored folder (`docs/real-cases.md`); the dashboard refuses real data on a public host or without a paid AI key.
- Offline mode reads typed replies by their answer words (arrived / still coming / never ordered), not only the scripted sentence.
- A late bill photo is noted in its W1 case's history; the CA hand-off quotes every reply, credited to who gave it.
- README links the public demo.
- Dashboard **guard demo**: "what if the AI changed an amount?" shows the number guard blocking a changed figure on a copy of the waiting text (`GET /api/cases/{id}/guard-test`); the case is untouched.
- **JanAI Café assisted path**: on a W1 hand-off the CA can send a café helper to check in person (once per case); the reply runs the same W1 steps and the case shows "Assisted by JanAI Café".
- W1/W2 cases show their **deadlines** (this period's GSTR-3B, the last return that can claim the credit under s.16(4)), from rule cards.
- Open W2 cases show a **payment tip**: hold back the GST at risk from the next payment until the supplier files (advice only).
- W3 **evidence pack print / save as PDF** (the case panel only).
- `Dockerfile` for a public offline demo; `--host` flag, which refuses live mode on a public host.
- Consent form Part 2: consent from the owner and the staff member for Vouchsafe to ask the staff about mismatches the CA is checking (field comparison), with what goes to Telegram, Sarvam and the paid AI.
- Read-back as a voice note: **Send to the owner's phone (voice)** on the read-back card sends the exact text shown (text plus Sarvam voice note, owner's language) to the demo chat; refused if the read-back changed since it was shown. Offline it is recorded as simulated. The Tamil note runs ~100 s.
- Draft prototype deck (13 slides, kept as a Claude artifact, linked in the PLAN.md Progress log): persona settled as Ramesh of Sri Lakshmi Agro Traders; cost to serve about ₹11 per client a month (estimate, assumptions on the slide); placeholders for the problem numbers, the ask and the real-bill accuracy.
- `docs/native-check-texts.md`: live Hindi, Kannada and Tamil translations of the three demo messages (W1 question, read-back, supplier message) for the native-speaker check; all carry the same numbers as the English.
- `itc.gstr1a_flow@2` (from 30 Nov 2026): a GSTR-1A correction goes into the GSTR-2B of the period whose GSTR-1 due date (11th; 13th for quarterly filers) it beats, per Rule 60(7)(iia). v1 used the 14th, so a correction filed on the 12th or 13th was shown a month early. Found by Sachin's legal check; v1 kept for old results.
- `docs/native-check.md`: sheet for Hindi, Kannada and Tamil readers to check the demo messages (W1 question, read-back, W2 supplier message, scripted replies), with what to look for and a findings table.
- `docs/legal-check.md`: findings from checking *Shaurya Alloys* para 103 (commentary only so far) and the 13 `verify_before_release` cards. Three need a look: `itc.gstr1a_flow` (cut-off is the GSTR-1 due date, not the 14th), `gst.rate_check` (28% gone from 01-02-2026), `tds.contractor` (payment codes disagree).
- `docs/bill-consent-form.md`: one-page written consent for shop owners who lend real bills for the accuracy test (only the overall score is public, paid AI only, deleted by 31 Jan 2027, can withdraw any time). Filled-in forms stay offline.
- Owner's read-back before filing (`readback.py`, dashboard card): what matches the suppliers' filings, what's held back and why, what comes in a later month, all computed in Python, in the owner's language. The translation must carry exactly the same numbers (none dropped); the owner's yes is bound to the exact text and lapses when a case changes. Then "Ready for CA filing (SIMULATED)".
- PLAN.md: who does what until 13 Dec (Dakshan: code and phone runs; Sachin: real bills, legal checks, deck). `docs/bill-labels-template.csv` for labelling real bills; `data/real_bills/` is git-ignored.
- Dashboard: **Add a bill photo**. The photo is read, checked and matched (`POST /api/bills`, reusing `ca_queue.process`); a bill the supplier hasn't reported opens a new W2 case, a matching bill points to its case, a bad photo asks for a re-snap, a repeat is counted once. Offline it reads the sample photos from their recordings.
- `docs/DEMO.md`: the 5-minute demo script, with a setup checklist, fallbacks and likely questions.
- `gstagent.accuracy`: 40 fictional bill photos with known answers (mixed date separators, half the days <= 12, dim light, tilt, blur), scored field by field; counts wrong reads the validators missed. First live run: 600/600 fields right (gemini-3.5-flash-lite).
- Dashboard shows which AI model answered last ("Last AI answer: gemini …"), from `llm.LAST`.
- Timed rehearsal of all four W1 replies, the late bill and the typed fallback (Tamil, live Telegram) in the PLAN.md Progress log; DEMO.md timings updated.
- Live rehearsal results (3 Tamil voice runs over Telegram, all passed) in the PLAN.md Progress log.
- `itc.evidence_pack` v2 (from 19 Nov 2026): the document list follows *Shaurya Alloys* para 103(vi) as quoted in
  commentary (invoices, e-way bills, transport receipts, weighbridge slips, stock and consumption records). Toll
  receipts (para 103(iv), the department's material) and bank payment proof (s.16(2) 180-day payment rule) move to
  "also worth having". The pack no longer says "1 of 7 documents": the judgment's list is examples, so it lists what
  is in the pack and what is not found, and the CA judges whether it is enough. v1 still answers for dates up to 18 Nov.
  Still `verify_before_release`: check against the certified judgment copy. 3 card examples.
- CA dashboard: `python -m gstagent.dashboard` (FastAPI) serves a React page (`frontend/`) over the live agent.
  Client list, readiness meter (resolved cases only; declined and handed-over cases are not ready), exception
  queue, case detail with the draft in the recipient's language beside the English, owner approval, the CA's
  decision, replies (tagged when from a voice note), W3 proof and the audit trail. Clicks carry the hash of the
  text shown: a stale page or a double click gets "changed" (409) and sends nothing. With `--channel telegram`
  only the shop's messages go out, to the demo chat; supplier messages stay simulated. A failed AI step can be
  retried from the page; a failed voice note or network error never stops the Telegram listener, and the page keeps refreshing while a voice note is transcribed. A refused IMS save tells the CA; a typed reply or "a day passes" from a tab left open across Reset is refused. Demo controls: a day passes, type a reply, reset. 25 offline tests.
- CA decision step in the agent: after every hand-off the case waits for the CA (`Agent.decide`). Options come
  from the actual IMS record: Accept / Keep Pending / Reject (as the `ims.treatment` card allows) when the record
  exists, otherwise Wait for the supplier / Follow up again; Close always needs a reason; W3 offers Collect the
  missing proof, and missing documents can be marked not applicable. IMS actions are saved on the mock portal
  only, on the CA's click. 13 offline tests.

### Changed
- Hand-off docs: PLAN statuses and open tasks brought up to date; AGENTS.md notes that merges to `main` redeploy the public demo; README layout lists the phone panel, `data/real_cases/` and the `Dockerfile`.
- Event, problem-statement, venue and team names removed from the docs, README and `pyproject.toml`; rule-card flag `verify_before_finale` renamed `verify_before_release`.
- Read-back: a bill whose photo comes in after its W1 question is counted once (its W1 line goes), and a cancelled supplier's late bill is counted with that supplier's exposed bills, not as a clean match. W3 cases keep the cancellation date. Demo script and PLAN brought up to date (start-up time, rehearsal done).
- PLAN.md: Sachin has left; his tasks (real bills, legal check leftovers, deck, native speakers) and the rehearsals, video and submission now name Dakshan.
- Label template: `consent_from` takes the consent form's number, not the owner's name (matches the form).
- The Telegram listener retries if Telegram can't be reached at start-up (it used to stop for good, so replies never arrived).
- A busy Gemini model is skipped for 5 minutes instead of being waited on again by every call. Live: start-up 75 s → 17 s, bill photo read 3.3 s.
- The read-back says who really decided (the owner's IMS Pending vs the CA's; the CA's proof request on W3).
- The hand-off reads "read as: never ordered", not the code word; long GSTINs wrap in the message boxes.
- Translations keep the line breaks.
- W2 cases name the supplier as registered (a photo gives the name as printed, often in capitals).
- Demo script: the bill photo step is now on the dashboard, not a terminal command.
- Dashboard Reset reuses live translations (was ~40 s, now under 1 s) and asks before starting over;
  the banner says "Loading…" instead of "Messages are simulated" until data arrives; the hand-off button
  reads "Send to the CA (owner approves)" and says the CA chooses next.
- W3 evidence no longer says "at purchase GSTR-2B showed…": each bill now reads "GSTR-2B for 10-2026, observed
  <date> (SIMULATED)" and "Status on the purchase date: not available", since the snapshot is taken now.
- A hand-off no longer ends the case: the outcome is the CA's decision.
- Date check on bill photos. The model now also copies the invoice date exactly as printed
  (`invoice_date_printed`), and Python reads it day first, as Indian bills print it (`validate.printed_date`:
  01/10/2026, 1-Oct-2026, 01.10.26, Oct 1, 2026, ISO). If that disagrees with the model's date, the bill is held
  and the shop is asked to confirm the date before any supplier is chased. This catches the 27 Nov Groq misread
  (01/10 read as 10 Jan). Replies recorded before this field existed still pass. 16 offline tests.
- Telegram bot channel (`channels/telegram.py`), now the default for the live demo because Meta locks a new
  WhatsApp account until the business is verified (error 131031). Sends text and voice notes, reads typed or
  voice replies by long polling (no public address needed), only to and from `TELEGRAM_DEMO_CHAT`; the bot token
  never appears in errors. `python -m gstagent.channels.live` takes `--channel telegram|whatsapp` (default
  telegram). `python -m gstagent.channels.telegram` prints your chat id. 6 offline tests. Live check (27 Nov,
  Tamil): W1 ran end to end; the Tamil voice reply was transcribed word for word and read as never ordered.
- Live check (27 Nov, Sarvam): text-to-speech returns Ogg/Opus (plays as a voice note); speech-to-text read the
  Hindi clip back word for word.
- WhatsApp and voice channels (`src/gstagent/channels/`), not run live yet:
  - `whatsapp.py`: WhatsApp Cloud API test number; sends text and voice notes, receives replies on a webhook
    that checks Meta's signature, downloads voice notes. Prototype sends only to `WHATSAPP_DEMO_TO`.
  - `voice.py`: Sarvam text-to-speech (`bulbul:v3`, Ogg/Opus) and speech-to-text (`saaras:v4`; the spec named
    v3, which Sarvam now calls legacy). 11 languages.
  - `Agent(deliver=...)` sends each approved message on a real channel; W1 questions also go as a voice note.
  - `python -m gstagent.channels.live`: W1 end to end on WhatsApp, the owner approving in the terminal.
  - Settings in `.env.example`. 10 offline tests.
- Cross-provider fallback: when Gemini is busy or out of free quota, `llm.py` tries Groq (and the other way
  round), if that provider's key is in `.env` too. 2 offline tests. Live check (27 Nov, Groq): 1 of 3 bills
  read fully right (one date read backwards, one bill's amounts unreadable and sent for a re-snap), so Groq stays
  the backup.
- LLM provider switch in `llm.py`: `LLM_PROVIDER=gemini` (default, free tier; `gemini-3.8-flash`, falling back to `gemini-3.6-flash` when busy), `groq`
  (free tier; `qwen/qwen3.8-27b` for bill photos, `openai/gpt-oss-120b` for text) or `claude` (paid). Keys and
  `LLM_MODEL` come from the shell or a git-ignored `.env` (`.env.example` shows them). 10 offline tests.
- Live check (26 Nov, Gemini free tier): all 3 fixture bills read correctly (only case and `0` vs `0.00` differ;
  the wrong-split bill was caught). Agent demo `--live` in Hindi, Tamil and Telugu ran end to end; replies read right.
- Free-tier fallback: when a Gemini model is busy (429/500/503 or timeout) the next free model is tried
  (`gemini-3.8-flash` → `gemini-3.6-flash` → `gemini-3.5-flash-lite`).

### Fixed
- Real mode (found in a full month run on 8 Dec): a restart no longer loses bill photos (and the cases they opened,
  even ones already messaged), case notes (a bill arriving, a supplier writing back, the owner asked on their phone)
  or the owner's read-back confirmation; they are kept in `client-<id>.saved.json` next to the cases and go into the
  backup. Before, a restart also changed a case's history fingerprint.
- A reply the CA types in for the shop is marked in the case history with who typed it, so it never reads as the
  shop's own words.
- The read-back never counts an invoice the CA rejected in IMS, even when its bill photo turns up afterwards.
- `/api/portfolio` (real mode) names each client as the CA added it (the sample says "(sample)") and counts every
  client's days left from the same today.
- Real mode: the banner no longer says "fictional data" for a real client; it says the portal is a mock and IMS
  actions go on the real portal by hand. The demo and the sample client still say fictional data.
- W2 amount mismatch: when the supplier corrects the amount through GSTR-1A, the corrected invoice in a later
  month's GSTR-2B now closes the case ("Supplier fixed it", the credit in that month). Later months were only
  checked for missing bills. Amended invoices (the `b2ba` section) are read in later months' GSTR-2B, and a later
  GSTR-2B with only amendments is accepted on upload.
- The read-back now tells the owner about bills nobody is chasing yet (missing from this GSTR-2B but not late, or
  another month's): one line with how many and their GST, under "Not claimed for now". Before, they weren't mentioned.
- IMS list: a W2 amount case now shows the invoice value the supplier filed (as GSTR-2B and IMS show it), not "—".
  Cases opened before this change still show "—".
- On your own machine, *Try the demo* on the product's sign-in page opens the local demo (port 8000) instead of the
  public one, so you try the code you're running. A server keeps the public demo link.
- W3 read the sample shop's bills for every client; it now reads the client's own register and bill photos.
- Add a client: no language is picked in advance (it was Hindi); the CA picks the shop's own.
- A broken invoice in an uploaded GSTR-2B gets a plain message, not Python's error text, and never crashes the upload.
- The test suite passes on a machine with no `.env` (`test_a_public_host_refuses_live_mode` sets placeholder Telegram settings).
- In product mode the phone panel and banner now say Telegram messages go to linked people, not "simulated" or "the demo chat".
- W1 "still coming" outcome now says "(SIMULATED)", like the CA's IMS actions.
- Drafting a message could take a minute when Gemini was busy: the backup model answered slowly while the
  lightest one answers in about a second. Short text requests (translating a message, reading a reply) now give
  each model 6 seconds before moving to the next; bill photos still get 120. Live (27 Nov, busy Gemini): a
  Hindi or Tamil translation took 18–32 s on the backup model, now about 7.5 s. 1 test.
- A bill whose date differs from the supplier's filing (same amount) no longer reads "₹62,000 but the bill
  says ₹62,000": the CA-queue reason and the supplier message name only what differs. 2 tests.
- A translation in the wrong script is refused (live, a Tamil message came back in Kannada script; Hindi came
  back in Latin letters). The prompt asks for the native script; `language.in_script()` checks it; a refused
  translation goes out in English with a note, as before.
- Agent loop (`src/gstagent/agent/`, LangGraph + SQLite checkpointer): one case per mismatch, three workflows.
  - W1 confirm the delivery: ask the receiver, read the reply (Claude, `reply.py`), then ask for the bill,
    mark Pending in IMS, or hand to the CA. Asks at most twice.
  - W2 supplier correction: message the supplier, wait for GSTR-1A, re-check the portal; close when it matches
    (with the `itc.gstr1a_flow` note on which GSTR-2B gets the credit) or hand to the CA after three checks with
    the Section 16(4) dates.
  - W3 keep purchase evidence: on a backdated cancellation, list exposed bills with supplier snapshots and the
    `itc.evidence_pack` status, and hand the pack to the CA.
  - Every outward action waits for the owner's approval, bound to a hash of the exact text; every draft passes
    the number guard; an append-only audit log per case.
  - `python -m gstagent.agent.demo` runs all three end to end; 14 agent tests (each workflow twice in a row).
- Multilingual (`language.py`): 11 languages. Messages go out in each recipient's language (shop's from the
  profile, each supplier's own), with the English beside it for the owner; the approval hash covers both; a
  translation that changes a figure is not used. Replies are understood in any Indian language or script.
  GSTINs and PANs are masked before any text reaches Claude. Demo: `--lang`, a reply in every language.
- `llm.py`: the single Claude call (JSON schema, server-side fallback), used by bill extraction and reply reading.
- `snapshots.py`: timestamped, hashed record of what GSTR-2B showed about a bill's supplier.
- Mock portal: `POST /mock-gstn/events/supplier-cancelled` and `GET /mock-gstn/suppliers/{ctin}`.
- Dependencies: `langgraph`, `langgraph-checkpoint-sqlite`, `httpx` (runtime).
- P0 bill pipeline: a bill photo turns into a CA-queue exception with issue, reason, cited rule and recommended action.
  - `extract.py`: Claude vision (`claude-opus-5-5`) reads a bill into fixed fields, each with a confidence score.
    Unclear fields come back null. Only the image is sent; the prompt has no GSTIN or PAN.
  - `validate.py`: checks required fields and confidence, the GSTIN check digit (with repair), the CGST/SGST-vs-IGST
    split and the arithmetic. A failed check creates a "resnap" task.
  - `ca_queue.py`: runs the matcher and rate check and builds the queue rows. Usable as a CLI
    (`python -m gstagent.ca_queue <image> [--replay | --save-reply]`) and as a FastAPI app (`/ca-queue/bills`, `/ca-queue`).
  - Rule card `gst.tax_split@1` (IGST Act s.5, 7, 8; CGST Act s.9) with 5 tested examples.
  - Three synthetic bill photos with matching Claude replies in `tests/fixtures/bills/`, rendered by
    `synth/bill_images.py`.
  - 26 new tests (163 in total).
- Dependency: `anthropic` (runtime), `pillow` (dev only).
- `AGENTS.md` (rules for contributors and AI agents), `CLAUDE.md` (loads AGENTS.md), `PLAN.md` (milestones,
  owners, progress log) and this changelog.
- `docs/SPEC.md`: the product spec, moved into the repo so the whole team works from one copy.

### Changed
- The 3 bill fixtures (`tests/fixtures/bills/*.reply.json`) are now live Gemini recordings instead of hand-made
  replies; same values, only capitals, `0` vs `0.00` and confidence scores differ.
- No more Kannada-only defaults: model defaults are `en-IN`; synthetic suppliers now use Hindi, Tamil, Telugu,
  Marathi, Malayalam, English and Kannada; supplier messages no longer open with a Kannada greeting.
- README "Next steps" now points to PLAN.md instead of keeping its own list.

### Known limits
- The paid Claude provider has not been run live (Gemini and Groq have).

## 2026-11-20: prototype core

### Added
- Deterministic core: case schema (`models.py`), GSTIN checksum with OCR 'Z' repair, 4-tier matcher,
  number guard, 24 effective-dated rule-card versions with citations and worked examples.
- Simulated GST portal (`mock_gstn`): GSTR-2B, IMS view/save, "supplier files GSTR-1A" event.
- Synthetic data for a fictional QRMP trader in Mysuru, period 10/2026, with seeded scenarios.
- 137 tests.
