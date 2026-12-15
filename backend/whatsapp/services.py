from django.utils import timezone

from purchases.models import PurchaseInvoice
from sales.models import SalesInvoice
from whatsapp.client import EvolutionClient, EvolutionError, evolution_configured, instance_name
from whatsapp.models import WhatsAppConnection
from whatsapp.pdf import build_invoice_pdf
from whatsapp.phone import normalize_whatsapp_number


class WhatsAppError(Exception):
    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


def error_body(exc):
    return {"detail": getattr(exc, "detail", str(exc))}


def remember_state(state, *, name=None):
    name = name or instance_name()
    row, _ = WhatsAppConnection.objects.update_or_create(
        instance_name=name,
        defaults={"state": (state or "").lower()},
    )
    return row


def stored_state():
    row = WhatsAppConnection.objects.filter(instance_name=instance_name()).first()
    return (row.state if row else "") or ""


def format_display_phone(digits):
    """Show a readable local-looking number when possible (Pakistan 92 → 0…)."""
    digits = "".join(ch for ch in str(digits or "") if ch.isdigit())
    if not digits:
        return ""
    if digits.startswith("92") and len(digits) >= 12:
        return "0" + digits[2:]
    if digits.startswith("0"):
        return digits
    return f"+{digits}"


def get_status():
    configured = evolution_configured()
    if not configured:
        return {
            "configured": False,
            "connected": False,
            "state": "unconfigured",
            "instance": instance_name(),
            "phone": "",
            "phone_display": "",
        }
    phone = ""
    try:
        client = EvolutionClient()
        client.ensure_instance()
        state = client.connection_state()
        remember_state(state)
        if state == "open":
            phone = client.connected_phone() or ""
    except EvolutionError as exc:
        state = stored_state() or "error"
        return {
            "configured": True,
            "connected": state == "open",
            "state": state,
            "instance": instance_name(),
            "phone": "",
            "phone_display": "",
            "detail": exc.detail,
        }
    return {
        "configured": True,
        "connected": state == "open",
        "state": state or "close",
        "instance": instance_name(),
        "phone": phone if state == "open" else "",
        "phone_display": format_display_phone(phone) if state == "open" else "",
    }


def get_qr():
    if not evolution_configured():
        raise WhatsAppError("WhatsApp is not configured. Set EVOLUTION_API_URL and EVOLUTION_API_KEY.")
    client = EvolutionClient()
    created = client.ensure_instance()
    state = client.connection_state()
    remember_state(state)
    if state == "open":
        phone = client.connected_phone() or ""
        return {
            "connected": True,
            "state": state,
            "qrcode": "",
            "phone": phone,
            "phone_display": format_display_phone(phone),
        }
    # Wake a stuck closed session before asking for a fresh QR.
    if state in ("close", "closed", ""):
        client.restart()
    qr = client.connect_qr()
    # Fresh create response sometimes already includes QR.
    qrcode = qr.get("qrcode") or ""
    if not qrcode and isinstance(created, dict):
        nested = created.get("qrcode")
        if isinstance(nested, dict):
            qrcode = nested.get("base64") or ""
        elif isinstance(nested, str):
            qrcode = nested
        elif created.get("base64"):
            qrcode = created["base64"]
        if qrcode and not str(qrcode).startswith("data:"):
            qrcode = f"data:image/png;base64,{qrcode}"
    state = client.connection_state()
    remember_state(state)
    phone = (client.connected_phone() or "") if state == "open" else ""
    return {
        "connected": state == "open",
        "state": state or "connecting",
        "qrcode": qrcode,
        "phone": phone,
        "phone_display": format_display_phone(phone),
    }


def disconnect():
    if not evolution_configured():
        raise WhatsAppError("WhatsApp is not configured.")
    client = EvolutionClient()
    client.logout()
    remember_state("close")
    return {"connected": False, "state": "close"}


def _load_invoice(kind, invoice_id):
    if kind == "sale":
        model = SalesInvoice
    elif kind == "purchase":
        model = PurchaseInvoice
    else:
        raise WhatsAppError("invoice_kind must be sale or purchase.")
    try:
        return (
            model.objects.select_related("party", "warehouse")
            .prefetch_related("lines")
            .get(pk=invoice_id)
        )
    except model.DoesNotExist as exc:
        raise WhatsAppError("That invoice was not found.") from exc


def send_invoice(*, kind, invoice_id):
    if not evolution_configured():
        raise WhatsAppError("WhatsApp is not configured. Set EVOLUTION_API_URL and EVOLUTION_API_KEY.")

    invoice = _load_invoice(kind, invoice_id)
    number = normalize_whatsapp_number(invoice.party.phone)
    if not number:
        raise WhatsAppError("This party has no valid phone number. Add a phone on the party first.")

    client = EvolutionClient()
    client.ensure_instance()
    state = client.connection_state()
    remember_state(state)
    if state != "open":
        raise WhatsAppError("WhatsApp is not connected. Open WhatsApp in the sidebar and scan the QR code.")

    lines = list(invoice.lines.all())
    pdf_bytes = build_invoice_pdf(kind=kind, invoice=invoice, lines=lines)
    label = "Purchase Invoice" if kind == "purchase" else "Invoice"
    caption = (
        f"Muffaddal General Order Suppliers — {label} {invoice.number} for {invoice.party.name}. "
        f"Total {invoice.total}. PDF attached."
    )
    file_name = f"{invoice.number}.pdf"
    try:
        client.send_document(
            number=number,
            pdf_bytes=pdf_bytes,
            file_name=file_name,
            caption=caption,
        )
    except EvolutionError as exc:
        raise WhatsAppError(exc.detail) from exc

    return {
        "ok": True,
        "to": number,
        "invoice": invoice.number,
        "sent_at": timezone.now().isoformat(),
    }


def apply_webhook_payload(payload):
    """Best-effort parse of Evolution CONNECTION_UPDATE payloads."""
    if not isinstance(payload, dict):
        return stored_state()

    state = ""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    if isinstance(data, dict):
        state = data.get("state") or data.get("status") or ""
        inst = data.get("instance")
        if not state and isinstance(inst, dict):
            state = inst.get("state") or inst.get("status") or ""
    event = str(payload.get("event") or "").lower()
    if not state and "connection" in event:
        state = str(payload.get("state") or "")

    state = str(state or "").lower()
    if state:
        remember_state(state)
    return state or stored_state()
