from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone


class DocumentSequence(models.Model):
    key = models.CharField(max_length=20, primary_key=True)
    last_value = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.key


class Warehouse(models.Model):
    name = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="warehouse_name_lower_uniq"),
        ]

    def __str__(self):
        return self.name


class WarehouseStock(models.Model):
    warehouse = models.ForeignKey(Warehouse, related_name="stocks", on_delete=models.PROTECT)
    product = models.ForeignKey("products.Product", related_name="warehouse_stocks", on_delete=models.CASCADE)
    quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["warehouse", "product"], name="warehouse_product_uniq"),
            models.CheckConstraint(condition=Q(quantity__gte=0), name="warehouse_stock_qty_gte_0"),
        ]

    def __str__(self):
        return f"{self.warehouse} · {self.product} · {self.quantity}"


class InventoryMovement(models.Model):
    IN = "in"
    OUT = "out"
    DIRECTIONS = [(IN, "In"), (OUT, "Out")]

    OPENING = "opening"
    PURCHASE = "purchase"
    SALE = "sale"
    REVERSAL = "reversal"
    SOURCES = [
        (OPENING, "Opening"),
        (PURCHASE, "Purchase"),
        (SALE, "Sale"),
        (REVERSAL, "Reversal"),
    ]

    product = models.ForeignKey("products.Product", related_name="movements", on_delete=models.PROTECT)
    warehouse = models.ForeignKey(
        Warehouse,
        related_name="movements",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    direction = models.CharField(max_length=8, choices=DIRECTIONS)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    balance_after = models.DecimalField(max_digits=14, decimal_places=3)
    source_type = models.CharField(max_length=16, choices=SOURCES)
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    purchase_line = models.ForeignKey(
        "purchases.PurchaseLine",
        null=True,
        blank=True,
        related_name="movements",
        on_delete=models.PROTECT,
    )
    sales_line = models.ForeignKey(
        "sales.SalesLine",
        null=True,
        blank=True,
        related_name="movements",
        on_delete=models.PROTECT,
    )
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(fields=["product", "occurred_at"]),
            models.Index(fields=["warehouse", "product", "occurred_at"]),
            models.Index(fields=["source_type"]),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=0), name="movement_qty_gte_0"),
            models.CheckConstraint(condition=Q(balance_after__gte=0), name="movement_balance_gte_0"),
            models.CheckConstraint(condition=Q(direction__in=["in", "out"]), name="movement_direction_valid"),
        ]

    def __str__(self):
        return f"{self.product} {self.direction} {self.quantity}"
