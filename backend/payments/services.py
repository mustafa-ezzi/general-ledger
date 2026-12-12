"""Party money dues: confirmed invoices open the balance; payments close it."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from parties.models import Party
from payments.models import Payment
from purchases.models import PurchaseInvoice
from sales.models import SalesInvoice

ZERO = Decimal("0.00")


class PaymentError(Exception):
    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


def money(value):
    return Decimal(value or 0).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def payment_error_body(exc):
    return {"detail": exc.detail}


def _confirmed_sales(party_id):
    return SalesInvoice.objects.filter(party_id=party_id, status=SalesInvoice.CONFIRMED).order_by("date", "id")


def _confirmed_purchases(party_id):
    return PurchaseInvoice.objects.filter(party_id=party_id, status=PurchaseInvoice.CONFIRMED).order_by(
        "date", "id"
    )


def _payments_qs(party_id, kind):
    return Payment.objects.filter(party_id=party_id, kind=kind).order_by("date", "id")


def sum_invoice_totals(qs):
    total = qs.aggregate(total=Sum("total"))["total"]
    return money(total or 0)


def sum_payments(qs):
    total = qs.aggregate(total=Sum("amount"))["total"]
    return money(total or 0)


def fifo_invoice_rows(invoices, payments_total):
    """Apply payments oldest-first so each invoice shows billed / paid / due."""
    remaining = money(payments_total)
    rows = []
    for invoice in invoices:
        billed = money(invoice.total)
        paid = money(min(billed, remaining))
        remaining = money(remaining - paid)
        due = money(billed - paid)
        rows.append(
            {
                "id": invoice.id,
                "number": invoice.number,
                "date": invoice.date,
                "total": billed,
                "paid": paid,
                "due": due,
                "status": "paid" if due == ZERO else ("partial" if paid > ZERO else "unpaid"),
            }
        )
    return rows, money(remaining)


def party_receivable(party_id):
    invoices = list(_confirmed_sales(party_id))
    billed = sum_invoice_totals(_confirmed_sales(party_id))
    received = sum_payments(_payments_qs(party_id, Payment.RECEIVE))
    rows, credit = fifo_invoice_rows(invoices, received)
    due = money(max(billed - received, ZERO))
    return {
        "billed": billed,
        "received": received,
        "due": due,
        "credit": credit,
        "invoices": rows,
    }


def party_payable(party_id):
    invoices = list(_confirmed_purchases(party_id))
    billed = sum_invoice_totals(_confirmed_purchases(party_id))
    paid = sum_payments(_payments_qs(party_id, Payment.PAY))
    rows, credit = fifo_invoice_rows(invoices, paid)
    due = money(max(billed - paid, ZERO))
    return {
        "billed": billed,
        "paid": paid,
        "due": due,
        "credit": credit,
        "invoices": rows,
    }


def list_receivable_parties():
    party_ids = (
        SalesInvoice.objects.filter(status=SalesInvoice.CONFIRMED)
        .values_list("party_id", flat=True)
        .distinct()
    )
    rows = []
    for party in Party.objects.filter(id__in=party_ids).order_by("name", "id"):
        summary = party_receivable(party.id)
        if summary["due"] <= ZERO and summary["credit"] <= ZERO:
            continue
        rows.append(
            {
                "id": party.id,
                "name": party.name,
                "phone": party.phone,
                "party_type": party.party_type,
                "billed": summary["billed"],
                "received": summary["received"],
                "due": summary["due"],
                "credit": summary["credit"],
            }
        )
    rows.sort(key=lambda row: (-row["due"], row["name"].lower()))
    return rows


def list_payable_parties():
    party_ids = (
        PurchaseInvoice.objects.filter(status=PurchaseInvoice.CONFIRMED)
        .values_list("party_id", flat=True)
        .distinct()
    )
    rows = []
    for party in Party.objects.filter(id__in=party_ids).order_by("name", "id"):
        summary = party_payable(party.id)
        if summary["due"] <= ZERO and summary["credit"] <= ZERO:
            continue
        rows.append(
            {
                "id": party.id,
                "name": party.name,
                "phone": party.phone,
                "party_type": party.party_type,
                "billed": summary["billed"],
                "paid": summary["paid"],
                "due": summary["due"],
                "credit": summary["credit"],
            }
        )
    rows.sort(key=lambda row: (-row["due"], row["name"].lower()))
    return rows


def party_settlement(party_id, *, kind):
    try:
        party = Party.objects.get(pk=party_id)
    except Party.DoesNotExist as exc:
        raise PaymentError("That party was not found.") from exc

    if kind == Payment.RECEIVE:
        summary = party_receivable(party.id)
        payments = [
            {
                "id": row.id,
                "amount": money(row.amount),
                "date": row.date,
                "method": row.method,
                "remarks": row.remarks,
                "created_at": row.created_at,
            }
            for row in _payments_qs(party.id, Payment.RECEIVE)
        ]
        return {
            "party": {
                "id": party.id,
                "name": party.name,
                "phone": party.phone,
                "party_type": party.party_type,
                "address": party.address,
            },
            "kind": kind,
            "billed": summary["billed"],
            "settled": summary["received"],
            "due": summary["due"],
            "credit": summary["credit"],
            "invoices": summary["invoices"],
            "payments": payments,
        }

    summary = party_payable(party.id)
    payments = [
        {
            "id": row.id,
            "amount": money(row.amount),
            "date": row.date,
            "method": row.method,
            "remarks": row.remarks,
            "created_at": row.created_at,
        }
        for row in _payments_qs(party.id, Payment.PAY)
    ]
    return {
        "party": {
            "id": party.id,
            "name": party.name,
            "phone": party.phone,
            "party_type": party.party_type,
            "address": party.address,
        },
        "kind": kind,
        "billed": summary["billed"],
        "settled": summary["paid"],
        "due": summary["due"],
        "credit": summary["credit"],
        "invoices": summary["invoices"],
        "payments": payments,
    }


@transaction.atomic
def record_payment(*, party_id, kind, amount, date, method, remarks=""):
    try:
        party = Party.objects.select_for_update().get(pk=party_id)
    except Party.DoesNotExist as exc:
        raise PaymentError("That party was not found.") from exc

    if kind not in (Payment.RECEIVE, Payment.PAY):
        raise PaymentError("Choose receive or pay.")

    method = (method or "").strip().lower()
    if method not in (Payment.CASH, Payment.BANK):
        raise PaymentError("Choose cash or bank.")

    amount = money(amount)
    if amount <= ZERO:
        raise PaymentError("Enter an amount greater than zero.")

    if kind == Payment.RECEIVE:
        if party.party_type not in (Party.CUSTOMER, Party.BOTH):
            raise PaymentError("Receivables are for customers.")
        due = party_receivable(party.id)["due"]
        label = "receive"
    else:
        if party.party_type not in (Party.SUPPLIER, Party.BOTH):
            raise PaymentError("Payables are for suppliers.")
        due = party_payable(party.id)["due"]
        label = "pay"

    if due <= ZERO:
        raise PaymentError(f"Nothing left to {label} for this party.")
    if amount > due:
        raise PaymentError(f"Amount cannot be more than the due balance of {due}.")

    if not date:
        raise PaymentError("Choose a date.")

    payment = Payment.objects.create(
        party=party,
        kind=kind,
        method=method,
        amount=amount,
        date=date,
        remarks=(remarks or "").strip(),
    )
    return payment


def party_ledger_rows(*, search=""):
    qs = Party.objects.all().order_by("name", "id")
    search = (search or "").strip()
    if search:
        qs = qs.filter(models_q_name_or_phone(search))

    rows = []
    for party in qs:
        receivable = party_receivable(party.id)
        payable = party_payable(party.id)
        if (
            receivable["billed"] == ZERO
            and payable["billed"] == ZERO
            and receivable["received"] == ZERO
            and payable["paid"] == ZERO
        ):
            continue
        rows.append(
            {
                "id": party.id,
                "name": party.name,
                "phone": party.phone,
                "party_type": party.party_type,
                "receivable_billed": receivable["billed"],
                "receivable_received": receivable["received"],
                "receivable_due": receivable["due"],
                "payable_billed": payable["billed"],
                "payable_paid": payable["paid"],
                "payable_due": payable["due"],
            }
        )
    return rows


def models_q_name_or_phone(search):
    from django.db.models import Q

    return Q(name__icontains=search) | Q(phone__icontains=search)


def party_ledger_detail(party_id):
    try:
        party = Party.objects.get(pk=party_id)
    except Party.DoesNotExist as exc:
        raise PaymentError("That party was not found.") from exc

    receivable = party_receivable(party.id)
    payable = party_payable(party.id)

    entries = []
    for invoice in _confirmed_sales(party.id):
        entries.append(
            {
                "date": invoice.date,
                "sort": (invoice.date.isoformat(), "1-invoice", invoice.id),
                "type": "sale",
                "label": f"Sale {invoice.number}",
                "invoice_id": invoice.id,
                "invoice_kind": "sale",
                "receivable": money(invoice.total),
                "payable": ZERO,
                "remarks": invoice.notes or "",
            }
        )
    for invoice in _confirmed_purchases(party.id):
        entries.append(
            {
                "date": invoice.date,
                "sort": (invoice.date.isoformat(), "1-invoice", invoice.id),
                "type": "purchase",
                "label": f"Purchase {invoice.number}",
                "invoice_id": invoice.id,
                "invoice_kind": "purchase",
                "receivable": ZERO,
                "payable": money(invoice.total),
                "remarks": invoice.notes or "",
            }
        )
    for payment in Payment.objects.filter(party_id=party.id).order_by("date", "id"):
        method_label = "Cash" if payment.method == Payment.CASH else "Bank"
        if payment.kind == Payment.RECEIVE:
            entries.append(
                {
                    "date": payment.date,
                    "sort": (payment.date.isoformat(), "2-payment", payment.id),
                    "type": "receive",
                    "label": f"Payment received · {method_label}",
                    "invoice_id": None,
                    "invoice_kind": None,
                    "method": payment.method,
                    "receivable": money(-payment.amount),
                    "payable": ZERO,
                    "remarks": payment.remarks,
                }
            )
        else:
            entries.append(
                {
                    "date": payment.date,
                    "sort": (payment.date.isoformat(), "2-payment", payment.id),
                    "type": "pay",
                    "label": f"Payment made · {method_label}",
                    "invoice_id": None,
                    "invoice_kind": None,
                    "method": payment.method,
                    "receivable": ZERO,
                    "payable": money(-payment.amount),
                    "remarks": payment.remarks,
                }
            )

    entries.sort(key=lambda row: row["sort"])
    recv_bal = ZERO
    pay_bal = ZERO
    timeline = []
    for entry in entries:
        recv_bal = money(recv_bal + entry["receivable"])
        pay_bal = money(pay_bal + entry["payable"])
        timeline.append(
            {
                **{k: v for k, v in entry.items() if k != "sort"},
                "receivable_balance": recv_bal,
                "payable_balance": pay_bal,
            }
        )

    return {
        "party": {
            "id": party.id,
            "name": party.name,
            "phone": party.phone,
            "party_type": party.party_type,
            "address": party.address,
        },
        "receivable_due": receivable["due"],
        "payable_due": payable["due"],
        "entries": timeline,
        "as_of": timezone.localdate(),
    }
