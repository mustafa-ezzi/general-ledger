from inventory.invoice_views import build_invoice_viewset
from inventory.serializers import InvoiceWriteSerializer
from inventory.services import cancel_sale, confirm_sale, create_sale, delete_sale, update_sale
from sales.models import SalesInvoice
from sales.serializers import SalesInvoiceSerializer

SalesInvoiceViewSet = build_invoice_viewset(
    model=SalesInvoice,
    read_serializer=SalesInvoiceSerializer,
    write_serializer=InvoiceWriteSerializer,
    create_invoice=create_sale,
    update_invoice=update_sale,
    confirm_invoice=confirm_sale,
    cancel_invoice=cancel_sale,
    delete_invoice=delete_sale,
)
