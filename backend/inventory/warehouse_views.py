from django.db.models import Count, Q, Sum
from rest_framework import serializers, viewsets
from rest_framework.response import Response

from inventory.models import Warehouse, WarehouseStock
from inventory.services import (
    StockError,
    create_warehouse,
    delete_warehouse,
    stock_error_body,
    update_warehouse,
)


class WarehouseSerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, required=False)
    stock_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=3, read_only=True, required=False
    )

    class Meta:
        model = Warehouse
        fields = [
            "id",
            "name",
            "is_active",
            "is_default",
            "product_count",
            "stock_quantity",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]


class WarehouseWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    is_active = serializers.BooleanField(required=False, default=True)
    is_default = serializers.BooleanField(required=False, default=False)


class WarehouseStockSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_sku = serializers.CharField(source="product.sku", read_only=True)
    product_unit = serializers.CharField(source="product.unit", read_only=True)

    class Meta:
        model = WarehouseStock
        fields = ["id", "product", "product_name", "product_sku", "product_unit", "quantity"]


class WarehouseViewSet(viewsets.ModelViewSet):
    serializer_class = WarehouseSerializer
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Warehouse.objects.annotate(
            product_count=Count("stocks", filter=Q(stocks__quantity__gt=0)),
            stock_quantity=Sum("stocks__quantity"),
        )
        if self.request.query_params.get("active") == "1":
            qs = qs.filter(is_active=True)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(name__icontains=search)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = WarehouseWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            warehouse = create_warehouse(**serializer.validated_data)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        warehouse = self.get_queryset().get(pk=warehouse.id)
        return Response(WarehouseSerializer(warehouse).data, status=201)

    def update(self, request, *args, **kwargs):
        warehouse = self.get_object()
        serializer = WarehouseWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_warehouse(warehouse.id, **serializer.validated_data)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        updated = self.get_queryset().get(pk=updated.id)
        return Response(WarehouseSerializer(updated).data)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        warehouse = self.get_object()
        try:
            delete_warehouse(warehouse.id)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        return Response(status=204)
