from django.contrib import admin

from payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "method", "party", "amount", "date", "created_at")
    list_filter = ("kind", "method", "date")
    search_fields = ("party__name", "remarks")
