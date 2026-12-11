from django.db import models
from django.db.models import Q

from parties.models import Party


class SalesInvoice(models.Model):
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
    party = models.ForeignKey(Party, related_name="sales_invoices", on_delete=models.PROTECT)
    warehouse = models.ForeignKey(
        "inventory.Warehouse",
        related_name="sales_invoices",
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
                name="sale_status_valid",
            ),
            models.CheckConstraint(condition=Q(discount_percent__gte=0), name="sale_discount_percent_gte_0"),
            models.CheckConstraint(condition=Q(discount_percent__lte=100), name="sale_discount_percent_lte_100"),
            models.CheckConstraint(condition=Q(discount_amount__gte=0), name="sale_discount_amount_gte_0"),
            models.CheckConstraint(
                condition=Q(discount_by__in=["percent", "amount"]),
                name="sale_discount_by_valid",
            ),
        ]

    def __str__(self):
        return self.number


class SalesLine(models.Model):
    PRODUCT = "product"
    SERVICE = "service"
    TYPE_CHOICES = [(PRODUCT, "Product"), (SERVICE, "Service")]

    invoice = models.ForeignKey(SalesInvoice, related_name="lines", on_delete=models.CASCADE)
    line_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default=PRODUCT)
    product = models.ForeignKey(
        "products.Product", related_name="sales_lines", on_delete=models.PROTECT, null=True, blank=True
    )
    product_name = models.CharField(max_length=160)
    sku = models.CharField(max_length=40, blank=True)
    unit = models.CharField(max_length=24, blank=True)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    stock_quantity = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    rate = models.DecimalField(max_digits=12, decimal_places=2)
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(line_type__in=["product", "service"]),
                name="sale_line_type_valid",
            ),
            models.CheckConstraint(condition=Q(tax_percent__gte=0), name="sale_tax_gte_0"),
            models.CheckConstraint(condition=Q(tax_percent__lte=100), name="sale_tax_lte_100"),
        ]

    def __str__(self):
        return f"{self.invoice.number} · {self.product_name}"
