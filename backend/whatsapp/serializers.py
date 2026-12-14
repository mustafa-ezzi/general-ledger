from rest_framework import serializers


class SendInvoiceSerializer(serializers.Serializer):
    invoice_kind = serializers.ChoiceField(choices=["sale", "purchase"])
    invoice_id = serializers.IntegerField(min_value=1)
