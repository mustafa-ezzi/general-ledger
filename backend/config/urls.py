from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from accounts.views import LoginView, LogoutView, MeView
from inventory.views import DashboardView, MovementViewSet
from inventory.warehouse_views import WarehouseViewSet
from parties.views import PartyViewSet
from products.views import ProductImageUploadView, ProductViewSet
from purchases.views import PurchaseInvoiceViewSet
from sales.views import SalesInvoiceViewSet

admin.site.site_header = "General Ledger"
admin.site.site_title = "General Ledger"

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
    path("api/", include(router.urls)),
]
