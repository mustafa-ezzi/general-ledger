from rest_framework import serializers

from sales.models import SalesInvoice, SalesLine


class SalesLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesLine
        fields = [
            "id",
            "line_type",
            "product",
            "product_name",
            "sku",
            "unit",
            "quantity",
            "stock_quantity",
            "rate",
            "tax_percent",
            "amount",
        ]


class SalesInvoiceSerializer(serializers.ModelSerializer):
    lines = SalesLineSerializer(many=True, read_only=True)
    party_name = serializers.CharField(source="party.name", read_only=True)
    party_phone = serializers.CharField(source="party.phone", read_only=True)
    party_address = serializers.CharField(source="party.address", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True, default="")

    class Meta:
        model = SalesInvoice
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
