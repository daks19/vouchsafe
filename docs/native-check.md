# Native-speaker check: Hindi, Kannada, Tamil

Sachin, started 29 Nov 2026. Goal: people who speak each language read what the demo sends and note anything wrong
or unnatural. Findings only: Dakshan changes the code.

## Who and how

- One reader per language. Best is someone who works in or runs a shop (they are who receives these messages),
  plus someone who reads the script well.
- Show them the English and the translation side by side. Ask them to read it as if it arrived on their phone.
- If they can, also listen to message A as a voice note (it arrives on the Telegram demo chat in a live run) and
  check the numbers are read out right.
- Write findings in the table at the end. No reader's full name or phone number in this file; "Hindi reader 1" is
  enough.

The current texts, including the sentences added on 10 Dec (section F), are in
[native-check-texts.md](native-check-texts.md).

**What to look for**
1. Does it mean the same as the English? Anything missing or added?
2. Are the numbers, dates and invoice numbers exactly the same? (₹73,160, CP/7781, 01-10-2026)
3. Would a shop worker say it this way? Too formal, too bookish, or rude?
4. Right script, and no words from another language by mistake?
5. GST terms (GSTR-2B, GSTR-1A, IMS, "invoice", "bill"): keep in English, or is there a word people really use?

## The messages

The demo writes each message in English first, then the AI translates it live. Which language a message goes out in:

| Message | Goes to | In which language |
|---|---|---|
| A. "Did this order arrive?" (workflow 1) | The person who receives goods at the shop | The shop's language |
| B. Read-back before filing | The shop owner | The owner's language |
| C. "Please report this invoice" (workflow 2) | A supplier | That supplier's own language (Bharath Electricals: Hindi) |
| D. The shop's reply "we never ordered this" | Typed into the demo as if from the shop | Fixed text in the code |

### A. "Did this order arrive?"

> Chamundi Packaging invoice CP/7781 dated 01-10-2026 for ₹73,160 is on the GST portal, but we have no bill for it.
> Did this order arrive? Reply: arrived, still coming, or never ordered.

The three answers (arrived / still coming / never ordered) must come through clearly: the reader should be able to
answer with one of them by voice.

### B. Read-back before filing (owner)

> Before your CA files anything for your October 2026 purchases, please check this.
> 31 bills match what your suppliers filed, with GST of ₹1,61,970.50. Your CA checks them before claiming.
> Not claimed for now:
> - Chamundi Packaging invoice CP/7781, ₹73,160: on the GST portal, but you have no bill. Not claimed; still being checked.
> - Bharath Electricals invoice BE/6074: GST ₹4,320 not claimed for now; the supplier has not reported it.
> - Bharath Electricals invoice BE/5633: GST ₹2,160 not claimed for now; the supplier has not reported it.
> - Udupi Logistics invoice UL/131: GST ₹3,330 not claimed for now; the supplier has not reported it.
> - Tumkur Steel Works invoice TSW/1489: the supplier filed a different amount, so ₹1,620 of its GST is at risk; your CA decides what to claim.
> - Chamundi Packaging: 3 bills, GST ₹16,047. The supplier's registration was cancelled from an earlier date; your CA decides, using the evidence pack.
> Nothing is filed until you say yes here and your CA files it (SIMULATED).

This is the longest text and the one an owner says "yes" to, so it matters most that it reads plainly.

### C. "Please report this invoice" (supplier, Hindi only)

> Hello. This is Sri Lakshmi Agro Traders (GSTIN 29KEMPR1791C1ZW). Your invoice BE/6074 dated 12-10-2026
> (taxable ₹24,000, GST ₹4,320) is not in our GSTR-2B. Please report it in your GSTR-1/IFF, or in GSTR-1A if that
> return is already filed.

### D. The shop's reply (fixed text in `src/gstagent/agent/demo.py`)

These can be checked today. Each should mean "No, we never placed this order", said the way a shop worker would.

| Language | Text |
|---|---|
| Hindi | नहीं भैया, यह ऑर्डर हमने दिया ही नहीं था। |
| Kannada | ಇಲ್ಲ ಸಾರ್, ಆ ಆರ್ಡರ್ ನಾವು ಕೊಟ್ಟೇ ಇಲ್ಲ |
| Tamil | இல்லை சார், அந்த ஆர்டரை நாங்கள் கொடுக்கவே இல்லை. |

## Getting the translated texts (A, B, C)

The translations only exist when the demo runs live with an AI key, so they are not in the repo. Two ways:
- **Ask Dakshan** for the texts from his next live run in Hindi, Kannada and Tamil (the dashboard shows each
  draft in the recipient's language beside the English), or screenshots of them.
- **Run it on Sachin's laptop:** get a free Gemini key (the demo data is fictional, so the free tier is allowed),
  put it in `.env` as `.env.example` shows, and run the demo live in each language. Ask Claude to collect the texts.

Translations change a little each run, so note the date of the run you checked.

## Findings

| Language | Message (A–D) | What is wrong | Better wording | Reader | Date of run |
|---|---|---|---|---|---|
| | | | | | |
