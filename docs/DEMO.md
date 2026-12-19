# Demo script (5 minutes)

For the prototype video (12 Dec) and the final demo (27 Dec). Built from what the dashboard does today; every
amount and text below is what the scenario shows. Spec §9 is the original plan; differences are listed at the end.

**People:** the **speaker** talks and drives the laptop (owner and CA clicks). The **phone-holder** (a teammate)
holds the phone with the Telegram demo chat and answers by voice, as the shop's staff. Everything else is a click.

The demo is a sample CA practice: 15 fictional clients in 13 states and 10 languages, part way through the month.
No case is fixed: the speaker picks from **Today**, so any client can be shown.

## Before going on (10 minutes)

1. Laptop on charge, phone on charge, phone hotspot ready in case the hall Wi-Fi fails.
2. `.env` has the Gemini key (and Groq as backup), the Sarvam key and the Telegram bot keys.
   Check the names only: `grep -o '^[A-Z_]*=' .env`.
3. Start the dashboard: `uv run python -m gstagent.dashboard --lang <LANG> --channel telegram`
   with `<LANG>` = the language the phone-holder speaks. The demo guide's W1 step opens a client served in that
   language (and the sample shop, Sri Lakshmi, is served in it too). `ta-IN` is rehearsed live; use another only
   after a live run in it.
   For the local Tamil rehearsal with onboarding, run `uv run python -m gstagent.dashboard --lang ta-IN --channel telegram --demo-uploads --port 8002`.
   Open http://localhost:8002/#demo, then **Cases → Add client**. Use fictional data only. Confirm the JSON and CSV previews individually, then choose **Open the cases**. The built-in clients stay read-only for file replacement.
4. Open http://localhost:8000. It opens on the landing page (a good backdrop while people sit down); click **Open the CA's day**, or open http://localhost:8000/#today directly. The small line at the foot of the **Cases** page must say Telegram messages are real (not "Messages are simulated") and show "Last AI answer: …".
   Start it 2 minutes before going on: start-up takes 15–20 s when Gemini is busy, and the page won't load until
   it's up.
5. Open any client and click **Reset scenario** once (it asks first; it resets the whole practice). Today must show
   18 decisions across the clients on 19 Nov 2026, the day before October's GSTR-3B is due. On stage, only messages the speaker approves reach the phone.
6. On the phone: Telegram open on the demo chat, volume up, mic allowed.
7. For the timed run, open **Bill inbox** for **Sri Lakshmi Agro Traders** and choose **Nandi: missing in GSTR-2B**.
   The page labels the recorded AI read, then runs the bill checks and reconciliation. To demonstrate live OCR,
   upload `tests/fixtures/bills/nandi_missing_in_2b.png` using **Add a bill photo**. Live reading can take over a minute.

**Demo guide.** Open *Demo guide* on the landing page for the on-screen script and the offline reply and day controls.
Use Next and Back to move through cases. The guide highlights the next button and shows what to say. You click each
button yourself. Escape closes the guide and returns you to the workspace. The guide in `frontend/src/components/demo/DemoGuide.jsx`
follows the table below.

## The 5 minutes

### Where the numbers come from

The figures below were observed in the local sample practice before taking any new case action. A reply, portal check or decision can change the figures. Both sample clients use October 2026 and a scenario date of 19 November 2026. The displayed period and the “due in 1 day” countdown come from that scenario clock and the filing schedule.

| Screen | Source and calculation |
| --- | --- |
| Today and Portfolio | Case status and deadlines aggregate across the practice. The headline invoice amount on a case can include taxable value plus GST. The Cases queue may show only its GST. |
| Bill inbox and Trace | The saved bill photo or purchase-register record supplies the bill fields. Checks and matching are recorded separately. The sample books are in `data/synthetic/clients/<client>/books.json`; the portal copy is `gstr2b_102026.json`. |
| Reconciliation, Still missing and IMS | Reconciliation compares books with the simulated portal, including scenario updates. A difference on a previously handled invoice can still appear here. IMS shows saved and staged decisions separately. |
| Cases and Impact | `credit.py` totals GST only for open cases. Ganga Stationers shows ₹21,177 = ₹11,214 (CPM/3113) + ₹9,963 (MBM/3109). Godavari Rice Mill shows ₹4,382 = ₹310 held back + ₹4,072 on portal invoices without a bill. |
| Vendor chase | `suppliers_api.py` groups reconciliation differences by supplier and invoice age. Ganga’s ₹14,652 = ₹8,388 + ₹4,644 + ₹1,620. These are reconciliation differences and can include closed cases. |
| Return pack and GSTR-3B | `credit.py` determines the eligible bills; `gstr3b.py` carries the totals into the draft. Ganga’s ₹44,755.50 = ₹5,182.50 IGST + ₹19,786.50 CGST + ₹19,786.50 SGST, from eight bills. Godavari’s ₹55,776 = ₹12,126 + ₹21,825 + ₹21,825, from ten bills. Click the 4(A)(5) source link to see the bills. |
| Owner view, Conversations and Audit trail | Owner figures use the same case and credit data. Text and timestamps come from recorded case events, including preloaded sample replies. The audit count measures consistency with the recorded history. |
| Evidence and landing Proof | The matching check compares against each client’s planted `expected_matches.json`. OCR figures come from published evaluation runs, and rule/example counts come from the loaded rule cards. These describe the evaluated sample sets. |
| Deadlines, Settings and Tools | Dates and estimates use the sample `profile.json`, the scenario date and the loaded rules. Calculator results use the fields entered on the form. The demo does not establish actual filing status or a live portal result. |

Rehearsal scope: all top-level workspace routes were opened. The figures above were cross-checked across the main screens for both sample clients. Individual document uploads, external sends, calculator permutations, and all possible post-decision states were outside this pass.

For a short workspace walkthrough, open **Today** and take the priority case. Use **Compare in reconciliation** to show the invoice and GST difference, then **Back to case** to return to the decision. Open **Return pack** from the sidebar and follow **Open GSTR-3B draft**. Use the open tabs to revisit any of those screens. The source link on Table 4(A)(5) opens the bills behind that amount. Use **Bill inbox** before reconciliation if the jury wants to see how a bill enters the workflow.

| Time | Do | Say (in your own words) |
|---|---|---|
| 0:00–0:20 | Dashboard on screen. | "A small trader buys from 25 suppliers. Every month, GSTR-2B and IMS show what the suppliers reported. When a supplier's record and the shop's bills don't agree, the trader loses input tax credit, or accepts a bill for goods that never came. Today an accountant sorts this by phone, one client at a time." |
| 0:20–0:50 | Open **Bill inbox** for **Sri Lakshmi Agro Traders** and click **Nandi: missing in GSTR-2B**. Click **Review** to show the fields, confidence and rule citation, then **Open case** for *Nandi Hardware NH/2291*. | "This is a recorded AI read of a fictional bill photo. The model reads each field and gives its confidence. Vouchsafe checks the GSTIN, tax split and sums live. The supplier hasn't reported the bill, so ₹2,610 of credit is at risk and there's already a case to chase it." |
| 0:50–2:20 | **W1.** Open **Today**. Press **Review question** on a row that says *no bill in the books*, from a client whose language the phone-holder speaks (the demo guide picks one in `--lang`; the case shows the language; Kaveri Textiles is Tamil). Show the message in that language with the English below it. Click **Approve as owner**. | "Here an invoice is on the portal, but the shop has no bill. Before it's deemed accepted, the agent asks the person who receives goods, in their language, by voice. It drafts; the owner approves the exact text." |
| | The phone plays the voice note. The phone-holder answers **by voice, in that language: "No, we never ordered this."** | "The shop's staff just answer out loud." |
| | The reply appears on the case with what it was read as. The agent drafts a hand-off to the CA. Read out: *"One staff answer is not proof. The CA decides whether to reject it in IMS."* Click **Send to the CA (owner approves)**. | "It never rejects by itself and never calls the supplier a fraud. One 'no' from staff goes to the accountant." |
| | The CA panel shows the IMS record and four buttons. Click **Record: Keep Pending in IMS** (it records the choice on the simulated portal; the CA applies it on the real one). | "The accountant keeps it Pending while they check. That's saved on the (simulated) portal. One case done." |
| 2:20–3:10 | **W2.** Back to **Today**; press **Review supplier message** on another client's row. Show the drafted message (GSTIN, invoice, taxable value, GST). Click **Approve as owner**, then **A day passes**. | "Here the shop has the bill but the supplier never reported it. With the owner's OK, the agent asks the supplier to fix it, then checks the portal every day." |
| | If the supplier files, the case closes: read which month's GSTR-2B the credit flows into. If not, it shows the check and waits. | "The supplier filed a correction; the agent matched it and closed the case. It even says which month the credit lands in: that's a rule card, not the model." (Silent: "it checks every day; after three checks it goes to the CA.") |
| | Open a W2 case that says *the supplier reported a different amount*. Point at the shop's bill beside what the supplier filed, the differing cells marked. | "Here the supplier filed a smaller amount than the bill. The agent puts the two side by side and names only what differs. If a supplier stays silent after three checks, it goes to the CA." |
| 3:10–4:00 | **W3.** From **Today**, press **Review evidence** on a third client's row (*GSTIN cancelled*). Show: registration cancelled with effect from 01-07-2026, the bills exposed, each with what GSTR-2B showed and when it was observed, and the proof list (present / not found). | "Now the supplier's registration is cancelled back to July. Its bills are exposed. The agent builds an evidence pack along the lines of the Punjab and Haryana High Court's *Shaurya Alloys* judgment: invoices, e-way bills, transport receipts and so on, marking what we have and what's missing. It's persuasive, not binding outside that state, and it guarantees nothing. The accountant judges whether it's enough." |
| 4:00–4:30 | Under **More for this client**, click **Prepare the read-back** (up to 15 s live: start talking). Show the owner's text in `<LANG>`. Click **Send to the owner's phone (voice)**: the phone plays it (the full note runs ~100 s: let 5 s play, then pause it). Then **Record owner confirmation**. | "Before anything is filed, the owner reads, or hears on their phone, what's being prepared in their name, in their language: what matches, what's held back and why. Every figure is computed; the translation must carry exactly the same numbers. What's real: the bill reading, the rules, the agent, messages in the person's own language (English and 10 Indian languages), voice replies, the Telegram messages. What's simulated, and labelled so: the GST portal, because student teams can't get GSTN access. It prepares; the owner approves every message; the accountant files. It never files and never touches money." |
| 4:30–5:00 | Deck: business model slide. | "The accountant pays: ₹499 a month for up to 25 clients, ₹999 for up to 75. The trader uses it free. Our ask: [the ask from the deck]." |

**Timing check:** in the 30 Nov rehearsal a question reached the phone in 7–11 s, but twice in six it took ~50 s
(Telegram): keep talking after approve. A voice reply was understood 1–7 s after it arrived.
W1 must fit in 90 s; if it runs long, skip the different-amount row in W2 first.

## Extra moments (use one or two if time allows)

- **The phone on the big screen.** Each case shows its conversation as a phone: the question (with "voice note"),
  the reply as transcribed, and what it was read as. Point at it when the room can't see the phone.
- **Try a reply on the front page.** Before opening the day, the landing page lets someone pick *Arrived*, *Still
  coming* or *Never ordered* for any of the languages and shows what each leads to.
- **Guard, live.** On any message waiting for approval, click **Demo: what if the AI changed an amount?** The
  page shows the text with one amount changed, blocked by the same number check the agent uses, and that
  the owner's yes wouldn't count either. Say: "the model never gets to make up a number."
- **JanAI Café.** After two unclear replies the CA can click **Send a JanAI Café helper to check**. Kavya (a
  fictional café helper) gets the question, checks in person and answers; the same W1 steps follow, and the case
  is marked "Assisted by JanAI Café". Say: "shops that can't do this themselves get a local helper, who is paid
  per resolved case: that's the job this creates."
- **Deadlines.** Each W1/W2 case shows when this quarter's GSTR-3B is due and the last return that can claim the
  credit (s.16(4)), both from rule cards.
- **Payment tip.** Open W2 cases tell the owner to hold back the GST at risk from the next payment to that
  supplier until it shows in GSTR-2B. Advice only: nothing is paid.
- **Evidence pack on paper.** On the W3 case, **Print / save as PDF** prints just the case panel.

## If something goes wrong

| What | Do |
|---|---|
| The foot of Cases says "Messages are simulated", or the page won't load | It is still starting: wait 20 s and reload. Still wrong: restart the dashboard command. |
| Voice note doesn't reach the phone in 15 s | Say "the network's slow, here's the same step typed" and type the answer in the **Demo** box on the case. |
| Reply read as unclear | That's the designed path: the agent asks once more. The phone-holder repeats it more clearly. Two unclear answers also go to the CA, so the story still ends at Keep Pending. |
| An AI service is busy | Nothing to do: it moves to the next model by itself (the line at the foot of Cases shows which answered). |
| Error banner on a case | Click **Try again** on that case. |
| Bill photo not read ("Could not read the photo") | Pick it again; the AI may have been busy. Still failing: the offline dashboard reads the sample photos from their recordings. |
| Hall internet is down | Switch to the phone hotspot. No internet at all: restart without `--channel telegram` (offline, typed replies only) and say so. Offline only the scripted "never ordered" sentence is understood; anything else reads as unclear. |
| Wrong case clicked or a case finished early | Pick another client's case from **Today**, or **Reset scenario** (it asks first; a few seconds). |

## Questions people may ask

- **"How accurate is the bill reading?"** On 40 synthetic printed bills (5 Dec), 594 of 600 fields right and no
  wrong field got past the checks. On 40 harder photos (faded thermal ink, creases, dark, blurred): 564 of 600 right;
  a wrong field got through on 3 bills with our checks, against 10 for a plain one-prompt reader with no checks.
  The Proof page shows these. All synthetic: real bills will differ, and we are measuring 20–40 shared with consent.
- **"Why Telegram, not WhatsApp?"** The WhatsApp adapter is built; Meta locks new accounts until the business is
  verified. The channel is one file.
- **"What if the staff member is wrong or lying?"** One staff answer is never proof. "Never ordered" only sends the case to
  the accountant; nothing is rejected automatically.
- **"Can the model make up a number?"** Every figure comes from a rule card or Python. The number guard blocks
  any message containing a number the case didn't compute.
- **"Is the GSTIN sent to the AI?"** Not in text: GSTINs and PANs are masked before any prompt. The bill photo
  is sent only with the owner's consent.
- **"Is this legal advice?"** No. It prepares cases and cites the rule; the accountant decides and files.

## Different from spec §9

- **Not shown:** the composition supplier ("no credit on this bill"); not on the dashboard yet.
- **W1 answer:** "never ordered" as in §9; rehearsed live by voice in Tamil on 30 Nov (all steps passed).
- **W2 order:** the closing case is shown first; the silent supplier is a sentence.
