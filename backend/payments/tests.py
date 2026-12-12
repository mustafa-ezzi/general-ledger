from decimal import Decimal

from django.contrib.auth.models import User
from rest_framework.test import APITestCase


class PaymentApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("keeper", password="secret")
        self.client.force_authenticate(self.user)

    def party(self, name="Ali Traders", party_type="both"):
        response = self.client.post(
            "/api/parties/",
            {"name": name, "party_type": party_type, "phone": "03001112233"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def product(self, **overrides):
        payload = {
            "name": "Tea",
            "unit": "pcs",
            "sale_rate": "100.00",
            "purchase_rate": "80.00",
            "opening_quantity": "50",
        }
        payload.update(overrides)
        response = self.client.post("/api/products/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def warehouse_id(self):
        response = self.client.get("/api/warehouses/", {"page_size": 10})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.data["results"] if "results" in response.data else response.data
        return rows[0]["id"]

    def confirm_sale(self, party_id, product_id, quantity="2", rate="100.00"):
        create = self.client.post(
            "/api/sales/",
            {
                "party_id": party_id,
                "warehouse_id": self.warehouse_id(),
                "date": "2026-01-10",
                "notes": "",
                "lines": [{"line_type": "product", "product_id": product_id, "quantity": quantity, "rate": rate}],
            },
            format="json",
        )
        self.assertEqual(create.status_code, 201, create.content)
        confirm = self.client.post(f"/api/sales/{create.data['id']}/confirm/")
        self.assertEqual(confirm.status_code, 200, confirm.content)
        return confirm.data

    def confirm_purchase(self, party_id, product_id, quantity="5", rate="80.00"):
        create = self.client.post(
            "/api/purchases/",
            {
                "party_id": party_id,
                "warehouse_id": self.warehouse_id(),
                "date": "2026-01-08",
                "notes": "",
                "lines": [{"line_type": "product", "product_id": product_id, "quantity": quantity, "rate": rate}],
            },
            format="json",
        )
        self.assertEqual(create.status_code, 201, create.content)
        confirm = self.client.post(f"/api/purchases/{create.data['id']}/confirm/")
        self.assertEqual(confirm.status_code, 200, confirm.content)
        return confirm.data

    def test_receivable_payment_reduces_due(self):
        party = self.party(party_type="customer")
        product = self.product()
        sale = self.confirm_sale(party["id"], product["id"], quantity="2", rate="100.00")
        self.assertEqual(Decimal(sale["total"]), Decimal("200.00"))

        listed = self.client.get("/api/receivables/parties/")
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(Decimal(listed.data[0]["due"]), Decimal("200.00"))

        detail = self.client.get(f"/api/receivables/parties/{party['id']}/")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(Decimal(detail.data["due"]), Decimal("200.00"))
        self.assertEqual(len(detail.data["invoices"]), 1)

        paid = self.client.post(
            "/api/receivables/payments/",
            {
                "party_id": party["id"],
                "amount": "75.00",
                "date": "2026-01-12",
                "method": "cash",
                "remarks": "Partial cash",
            },
            format="json",
        )
        self.assertEqual(paid.status_code, 201, paid.content)
        self.assertEqual(Decimal(paid.data["due"]), Decimal("125.00"))
        self.assertEqual(Decimal(paid.data["invoices"][0]["paid"]), Decimal("75.00"))
        self.assertEqual(paid.data["invoices"][0]["status"], "partial")
        self.assertEqual(paid.data["payments"][0]["method"], "cash")

        again = self.client.post(
            "/api/receivables/payments/",
            {
                "party_id": party["id"],
                "amount": "125.00",
                "date": "2026-01-13",
                "method": "bank",
                "remarks": "",
            },
            format="json",
        )
        self.assertEqual(again.status_code, 201, again.content)
        self.assertEqual(Decimal(again.data["due"]), Decimal("0.00"))
        self.assertEqual(again.data["invoices"][0]["status"], "paid")

        empty = self.client.get("/api/receivables/parties/")
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.data, [])

    def test_payable_payment_and_party_ledger(self):
        party = self.party(party_type="supplier")
        product = self.product(opening_quantity="0")
        purchase = self.confirm_purchase(party["id"], product["id"], quantity="5", rate="80.00")
        self.assertEqual(Decimal(purchase["total"]), Decimal("400.00"))

        listed = self.client.get("/api/payables/parties/")
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(Decimal(listed.data[0]["due"]), Decimal("400.00"))

        paid = self.client.post(
            "/api/payables/payments/",
            {
                "party_id": party["id"],
                "amount": "150.00",
                "date": "2026-01-15",
                "method": "bank",
                "remarks": "Bank transfer",
            },
            format="json",
        )
        self.assertEqual(paid.status_code, 201, paid.content)
        self.assertEqual(Decimal(paid.data["due"]), Decimal("250.00"))

        ledger = self.client.get("/api/party-ledger/")
        self.assertEqual(ledger.status_code, 200, ledger.content)
        self.assertEqual(len(ledger.data), 1)
        self.assertEqual(Decimal(ledger.data[0]["payable_due"]), Decimal("250.00"))
        self.assertEqual(Decimal(ledger.data[0]["receivable_due"]), Decimal("0.00"))

        detail = self.client.get(f"/api/party-ledger/{party['id']}/")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(Decimal(detail.data["payable_due"]), Decimal("250.00"))
        types = [row["type"] for row in detail.data["entries"]]
        self.assertIn("purchase", types)
        self.assertIn("pay", types)

    def test_cannot_overpay_receivable(self):
        party = self.party(party_type="customer")
        product = self.product()
        self.confirm_sale(party["id"], product["id"], quantity="1", rate="50.00")
        bad = self.client.post(
            "/api/receivables/payments/",
            {
                "party_id": party["id"],
                "amount": "60.00",
                "date": "2026-01-20",
                "method": "cash",
                "remarks": "",
            },
            format="json",
        )
        self.assertEqual(bad.status_code, 400, bad.content)
