"""A credit note reduces input credit, per tax head; it is never added to Ready to claim (gstagent.credit)."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from gstagent import credit, dashboard, reconcile_api
from gstagent.models import BookEntry, DocType, Match, MatchStatus, PortalRecord
from gstagent.mock_gstn.app import app as mock_app

D = Decimal
CTIN = "29DRWFH2028S1ZC"
ON = date(2026, 10, 1)


def bill(i, inum, doc=DocType.INVOICE, igst="0", cgst="0", sgst="0"):
    return BookEntry(id=i, supplier_gstin_raw=CTIN, supplier_name="Hassan Fertilisers", doc_type=doc, invoice_no=inum,
                     invoice_date=date(2026, 10, 12), taxable_value=D("1000"), rate=D("18"), igst=D(igst), cgst=D(cgst),
                     sgst=D(sgst))


def rec(inum, doc=DocType.INVOICE, igst="0", cgst="0", sgst="0"):
    return PortalRecord(ctin=CTIN, trdnm="Hassan Fertilisers", doc_type=doc, inum=inum, dt=date(2026, 10, 12),
                        val=D("1000"), txval=D("1000"), igst=D(igst), cgst=D(cgst), sgst=D(sgst), pos="29")


def money(bills, records, cases=(), ims=None):
    matches = [Match(book_id=b.id, portal_key=f"{CTIN}|{b.invoice_no}", status=MatchStatus.MATCHED, reason="same")
               for b in bills if any(r.inum == b.invoice_no for r in records)]
    return credit.breakdown(matches, {b.id: b for b in bills}, {f"{CTIN}|{r.inum}": r for r in records}, list(cases), ON,
                            ims=ims)


def saved(inum, action, reduce=None):
    """The IMS state of one credit note: what the totals follow once no W4 case is open."""
    return {f"{CTIN}|{inum}": {"action": action, "itc_reduce": reduce}}


def w4(inum, outcome=None, reduced=None):
    facts = {"ctin": CTIN, "invoice_no": inum, "supplier": "Hassan Fertilisers", "invoice_date": "2026-10-12"}
    if reduced:
        facts["reduced"] = reduced
    return {"case_id": f"W4:{CTIN}|{inum}", "workflow": "W4", "facts": facts, "outcome": outcome, "snapshots": [],
            "waiting": None if outcome else {"type": "ca_decision"}}


INV = (bill("B1", "HF/1", cgst="75", sgst="75"), rec("HF/1", cgst="75", sgst="75"))
CRN = (bill("B2", "HF/CN/1", DocType.CREDIT_NOTE, cgst="75", sgst="75"),
       rec("HF/CN/1", DocType.CREDIT_NOTE, cgst="75", sgst="75"))
ACCEPTED = "The CA accepted it in IMS, reducing input credit (SIMULATED)."


def test_invoice_adds_to_ready():
    r = money([bill("B1", "HF/1", igst="180")], [rec("HF/1", igst="180")])["ready"]
    assert r["igst"] == D("180") and r["gst"] == D("180") and r["bills"] == 1


def test_credit_note_with_no_case_is_subtracted():  # no IMS action: it counts as accepted, the way GSTR-2B nets it
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]])
    assert (m["ready"]["cgst"], m["ready"]["sgst"], m["ready"]["gst"], m["ready"]["bills"]) == (D("0"), D("0"), D("0"), 1)
    assert m["credit_notes"]["reduced"]["gst"] == D("150")


def test_credit_note_accepted_with_zero_reduction():
    zero = {"igst": "0", "cgst": "0", "sgst": "0"}
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]], [w4("HF/CN/1", ACCEPTED, zero)], saved("HF/CN/1", "ACCEPTED", zero))
    assert m["ready"]["gst"] == D("150")


def test_credit_note_partial_reduction():
    part = {"igst": "0", "cgst": "30", "sgst": "30"}
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]], [w4("HF/CN/1", ACCEPTED, part)], saved("HF/CN/1", "ACCEPTED", part))
    assert (m["ready"]["cgst"], m["ready"]["sgst"], m["ready"]["gst"]) == (D("45"), D("45"), D("90"))


def test_credit_notes_above_invoices_give_negative_net():
    m = money([bill("B1", "X/1", igst="100"), bill("B2", "X/CN/1", DocType.CREDIT_NOTE, igst="200")],
              [rec("X/1", igst="100"), rec("X/CN/1", DocType.CREDIT_NOTE, igst="200")])
    assert m["ready"]["igst"] == D("-100") and m["ready"]["gst"] == D("-100")


def test_credit_note_reduces_per_head():
    m = money([INV[0], bill("B3", "HF/CN/2", DocType.CREDIT_NOTE, igst="40")],
              [INV[1], rec("HF/CN/2", DocType.CREDIT_NOTE, igst="40")])
    assert (m["ready"]["igst"], m["ready"]["cgst"], m["ready"]["sgst"]) == (D("-40"), D("75"), D("75"))


def test_credit_note_not_in_register_is_still_netted():  # GSTR-2B nets it whether or not the shop recorded it
    m = money([INV[0]], [INV[1], CRN[1]])
    assert m["ready"]["gst"] == D("0")


def test_waiting_credit_note_leaves_claim_and_is_listed():
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]], [w4("HF/CN/1")])
    assert m["ready"]["gst"] == D("150") and m["credit_notes"]["waiting"]["gst"] == D("150")


def test_rejected_credit_note_changes_nothing():
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]], [w4("HF/CN/1", "The CA rejected it in IMS (SIMULATED).")],
              saved("HF/CN/1", "REJECTED"))
    assert m["ready"]["gst"] == D("150") and m["credit_notes"]["reduced"]["gst"] == D("0")


def test_hf_cn_07_no_longer_raises_ready_to_claim():
    TestClient(mock_app).post("/mock-gstn/reset")
    m = TestClient(dashboard.make_app(lang="ta-IN")).get("/api/money").json()
    assert D(m["ready"]["gst"]) == D("161820.50")  # was 161970.50: the ₹150 note no longer adds to the claim
    note = m["credit_notes"]["waiting"]["list"][0]  # it waits on its W4 case for the CA's IMS decision
    assert note["invoice_no"] == "HF/CN/07" and D(note["held"]) == D("150.00")


def test_ended_case_with_no_ims_action_counts_as_accepted():  # closed or declined: GSTR-2B nets it (deemed accepted)
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]], [w4("HF/CN/1", "Owner declined; nothing was sent.")])
    assert m["ready"]["gst"] == D("0") and m["credit_notes"]["reduced"]["gst"] == D("150")


def test_board_choice_counts_without_a_case():  # W4 off: the CA's Pending or Reject on the IMS board still counts
    pending = money([INV[0], CRN[0]], [INV[1], CRN[1]], ims=saved("HF/CN/1", "PENDING"))
    assert pending["ready"]["gst"] == D("150") and pending["credit_notes"]["waiting"]["gst"] == D("150")
    rejected = money([INV[0], CRN[0]], [INV[1], CRN[1]], ims=saved("HF/CN/1", "REJECTED"))
    assert rejected["ready"]["gst"] == D("150") and rejected["credit_notes"]["reduced"]["gst"] == D("0")


def test_return_pack_line_subtracts_the_note_on_both_sides():
    m = money([INV[0], CRN[0]], [INV[1], CRN[1]])
    ready = reconcile_api.itc_table(m)[0]
    assert ready["book_gst"] == ready["gstr2b_gst"] == D("0")  # ₹150 invoice less the ₹150 note, in books and in 2B
    assert ready["bills"] == m["ready"]["bills"] == 1  # bills counts invoices; the note is a line, not a bill
