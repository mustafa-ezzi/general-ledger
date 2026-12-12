from django.db import models
from django.db.models import Q

from parties.models import Party


class Payment(models.Model):
    """Money moved against a party's invoice dues.

    RECEIVE = customer pays us (clears receivables from sales).
    PAY = we pay a supplier (clears payables from purchases).
    """

    RECEIVE = "receive"
    PAY = "pay"
    KIND_CHOICES = [
        (RECEIVE, "Receive"),
        (PAY, "Pay"),
    ]

    CASH = "cash"
    BANK = "bank"
    METHOD_CHOICES = [
        (CASH, "Cash"),
        (BANK, "Bank"),
    ]

    party = models.ForeignKey(Party, related_name="payments", on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    method = models.CharField(max_length=16, choices=METHOD_CHOICES, default=CASH)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    date = models.DateField()
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["receive", "pay"]),
                name="payment_kind_valid",
            ),
            models.CheckConstraint(
                condition=Q(method__in=["cash", "bank"]),
                name="payment_method_valid",
            ),
            models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_gt_0"),
        ]

    def __str__(self):
        return f"{self.kind} {self.method} {self.amount} · {self.party}"
