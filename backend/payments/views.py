from rest_framework.response import Response
from rest_framework.views import APIView

from payments.models import Payment
from payments.serializers import PaymentWriteSerializer
from payments.services import (
    PaymentError,
    list_payable_parties,
    list_receivable_parties,
    party_ledger_detail,
    party_ledger_rows,
    party_settlement,
    payment_error_body,
    record_payment,
)


class ReceivablePartyListView(APIView):
    def get(self, request):
        return Response(list_receivable_parties())


class ReceivablePartyDetailView(APIView):
    def get(self, request, party_id):
        try:
            return Response(party_settlement(party_id, kind=Payment.RECEIVE))
        except PaymentError as exc:
            return Response(payment_error_body(exc), status=404)


class ReceivablePaymentCreateView(APIView):
    def post(self, request):
        serializer = PaymentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            payment = record_payment(
                party_id=data["party_id"],
                kind=Payment.RECEIVE,
                amount=data["amount"],
                date=data["date"],
                method=data["method"],
                remarks=data.get("remarks", ""),
            )
        except PaymentError as exc:
            return Response(payment_error_body(exc), status=400)
        detail = party_settlement(payment.party_id, kind=Payment.RECEIVE)
        return Response(detail, status=201)


class PayablePartyListView(APIView):
    def get(self, request):
        return Response(list_payable_parties())


class PayablePartyDetailView(APIView):
    def get(self, request, party_id):
        try:
            return Response(party_settlement(party_id, kind=Payment.PAY))
        except PaymentError as exc:
            return Response(payment_error_body(exc), status=404)


class PayablePaymentCreateView(APIView):
    def post(self, request):
        serializer = PaymentWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            payment = record_payment(
                party_id=data["party_id"],
                kind=Payment.PAY,
                amount=data["amount"],
                date=data["date"],
                method=data["method"],
                remarks=data.get("remarks", ""),
            )
        except PaymentError as exc:
            return Response(payment_error_body(exc), status=400)
        detail = party_settlement(payment.party_id, kind=Payment.PAY)
        return Response(detail, status=201)


class PartyLedgerListView(APIView):
    def get(self, request):
        search = request.query_params.get("search") or ""
        return Response(party_ledger_rows(search=search))


class PartyLedgerDetailView(APIView):
    def get(self, request, party_id):
        try:
            return Response(party_ledger_detail(party_id))
        except PaymentError as exc:
            return Response(payment_error_body(exc), status=404)
