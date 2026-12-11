from django.db import models
from django.db.models import Q

from parties.models import Party


class PurchaseInvoice(models.Model):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (DRAFT, "Draft"),
        (CONFIRMED, "Confirmed"),
        (CANCELLED, "Cancelled"),
    ]

    number = models.CharField(max_length=20, unique=True)
    date = models.DateField()
    party = models.ForeignKey(Party, related_name="purchase_invoices", on_delete=models.PROTECT)
    warehouse = models.ForeignKey(
        "inventory.Warehouse",
        related_name="purchase_invoices",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=DRAFT)
    notes = models.TextField(blank=True)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_by = models.CharField(max_length=16, default="percent")
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["draft", "confirmed", "cancelled"]),
                name="purchase_status_valid",
            ),
            models.CheckConstraint(condition=Q(discount_percent__gte=0), name="purchase_discount_percent_gte_0"),
            models.CheckConstraint(condition=Q(discount_percent__lte=100), name="purchase_discount_percent_lte_100"),
            models.CheckConstraint(condition=Q(discount_amount__gte=0), name="purchase_discount_amount_gte_0"),
            models.CheckConstraint(
                condition=Q(discount_by__in=["percent", "amount"]),
                name="purchase_discount_by_valid",
            ),
        ]

    def __str__(self):
        return self.number


class PurchaseLine(models.Model):
    PRODUCT = "product"
    SERVICE = "service"
    TYPE_CHOICES = [(PRODUCT, "Product"), (SERVICE, "Service")]

    invoice = models.ForeignKey(PurchaseInvoice, related_name="lines", on_delete=models.CASCADE)
    line_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default=PRODUCT)
    product = models.ForeignKey(
        "products.Product", related_name="purchase_lines", on_delete=models.PROTECT, null=True, blank=True
    )
    product_name = models.CharField(max_length=160)
    sku = models.CharField(max_length=40, blank=True)
    unit = models.CharField(max_length=24, blank=True)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    stock_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    units_per_purchase = models.DecimalField(max_digits=14, decimal_places=3, default=1)
    rate = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(line_type__in=["product", "service"]),
                name="purchase_line_type_valid",
            )
        ]

    def __str__(self):
        return f"{self.invoice.number} · {self.product_name}"
