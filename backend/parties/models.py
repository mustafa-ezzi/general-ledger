from django.db import models


class Party(models.Model):
    CUSTOMER = "customer"
    SUPPLIER = "supplier"
    BOTH = "both"
    TYPE_CHOICES = [
        (CUSTOMER, "Customer"),
        (SUPPLIER, "Supplier"),
        (BOTH, "Both"),
    ]

    name = models.CharField(max_length=160)
    party_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name
