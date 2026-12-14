from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from accounts.views import LoginView, LogoutView, MeView
from inventory.views import DashboardView, MovementViewSet
from inventory.warehouse_views import WarehouseViewSet
from parties.views import PartyViewSet
from payments.views import (
    PayablePartyDetailView,
    PayablePartyListView,
    PayablePaymentCreateView,
    PartyLedgerDetailView,
    PartyLedgerListView,
    ReceivablePartyDetailView,
    ReceivablePartyListView,
    ReceivablePaymentCreateView,
)
from products.views import ProductImageUploadView, ProductViewSet
from purchases.views import PurchaseInvoiceViewSet
from sales.views import SalesInvoiceViewSet
from whatsapp.views import (
    WhatsAppDisconnectView,
    WhatsAppQrView,
    WhatsAppSendInvoiceView,
    WhatsAppStatusView,
    WhatsAppWebhookView,
)

admin.site.site_header = "Muffaddal General Order Suppliers"
admin.site.site_title = "Muffaddal General Order Suppliers"

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("parties", PartyViewSet, basename="party")
router.register("purchases", PurchaseInvoiceViewSet, basename="purchase")
router.register("sales", SalesInvoiceViewSet, basename="sale")
router.register("warehouses", WarehouseViewSet, basename="warehouse")
router.register("inventory", MovementViewSet, basename="inventory")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/products/images/", ProductImageUploadView.as_view()),
    path("api/auth/login/", LoginView.as_view()),
    path("api/auth/logout/", LogoutView.as_view()),
    path("api/auth/me/", MeView.as_view()),
    path("api/dashboard/", DashboardView.as_view()),
    path("api/receivables/parties/", ReceivablePartyListView.as_view()),
    path("api/receivables/parties/<int:party_id>/", ReceivablePartyDetailView.as_view()),
    path("api/receivables/payments/", ReceivablePaymentCreateView.as_view()),
    path("api/payables/parties/", PayablePartyListView.as_view()),
    path("api/payables/parties/<int:party_id>/", PayablePartyDetailView.as_view()),
    path("api/payables/payments/", PayablePaymentCreateView.as_view()),
    path("api/party-ledger/", PartyLedgerListView.as_view()),
    path("api/party-ledger/<int:party_id>/", PartyLedgerDetailView.as_view()),
    path("api/whatsapp/status/", WhatsAppStatusView.as_view()),
    path("api/whatsapp/qr/", WhatsAppQrView.as_view()),
    path("api/whatsapp/disconnect/", WhatsAppDisconnectView.as_view()),
    path("api/whatsapp/send-invoice/", WhatsAppSendInvoiceView.as_view()),
    path("api/whatsapp/webhook/", WhatsAppWebhookView.as_view()),
    path("api/", include(router.urls)),
]
