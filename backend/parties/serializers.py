from rest_framework import serializers

from parties.models import Party


class PartySerializer(serializers.ModelSerializer):
    class Meta:
        model = Party
        fields = ["id", "name", "party_type", "phone", "address", "created_at"]
        read_only_fields = ["created_at"]
        extra_kwargs = {
            "phone": {"required": False, "allow_blank": True},
            "address": {"required": False, "allow_blank": True},
        }

    def validate_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Enter a name.")
        return value

    def validate_phone(self, value):
        return value.strip()

    def validate_address(self, value):
        return value.strip()
