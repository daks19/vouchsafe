# Demo script (5 minutes)

For the prototype video (12 Dec) and the final demo (27 Dec). Built from what the dashboard does today; every
amount and text below is what the scenario shows. Spec §9 is the original plan; differences are listed at the end.

**People:** the **speaker** talks and drives the laptop (owner and CA clicks). **Manju** (a teammate) holds the
phone with the Telegram demo chat and answers by voice. Everything else is a click.

## Before going on (10 minutes)

1. Laptop on charge, phone on charge, phone hotspot ready in case the hall Wi-Fi fails.
2. `.env` has the Gemini key (and Groq as backup), the Sarvam key and the Telegram bot keys.
   Check the names only: `grep -o '^[A-Z_]*=' .env`.
3. Start the dashboard: `uv run python -m gstagent.dashboard --lang <LANG> --channel telegram`
   (`ta-IN` is rehearsed live; use `hi-IN` or `kn-IN` only after a live run in that language).
4. Open http://localhost:8000. It opens on the landing page (a good backdrop while people sit down); click **Open the demo**, or open http://localhost:8000/#demo directly. The banner must say Telegram, not "simulated", and show "Last AI answer: …".
   Start it 2 minutes before going on: start-up takes 15–20 s when Gemini is busy, and the page won't load until
   it's up.
5. Click **Reset scenario** once (it asks first) and check that 6 cases are listed and the meter shows 0 of 6.
6. On the phone: Telegram open on the demo chat, volume up, mic allowed.
7. Have the sample photo `tests/fixtures/bills/nandi_missing_in_2b.png` on the desktop, ready to pick. In this
   mode the AI reads it live (about 10 s).

**Demo guide (optional).** *Demo guide* (top right of the dashboard) walks this script on screen: step N of 14,
it opens the right case, highlights the real button to press next, and shows a short line to say. You still click
every button yourself, so the jury sees a person approve. Next / Back; Esc closes it. Its lines mirror the table
below (`frontend/src/components/DemoGuide.jsx`): change both together.

## The 5 minutes

| Time | Do | Say (in your own words) |
|---|---|---|
| 0:00–0:20 | Dashboard on screen. | "A small trader buys from 25 suppliers. Every month, GSTR-2B and IMS show what the suppliers reported. When a supplier's record and the shop's bills don't agree, the trader loses input tax credit, or accepts a bill for goods that never came. Today an accountant sorts this by phone, one client at a time." |
| 0:20–0:50 | Click **Add a bill photo**, pick the Nandi photo. Point at the fields, the confidence, the rule and its citation; a new case *Nandi Hardware NH/2291* opens on the right with a message to the supplier. | "The shop sends a photo of a bill. The model only reads it: every field, with how sure it is; unclear means blank, never a guess. Python checks the GSTIN, the tax split and the sums. Then a tested rule card says what's wrong, with the section of the Act: this supplier hasn't reported the bill, ₹2,610 of credit at risk. The model never works out a number. And a case is already open to chase the supplier." |
| 0:50–2:20 | **W1.** Open *Chamundi Packaging CP/7781*. Show the message to Manju in `<LANG>` with the English below it. Click **Approve as owner (demo)**. | "The opposite case: ₹73,160 from Chamundi Packaging is on the portal, but there's no bill. Before it's deemed accepted, the agent asks the person who receives goods, in their language, by voice. It drafts; the owner approves the exact text." |
| | Manju's phone plays the voice note. Manju answers **by voice, in `<LANG>`: "No, we never ordered this."** | "Manju just answers out loud." |
| | The reply appears on the case with what it was read as. The agent drafts a hand-off to the CA. Read out: *"One staff answer is not proof. The CA decides whether to reject it in IMS."* Click **Send to the CA (owner approves)**. | "It never rejects by itself and never calls the supplier a fraud. One 'no' from staff goes to the accountant." |
| | The CA panel shows the IMS record and four buttons. Click **Keep Pending in IMS**. | "The accountant keeps it Pending while they check. That's saved on the (simulated) portal. One case done." |
| 2:20–3:10 | **W2.** Open *Bharath Electricals BE/6074*. Show the drafted message (GSTIN, invoice, taxable ₹24,000, GST ₹4,320). Click **Approve as owner (demo)**, then **A day passes**. | "Here the shop has the bill but the supplier never reported it. With the owner's OK, the agent asks the supplier to fix it, then checks the portal every day." |
| | Case closes. Read the outcome: the credit flows into the Nov 2026 GSTR-2B, generated 14 Dec, not October's. | "The supplier filed a correction; the agent matched it and closed the case. It even says which month the credit lands in: that's a rule card, not the model." |
| | Open *Tumkur Steel Works TSW/1489*. Point at the shop's bill beside what the supplier filed: taxable ₹54,000 against ₹45,000, the differing cells marked. | "Here the supplier filed a smaller amount than the bill. The agent puts the two side by side and names only what differs. If a supplier stays silent after three checks, it goes to the CA." |
| 3:10–4:00 | **W3.** Open *Chamundi Packaging* (W3). Show: registration cancelled with effect from 01-07-2026, 3 bills, GST ₹16,047, each with what GSTR-2B showed and when it was observed. Click **Send to the CA**, show the proof list (present / not found). | "Now the supplier's registration is cancelled back to July. Three bills are exposed. The agent builds an evidence pack along the lines of the Punjab and Haryana High Court's *Shaurya Alloys* judgment: invoices, e-way bills, transport receipts and so on, marking what we have and what's missing. It's persuasive, not binding outside that state, and it guarantees nothing. The accountant judges whether it's enough." |
| 4:00–4:30 | Click **Prepare the read-back** (up to 15 s live: start talking). Show the owner's text in `<LANG>`. Click **Send to the owner's phone (voice)**: Manju's phone plays it (the full note runs ~100 s: let 5 s play, then pause it). Then **Owner confirms (demo)**: "Ready for CA filing (SIMULATED)". | "Before anything is filed, the owner reads, or hears on their phone, what's being prepared in their name, in their language: what matches, what's held back and why. Every figure is computed; the translation must carry exactly the same numbers. What's real: the bill reading, the rules, the agent, messages in the person's own language (English and 10 Indian languages), voice replies, the Telegram messages. What's simulated, and labelled so: the GST portal, because student teams can't get GSTN access. It prepares; the owner approves every message; the accountant files. It never files and never touches money." |
| 4:30–5:00 | Deck: business model slide. | "The accountant pays: ₹499 a month for up to 25 clients, ₹999 for up to 75. The trader uses it free. Our ask: [the ask from the deck]." |

**Timing check:** in the 30 Nov rehearsal a question reached the phone in 7–11 s, but twice in six it took ~50 s
(Telegram): keep talking after approve. A voice reply was understood 1–7 s after it arrived.
W1 must fit in 90 s; if it runs long, skip the Tumkur row in W2 first.

## Extra moments (use one or two if time allows)

- **The phone on the big screen.** Each case shows its conversation as a phone: the question (with "voice note"),
  the reply as transcribed, and what it was read as. Point at it when the room can't see Manju's phone.
- **Guard, live.** On any message waiting for approval, click **Demo: what if the AI changed an amount?** The
  page shows the text with ₹73,160 changed to ₹78,160, blocked by the same number check the agent uses, and that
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
| Banner says "simulated" or the page won't load | It is still starting: wait 20 s and reload. Still wrong: restart the dashboard command. |
| Voice note doesn't reach the phone in 15 s | Say "the network's slow, here's the same step typed" and type Manju's answer in the **Demo** box on the case. |
| Reply read as unclear | That's the designed path: the agent asks once more. Manju repeats it more clearly. Two unclear answers also go to the CA, so the story still ends at Keep Pending. |
| An AI service is busy | Nothing to do: it moves to the next model by itself (the banner shows which answered). |
| Error banner on a case | Click **Try again** on that case. |
| Bill photo not read ("Could not read the photo") | Pick it again; the AI may have been busy. Still failing: the offline dashboard reads the sample photos from their recordings. |
| Hall internet is down | Switch to the phone hotspot. No internet at all: restart without `--channel telegram` (offline, typed replies only) and say so. Offline only the scripted "never ordered" sentence is understood; anything else reads as unclear. |
| Wrong case clicked or a case finished early | **Reset scenario** (it asks first, under 1 s). |

## Questions judges may ask

- **"How accurate is the bill reading?"** On 40 synthetic printed bills (5 Dec), 594 of 600 fields right and no
  wrong field got past the checks. On 40 harder photos (faded thermal ink, creases, dark, blurred): 564 of 600 right;
  a wrong field got through on 3 bills with our checks, against 10 for a plain one-prompt reader with no checks.
  The Proof page shows these. All synthetic: real bills will differ, and we are measuring 20–40 shared with consent.
- **"Why Telegram, not WhatsApp?"** The WhatsApp adapter is built; Meta locks new accounts until the business is
  verified. The channel is one file.
- **"What if Manju is wrong or lying?"** One staff answer is never proof. "Never ordered" only sends the case to
  the accountant; nothing is rejected automatically.
- **"Can the model make up a number?"** Every figure comes from a rule card or Python. The number guard blocks
  any message containing a number the case didn't compute.
- **"Is the GSTIN sent to the AI?"** Not in text: GSTINs and PANs are masked before any prompt. The bill photo
  is sent only with the owner's consent.
- **"Why does W3 list three Chamundi bills but not CP/7781?"** CP/7781 has no bill in the shop's books; that's
  the W1 case.
- **"Is this legal advice?"** No. It prepares cases and cites the rule; the accountant decides and files.

## Different from spec §9

- **Not shown:** the composition supplier ("no credit on this bill"); not on the dashboard yet.
- **W1 answer:** "never ordered" as in §9; rehearsed live by voice in Tamil on 30 Nov (all steps passed).
- **W2 order:** the closing case is shown first; the silent supplier is a sentence.
