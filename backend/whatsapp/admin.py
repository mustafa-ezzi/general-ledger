from django.contrib import admin

from whatsapp.models import WhatsAppConnection


@admin.register(WhatsAppConnection)
class WhatsAppConnectionAdmin(admin.ModelAdmin):
    list_display = ("instance_name", "state", "updated_at")
    readonly_fields = ("updated_at",)
