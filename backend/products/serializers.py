from decimal import ROUND_HALF_UP, Decimal

from rest_framework import serializers

from inventory.models import WarehouseStock
from inventory.services import create_product, money
from products.images import delete_image, image_id_from_url
from products.models import Product


class ProductSerializer(serializers.ModelSerializer):
    opening_quantity = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        required=False,
        write_only=True,
        min_value=Decimal("0"),
        rounding=ROUND_HALF_UP,
    )
    warehouse_id = serializers.IntegerField(required=False, write_only=True, allow_null=True)
    sale_rate = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), rounding=ROUND_HALF_UP
    )
    purchase_rate = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), rounding=ROUND_HALF_UP
    )
    quantity_on_hand = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)
    warehouse_quantity = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "sku",
            "brand",
            "size",
            "image_url",
            "unit",
            "sale_rate",
            "purchase_rate",
            "quantity_on_hand",
            "warehouse_quantity",
            "is_active",
            "opening_quantity",
            "warehouse_id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["sku", "created_at", "updated_at"]

    def get_warehouse_quantity(self, obj):
        request = self.context.get("request")
        warehouse_id = request.query_params.get("warehouse") if request else None
        if not warehouse_id:
            return None
        if hasattr(obj, "filtered_warehouse_qty"):
            return obj.filtered_warehouse_qty
        row = WarehouseStock.objects.filter(product_id=obj.id, warehouse_id=warehouse_id).first()
        return row.quantity if row else Decimal("0.000")

    def validate(self, attrs):
        if self.instance is not None and "opening_quantity" in getattr(self, "initial_data", {}):
            raise serializers.ValidationError(
                {"opening_quantity": "Opening quantity is only set when the product is created."}
            )
        if "image_url" in attrs:
            url = (attrs.get("image_url") or "").strip()
            if not url:
                attrs["image_url"] = ""
                attrs["image_id"] = ""
            else:
                image_id = image_id_from_url(url)
                if not image_id:
                    raise serializers.ValidationError(
                        {"image_url": "The picture address is not a stored product picture."}
                    )
                attrs["image_url"] = url
                attrs["image_id"] = image_id
        return attrs

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter a name.")
        return value

    def validate_brand(self, value):
        return " ".join((value or "").split())

    def validate_size(self, value):
        return " ".join((value or "").split())

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter a unit, such as pcs or kg.")
        return value

    def validate_sale_rate(self, value):
        return money(value)

    def validate_purchase_rate(self, value):
        return money(value)

    def create(self, validated_data):
        return create_product(**validated_data)

    def update(self, instance, validated_data):
        previous_image = instance.image_id
        validated_data.pop("opening_quantity", None)
        instance = super().update(instance, validated_data)
        if previous_image and previous_image != instance.image_id:
            delete_image(previous_image)
        return instance
