# Consent for testing: bill photos and staff questions

Print one copy for each shop. Read it out in the owner's language (and Part 2 to the staff member in theirs),
fill it in by hand, and have it signed before you take any photo or send any message. Keep the signed form on paper or in a private folder. **Never put a filled-in form in this
repo** (it is public). Write the form's number in the `consent_from` column of the labels file (for example
`Form 03`), not the owner's name.

---

**Vouchsafe · student project**

Form no. ______

The owner ticks the parts they agree to. Either part can be signed alone.

- [ ] **Part 1:** photos of purchase bills, to test how well the tool reads them.
- [ ] **Part 2:** questions to one staff member about bills your CA is checking, to test whether it saves your CA time.

## Part 1: bill photos

### What we are asking

We are building a tool that reads photos of GST purchase bills. Before our final demo (27 Dec 2026) we need
to test how often it reads real bills correctly. We ask to photograph some of your purchase bills for this test.

### What we will do with the photos

1. Type the details from each bill by hand (supplier name, GSTIN, invoice number, date, amounts, HSN), so we know
   the right answers.
2. Have an AI service read each photo, and count how many details it gets right.
3. Share **only the overall score** in public (for example "92 of 100 details read right"). This may appear in our
   slides, video and code repository.

### What we will not do

- Show your bills, your shop's name, GSTIN or amounts in public, in the slides, video or demo.
- Upload the photos to the public code repository.
- Use a free AI service (some may use what they receive to train their models).
- Ask for your GST portal login, password or OTP, or touch your GST account, money or returns.
- Give GST or tax advice about your bills.
- Keep the photos after **31 Jan 2027**. We will delete them and the typed details by then, or sooner if you ask.

The bills also show your suppliers' names and GSTINs. They are treated the same way: never shown in public.

### The AI service

The photos will be read only by the paid service you tick below. Its terms say it does not use this data to train
its models. Tick at least one, or we will not take the photos.

- [ ] Anthropic Claude (paid API)
- [ ] Google Gemini (paid API)

### Bills covered

| Photo name | Invoice no. | Supplier (first word only) |
|---|---|---|
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |
| | | |

Number of bills: ______

## Part 2: questions to your staff

### What we are asking

Your CA (name: ______________) checks the bills your suppliers report on the GST portal against your books. Where
they don't match (no bill in your books, or a different amount), someone has to ask the shop what happened. We want
to test whether our tool saves your CA time when it asks for them.

- Your CA picks **up to 12** such mismatches from one month. Your CA asks about half of them the usual way (phone
  or WhatsApp).
- For the other half, our tool sends **one staff member** (the person who receives goods) a short question on
  Telegram, as text and a voice note in their language: for example, "Did this order arrive?" They answer by text
  or voice. At most 2 questions per bill.
- Your CA sees each answer and decides what to do. We time how long each bill takes your CA, both ways.

### What goes where

- **Telegram** carries the question and the answer. The question names the supplier, the invoice number, the date
  and the amount. It never contains a GSTIN or PAN.
- **Sarvam AI** (an Indian speech service) turns the question into a voice note and the voice answer into text.
- **A paid AI service** (ticked in Part 1, or here: [ ] Claude [ ] Gemini) reads the answer's meaning: arrived,
  still coming, never ordered, or unclear. It never receives a GSTIN or PAN.
- During the test the tool sends **only** to the staff member's Telegram chat below. Nobody else is messaged; no
  supplier is contacted.

### What we will not do

- File anything, accept or reject anything on the GST portal, or move any money. Only your CA decides and acts.
- Treat one staff answer as proof against a supplier.
- Show your shop's name, your suppliers, invoice numbers, amounts or the answers in public. We show only totals
  (for example "minutes per bill, usual way vs with the tool").
- Keep the messages, answers or the CA's list after **31 Jan 2027**. We delete them by then, or sooner if you ask.

### Staff member

Name: ______________________________ Telegram number or username: ______________________________

This was explained to me in (language): ______________. I agree to receive these questions and to my answers
being used as described above. I can stop at any time by telling the owner or the team member.

Signature: ______________________________ Date: ____ / ____ / 2026

### You can change your mind

You can ask us to delete your photos, messages or answers at any time before 31 Jan 2027, without giving a reason. Contact the team
member named below. We will delete them within 3 days and confirm.

---

**Shop owner**

Name: ______________________________ Shop: ______________________________

Town: ______________________________ This form was explained to me in (language): ______________

I own these bills (or am allowed to share them for the shop), I have understood the parts I ticked above, and I
agree to them.

Signature: ______________________________ Date: ____ / ____ / 2026

**Team member**

Name: ______________________________ Phone: ______________________________

I will keep these bills, messages and answers as described above.

Signature: ______________________________ Date: ____ / ____ / 2026
