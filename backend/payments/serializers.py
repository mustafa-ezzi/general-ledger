from decimal import Decimal

from rest_framework import serializers


class PaymentWriteSerializer(serializers.Serializer):
    party_id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    date = serializers.DateField()
    method = serializers.ChoiceField(choices=["cash", "bank"])
    remarks = serializers.CharField(required=False, allow_blank=True, default="")
