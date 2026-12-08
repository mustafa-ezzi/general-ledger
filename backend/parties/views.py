from django.db.models import Q
from django.db.models.deletion import ProtectedError
from rest_framework import viewsets
from rest_framework.response import Response

from parties.models import Party
from parties.serializers import PartySerializer


class PartyViewSet(viewsets.ModelViewSet):
    serializer_class = PartySerializer

    def get_queryset(self):
        qs = Party.objects.all()
        role = self.request.query_params.get("role")
        if role == "supplier":
            qs = qs.filter(party_type__in=[Party.SUPPLIER, Party.BOTH])
        elif role == "customer":
            qs = qs.filter(party_type__in=[Party.CUSTOMER, Party.BOTH])
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        return qs

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This name is already used on an invoice, so it stays in the list."},
                status=400,
            )
