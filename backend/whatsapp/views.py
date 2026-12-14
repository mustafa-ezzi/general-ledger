import os

from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from whatsapp.client import EvolutionError
from whatsapp.serializers import SendInvoiceSerializer
from whatsapp.services import (
    WhatsAppError,
    apply_webhook_payload,
    disconnect,
    error_body,
    get_qr,
    get_status,
    send_invoice,
)


class WhatsAppStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(get_status())


class WhatsAppQrView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            return Response(get_qr())
        except (WhatsAppError, EvolutionError) as exc:
            return Response(error_body(exc), status=400)


class WhatsAppDisconnectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            return Response(disconnect())
        except (WhatsAppError, EvolutionError) as exc:
            return Response(error_body(exc), status=400)


class WhatsAppSendInvoiceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SendInvoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = send_invoice(kind=data["invoice_kind"], invoice_id=data["invoice_id"])
        except (WhatsAppError, EvolutionError) as exc:
            return Response(error_body(exc), status=400)
        return Response(result)


class WhatsAppWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        expected = (os.environ.get("EVOLUTION_API_KEY") or "").strip()
        provided = (
            request.headers.get("apikey")
            or request.headers.get("Authorization")
            or request.query_params.get("apikey")
            or ""
        ).replace("Bearer ", "").strip()
        if expected and provided and provided != expected:
            return Response({"detail": "Unauthorized webhook."}, status=401)
        state = apply_webhook_payload(request.data if isinstance(request.data, dict) else {})
        return Response({"ok": True, "state": state})
