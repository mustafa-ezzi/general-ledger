from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from whatsapp.client import EvolutionClient
from whatsapp.phone import normalize_whatsapp_number
from whatsapp.services import WhatsAppError, format_display_phone, send_invoice


class PhoneNormalizeTests(APITestCase):
    def test_pakistan_local_numbers(self):
        self.assertEqual(normalize_whatsapp_number("03001234567", default_country="92"), "923001234567")
        self.assertEqual(normalize_whatsapp_number("+92 300 1234567", default_country="92"), "923001234567")
        self.assertEqual(normalize_whatsapp_number("923001234567", default_country="92"), "923001234567")

    def test_empty_and_short(self):
        self.assertEqual(normalize_whatsapp_number(""), "")
        self.assertEqual(normalize_whatsapp_number("123"), "")

    def test_display_phone(self):
        self.assertEqual(format_display_phone("923009275509"), "03009275509")
        self.assertEqual(format_display_phone("03009275509"), "03009275509")
        self.assertEqual(format_display_phone(""), "")

    def test_jid_to_phone(self):
        self.assertEqual(EvolutionClient._jid_to_phone("923009275509@s.whatsapp.net"), "923009275509")
        self.assertEqual(EvolutionClient._jid_to_phone(""), "")


class WhatsAppApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("keeper", password="secret")
        self.client.force_authenticate(self.user)

    def party(self, phone="03001112233"):
        response = self.client.post(
            "/api/parties/",
            {"name": "Ali Traders", "party_type": "customer", "phone": phone},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def product(self):
        response = self.client.post(
            "/api/products/",
            {
                "name": "Tea",
                "unit": "pcs",
                "sale_rate": "100.00",
                "purchase_rate": "80.00",
                "opening_quantity": "20",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def warehouse_id(self):
        response = self.client.get("/api/warehouses/", {"page_size": 10})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.data["results"] if "results" in response.data else response.data
        return rows[0]["id"]

    def sale(self, party_id, product_id):
        create = self.client.post(
            "/api/sales/",
            {
                "party_id": party_id,
                "warehouse_id": self.warehouse_id(),
                "date": "2026-01-10",
                "notes": "",
                "lines": [{"line_type": "product", "product_id": product_id, "quantity": "2", "rate": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(create.status_code, 201, create.content)
        return create.data

    def test_status_unconfigured(self):
        with patch.dict("os.environ", {"EVOLUTION_API_URL": "", "EVOLUTION_API_KEY": ""}, clear=False):
            response = self.client.get("/api/whatsapp/status/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.data["configured"])
        self.assertFalse(response.data["connected"])
        self.assertEqual(response.data.get("phone"), "")

    @patch("whatsapp.services.EvolutionClient")
    def test_status_includes_connected_phone(self, client_cls):
        mock = client_cls.return_value
        mock.ensure_instance.return_value = None
        mock.connection_state.return_value = "open"
        mock.connected_phone.return_value = "923009275509"
        with patch.dict(
            "os.environ",
            {
                "EVOLUTION_API_URL": "https://evolution.example",
                "EVOLUTION_API_KEY": "test-key",
                "EVOLUTION_INSTANCE": "mufaddal",
            },
            clear=False,
        ):
            response = self.client.get("/api/whatsapp/status/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.data["connected"])
        self.assertEqual(response.data["phone"], "923009275509")
        self.assertEqual(response.data["phone_display"], "03009275509")

    def test_send_rejects_missing_phone(self):
        party = self.party(phone="")
        product = self.product()
        sale = self.sale(party["id"], product["id"])
        with patch.dict(
            "os.environ",
            {
                "EVOLUTION_API_URL": "https://evolution.example",
                "EVOLUTION_API_KEY": "test-key",
                "EVOLUTION_INSTANCE": "mufaddal",
            },
            clear=False,
        ):
            response = self.client.post(
                "/api/whatsapp/send-invoice/",
                {"invoice_kind": "sale", "invoice_id": sale["id"]},
                format="json",
            )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("phone", response.data["detail"].lower())

    @patch("whatsapp.services.EvolutionClient")
    def test_send_rejects_when_not_connected(self, client_cls):
        party = self.party()
        product = self.product()
        sale = self.sale(party["id"], product["id"])
        mock = client_cls.return_value
        mock.ensure_instance.return_value = None
        mock.connection_state.return_value = "close"

        with patch.dict(
            "os.environ",
            {
                "EVOLUTION_API_URL": "https://evolution.example",
                "EVOLUTION_API_KEY": "test-key",
                "EVOLUTION_INSTANCE": "mufaddal",
            },
            clear=False,
        ):
            response = self.client.post(
                "/api/whatsapp/send-invoice/",
                {"invoice_kind": "sale", "invoice_id": sale["id"]},
                format="json",
            )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn("not connected", response.data["detail"].lower())

    @patch("whatsapp.services.EvolutionClient")
    def test_send_invoice_ok(self, client_cls):
        party = self.party()
        product = self.product()
        sale = self.sale(party["id"], product["id"])
        mock = client_cls.return_value
        mock.ensure_instance.return_value = None
        mock.connection_state.return_value = "open"
        mock.send_document.return_value = {"key": {"id": "1"}}

        with patch.dict(
            "os.environ",
            {
                "EVOLUTION_API_URL": "https://evolution.example",
                "EVOLUTION_API_KEY": "test-key",
                "EVOLUTION_INSTANCE": "mufaddal",
                "WHATSAPP_DEFAULT_COUNTRY": "92",
            },
            clear=False,
        ):
            response = self.client.post(
                "/api/whatsapp/send-invoice/",
                {"invoice_kind": "sale", "invoice_id": sale["id"]},
                format="json",
            )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.data["ok"])
        self.assertEqual(response.data["to"], "923001112233")
        mock.send_document.assert_called_once()
        kwargs = mock.send_document.call_args.kwargs
        self.assertEqual(kwargs["number"], "923001112233")
        self.assertTrue(kwargs["file_name"].endswith(".pdf"))
        self.assertTrue(kwargs["pdf_bytes"].startswith(b"%PDF"))
        self.assertIn(sale["number"], kwargs["caption"])
        self.assertIn(str(Decimal(sale["total"])), kwargs["caption"].replace(",", ""))

    def test_send_invoice_service_missing_config(self):
        party = self.party()
        product = self.product()
        sale = self.sale(party["id"], product["id"])
        with patch.dict("os.environ", {"EVOLUTION_API_URL": "", "EVOLUTION_API_KEY": ""}, clear=False):
            with self.assertRaises(WhatsAppError):
                send_invoice(kind="sale", invoice_id=sale["id"])
