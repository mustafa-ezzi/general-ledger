from rest_framework import serializers

from purchases.models import PurchaseInvoice, PurchaseLine


class PurchaseLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseLine
        fields = [
            "id",
            "line_type",
            "product",
            "product_name",
            "sku",
            "unit",
            "quantity",
            "stock_quantity",
            "units_per_purchase",
            "rate",
            "amount",
        ]


class PurchaseInvoiceSerializer(serializers.ModelSerializer):
    lines = PurchaseLineSerializer(many=True, read_only=True)
    party_name = serializers.CharField(source="party.name", read_only=True)
    party_phone = serializers.CharField(source="party.phone", read_only=True)
    party_address = serializers.CharField(source="party.address", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True, default="")

    class Meta:
        model = PurchaseInvoice
        fields = [
            "id",
            "number",
            "date",
            "party",
            "party_name",
            "party_phone",
            "party_address",
            "warehouse",
            "warehouse_name",
            "status",
            "notes",
            "subtotal",
            "discount_percent",
            "discount_amount",
            "discount_by",
            "total",
            "created_at",
            "confirmed_at",
            "cancelled_at",
            "lines",
        ]
