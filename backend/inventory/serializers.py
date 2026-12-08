from decimal import ROUND_HALF_UP, Decimal

from rest_framework import serializers

from inventory.models import InventoryMovement


def linked_invoice(movement):
    if movement.purchase_line_id:
        invoice = movement.purchase_line.invoice
        return "purchase", invoice.id, invoice.number
    if movement.sales_line_id:
        invoice = movement.sales_line.invoice
        return "sale", invoice.id, invoice.number
    return None, None, None


class MovementSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_unit = serializers.CharField(source="product.unit", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True, default="")
    invoice_kind = serializers.SerializerMethodField()
    invoice_id = serializers.SerializerMethodField()
    invoice_number = serializers.SerializerMethodField()

    class Meta:
        model = InventoryMovement
        fields = [
            "id",
            "occurred_at",
            "product",
            "product_name",
            "product_sku",
            "product_unit",
            "warehouse",
            "warehouse_name",
            "direction",
            "quantity",
            "balance_after",
            "source_type",
            "rate",
            "note",
            "invoice_kind",
            "invoice_id",
            "invoice_number",
        ]

    def get_invoice_kind(self, obj):
        return linked_invoice(obj)[0]

    def get_invoice_id(self, obj):
        return linked_invoice(obj)[1]

    def get_invoice_number(self, obj):
        return linked_invoice(obj)[2]


class LineWriteSerializer(serializers.Serializer):
    line_type = serializers.ChoiceField(choices=["product", "service"], default="product")
    product_id = serializers.IntegerField(required=False, allow_null=True)
    name = serializers.CharField(required=False, allow_blank=True, max_length=160)
    quantity = serializers.DecimalField(max_digits=14, decimal_places=3, rounding=ROUND_HALF_UP)
    rate = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
        rounding=ROUND_HALF_UP,
    )
    tax_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0"),
        max_value=Decimal("100"),
        rounding=ROUND_HALF_UP,
    )


class InvoiceWriteSerializer(serializers.Serializer):
    date = serializers.DateField()
    party_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    discount_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
        default=Decimal("0"),
        min_value=Decimal("0"),
        max_value=Decimal("100"),
        rounding=ROUND_HALF_UP,
    )
    discount_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        required=False,
        default=Decimal("0"),
        min_value=Decimal("0"),
        rounding=ROUND_HALF_UP,
    )
    discount_by = serializers.ChoiceField(choices=["percent", "amount"], required=False, default="percent")
    lines = LineWriteSerializer(many=True)

    def validate_lines(self, value):
        if not value:
            raise serializers.ValidationError("Add at least one product line.")
        return value
