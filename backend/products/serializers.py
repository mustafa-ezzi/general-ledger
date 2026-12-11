from decimal import ROUND_HALF_UP, Decimal

from rest_framework import serializers

from inventory.models import WarehouseStock
from inventory.services import StockError, create_product, money, normalize_product_units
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
    units_per_purchase = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        required=False,
        min_value=Decimal("0.001"),
        rounding=ROUND_HALF_UP,
    )
    sale_rate = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), rounding=ROUND_HALF_UP
    )
    purchase_rate = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), rounding=ROUND_HALF_UP
    )
    quantity_on_hand = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)
    warehouse_quantity = serializers.SerializerMethodField()
    purchase_quantity_on_hand = serializers.SerializerMethodField()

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
            "purchase_unit",
            "units_per_purchase",
            "sale_rate",
            "purchase_rate",
            "quantity_on_hand",
            "purchase_quantity_on_hand",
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

    def get_purchase_quantity_on_hand(self, obj):
        factor = obj.units_per_purchase or Decimal("1")
        if not factor or factor == 0:
            return None
        stock = obj.quantity_on_hand or Decimal("0")
        request = self.context.get("request")
        warehouse_id = request.query_params.get("warehouse") if request else None
        if warehouse_id:
            stock = self.get_warehouse_quantity(obj)
            if stock is None:
                return None
        return (Decimal(stock) / Decimal(factor)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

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
            raise serializers.ValidationError("Enter a sale unit, such as pcs or kg.")
        return value

    def validate_purchase_unit(self, value):
        return " ".join((value or "").split())

    def validate_sale_rate(self, value):
        return money(value)

    def validate_purchase_rate(self, value):
        return money(value)

    def create(self, validated_data):
        try:
            return create_product(**validated_data)
        except StockError as exc:
            raise serializers.ValidationError(exc.detail)

    def update(self, instance, validated_data):
        previous_image = instance.image_id
        validated_data.pop("opening_quantity", None)
        try:
            validated_data = normalize_product_units({**{
                "unit": instance.unit,
                "purchase_unit": instance.purchase_unit,
                "units_per_purchase": instance.units_per_purchase,
            }, **validated_data})
        except StockError as exc:
            raise serializers.ValidationError(exc.detail)
        instance = super().update(instance, validated_data)
        if previous_image and previous_image != instance.image_id:
            delete_image(previous_image)
        return instance
