from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Product(models.Model):
    name = models.CharField(max_length=160)
    sku = models.CharField(max_length=40, unique=True)
    brand = models.CharField(max_length=80, blank=True)
    size = models.CharField(max_length=80, blank=True)
    image_url = models.URLField(max_length=500, blank=True)
    image_id = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=24, default="pcs")  # sale / stock unit
    purchase_unit = models.CharField(max_length=24, blank=True)  # blank = same as sale unit
    units_per_purchase = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=1,
        validators=[MinValueValidator(Decimal("0.001"))],
        help_text="How many sale units equal one purchase unit. Example: 1 kg = 10 pcs → 10.",
    )
    sale_rate = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    purchase_rate = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    quantity_on_hand = models.DecimalField(max_digits=14, decimal_places=3, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantity_on_hand__gte=0), name="product_qty_gte_0"),
            models.CheckConstraint(condition=Q(sale_rate__gte=0), name="product_sale_rate_gte_0"),
            models.CheckConstraint(condition=Q(purchase_rate__gte=0), name="product_purchase_rate_gte_0"),
            models.CheckConstraint(condition=Q(units_per_purchase__gt=0), name="product_units_per_purchase_gt_0"),
            models.UniqueConstraint(Lower("sku"), name="product_sku_lower_uniq"),
        ]

    def resolved_purchase_unit(self):
        return (self.purchase_unit or self.unit or "pcs").strip() or self.unit

    def __str__(self):
        return f"{self.name} ({self.sku})"
