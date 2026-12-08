from inventory.invoice_views import build_invoice_viewset
from inventory.serializers import InvoiceWriteSerializer
from inventory.services import (
    cancel_purchase,
    confirm_purchase,
    create_purchase,
    delete_purchase,
    update_purchase,
)
from purchases.models import PurchaseInvoice
from purchases.serializers import PurchaseInvoiceSerializer

PurchaseInvoiceViewSet = build_invoice_viewset(
    model=PurchaseInvoice,
    read_serializer=PurchaseInvoiceSerializer,
    write_serializer=InvoiceWriteSerializer,
    create_invoice=create_purchase,
    update_invoice=update_purchase,
    confirm_invoice=confirm_purchase,
    cancel_invoice=cancel_purchase,
    delete_invoice=delete_purchase,
)
