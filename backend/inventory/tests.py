from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APITestCase

from inventory.services import money, qty
from products.models import Product


def assert_ledger_clean():
    call_command("check_stock")


class LedgerApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("keeper", password="secret")
        self.client.force_authenticate(self.user)

    def party(self, name="Habib Wholesale", party_type="supplier"):
        response = self.client.post(
            "/api/parties/",
            {"name": name, "party_type": party_type, "phone": "03001234567"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def product(self, **overrides):
        payload = {
            "name": "Basmati Rice",
            "unit": "kg",
            "sale_rate": "320.00",
            "purchase_rate": "280.00",
            "opening_quantity": "10",
        }
        payload.update(overrides)
        response = self.client.post("/api/products/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        return response.data

    def quantity(self, product_id):
        response = self.client.get(f"/api/products/{product_id}/")
        self.assertEqual(response.status_code, 200, response.content)
        return Decimal(response.data["quantity_on_hand"])

    def movements(self, product_id):
        response = self.client.get("/api/inventory/", {"product": product_id, "page_size": 200})
        self.assertEqual(response.status_code, 200, response.content)
        return list(reversed(response.data["results"]))

    def test_money_and_quantity_rounding(self):
        self.assertEqual(money("1.005"), Decimal("1.01"))
        self.assertEqual(money("1.004"), Decimal("1.00"))
        self.assertEqual(money(Decimal("2.82375")), Decimal("2.82"))
        self.assertEqual(qty("1.2505"), Decimal("1.251"))
        self.assertEqual(qty("1.2504"), Decimal("1.250"))

    def test_login_and_auth_required(self):
        self.client.force_authenticate(user=None)
        denied = self.client.get("/api/products/")
        self.assertEqual(denied.status_code, 401)
        bad = self.client.post("/api/auth/login/", {"username": "keeper", "password": "nope"}, format="json")
        self.assertEqual(bad.status_code, 400)
        good = self.client.post("/api/auth/login/", {"username": "keeper", "password": "secret"}, format="json")
        self.assertEqual(good.status_code, 200, good.content)
        self.assertTrue(good.data["token"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {good.data['token']}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "keeper")

    def test_opening_stock_and_rate_edit_does_not_change_quantity(self):
        product = self.product(opening_quantity="10")
        self.assertEqual(Decimal(product["quantity_on_hand"]), Decimal("10"))
        edited = self.client.patch(
            f"/api/products/{product['id']}/",
            {"sale_rate": "400.00", "purchase_rate": "300.00"},
            format="json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(Decimal(edited.data["quantity_on_hand"]), Decimal("10"))
        self.assertEqual(Decimal(edited.data["sale_rate"]), Decimal("400.00"))
        rows = self.movements(product["id"])
        self.assertEqual(rows[0]["source_type"], "opening")
        self.assertEqual(Decimal(rows[0]["balance_after"]), Decimal("10"))
        opening_again = self.client.patch(
            f"/api/products/{product['id']}/",
            {"opening_quantity": "99"},
            format="json",
        )
        self.assertEqual(opening_again.status_code, 400)
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        assert_ledger_clean()

    def test_code_is_generated_and_inactive_products_leave_the_picker(self):
        product = self.product()
        self.assertEqual(product["sku"], "PRD-0001")
        second = self.client.post(
            "/api/products/",
            {
                "name": "Other rice",
                "sku": "rice",
                "unit": "kg",
                "sale_rate": "1.00",
                "purchase_rate": "1.00",
                "opening_quantity": "1",
            },
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)
        self.assertEqual(second.data["sku"], "PRD-0002")
        renamed = self.client.patch(f"/api/products/{product['id']}/", {"sku": "CUSTOM"}, format="json")
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.data["sku"], "PRD-0001")
        patched = self.client.patch(f"/api/products/{product['id']}/", {"is_active": False}, format="json")
        self.assertEqual(patched.status_code, 200, patched.content)
        active = self.client.get("/api/products/", {"active": "1", "page_size": 100})
        self.assertFalse(any(row["id"] == product["id"] for row in active.data["results"]))
        everyone = self.client.get("/api/products/", {"page_size": 100})
        self.assertTrue(any(row["id"] == product["id"] for row in everyone.data["results"]))
        supplier = self.party()
        blocked = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, 400)
        assert_ledger_clean()

    def test_purchase_confirm_and_cancel(self):
        product = self.product(opening_quantity="10")
        supplier = self.party()
        created = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "notes": "First buy",
                "lines": [{"product_id": product["id"], "quantity": "5", "rate": "280.00"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.data["number"], "PUR-0001")
        self.assertEqual(created.data["status"], "draft")
        self.assertEqual(Decimal(created.data["total"]), Decimal("1400.00"))
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))

        confirmed = self.client.post(f"/api/purchases/{created.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(confirmed.data["status"], "confirmed")
        self.assertEqual(self.quantity(product["id"]), Decimal("15"))
        rows = self.movements(product["id"])
        self.assertEqual(rows[-1]["source_type"], "purchase")
        self.assertEqual(rows[-1]["direction"], "in")
        self.assertEqual(rows[-1]["invoice_number"], "PUR-0001")
        self.assertEqual(rows[-1]["invoice_kind"], "purchase")
        self.assertEqual(Decimal(rows[-1]["balance_after"]), Decimal("15"))

        edited = self.client.put(
            f"/api/purchases/{created.data['id']}/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "1.00"}],
            },
            format="json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(Decimal(edited.data["total"]), Decimal("1.00"))
        self.assertEqual(self.quantity(product["id"]), Decimal("11"))

        cancelled = self.client.post(f"/api/purchases/{created.data['id']}/cancel/")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(cancelled.data["status"], "cancelled")
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        rows = self.movements(product["id"])
        self.assertEqual(rows[-1]["source_type"], "reversal")
        self.assertEqual(rows[-1]["direction"], "out")
        self.assertEqual(Decimal(rows[-1]["balance_after"]), Decimal("10"))
        removed = self.client.delete(f"/api/purchases/{created.data['id']}/")
        self.assertEqual(removed.status_code, 204, removed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        self.assertEqual(self.client.get(f"/api/purchases/{created.data['id']}/").status_code, 404)
        assert_ledger_clean()

    def test_draft_can_be_deleted_without_touching_stock(self):
        product = self.product(opening_quantity="10")
        supplier = self.party()
        created = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "50", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        deleted = self.client.delete(f"/api/purchases/{created.data['id']}/")
        self.assertEqual(deleted.status_code, 204)
        missing = self.client.get(f"/api/purchases/{created.data['id']}/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        assert_ledger_clean()

    def test_sale_confirm_cancel_and_oversell(self):
        product = self.product(opening_quantity="15", sku="TEA", name="Tea", unit="pcs")
        customer = self.party(name="Noor General Store", party_type="customer")
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "4"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.content)
        self.assertEqual(sale.data["number"], "SAL-0001")
        self.assertEqual(Decimal(sale.data["lines"][0]["rate"]), Decimal("320.00"))
        self.assertEqual(Decimal(sale.data["total"]), Decimal("1280.00"))
        confirmed = self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("11"))

        over = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "100", "rate": "320.00"}],
            },
            format="json",
        )
        self.assertEqual(over.status_code, 201, over.content)
        rejected = self.client.post(f"/api/sales/{over.data['id']}/confirm/")
        self.assertEqual(rejected.status_code, 400, rejected.content)
        self.assertIn("shortages", rejected.data)
        self.assertEqual(rejected.data["shortages"][0]["name"], "Tea")
        self.assertEqual(self.quantity(product["id"]), Decimal("11"))
        self.assertEqual(self.client.get(f"/api/sales/{over.data['id']}/").data["status"], "draft")

        cancelled = self.client.post(f"/api/sales/{sale.data['id']}/cancel/")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("15"))
        rows = self.movements(product["id"])
        self.assertEqual(rows[-1]["source_type"], "reversal")
        self.assertEqual(rows[-1]["direction"], "in")
        self.assertEqual(rows[-1]["invoice_kind"], "sale")
        assert_ledger_clean()

    def test_two_lines_of_the_same_product(self):
        product = self.product(opening_quantity="0", sku="BOX")
        supplier = self.party()
        created = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [
                    {"product_id": product["id"], "quantity": "2", "rate": "10.00"},
                    {"product_id": product["id"], "quantity": "3", "rate": "10.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(Decimal(created.data["total"]), Decimal("50.00"))
        confirmed = self.client.post(f"/api/purchases/{created.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("5"))
        balances = [Decimal(row["balance_after"]) for row in self.movements(product["id"])]
        self.assertEqual(balances, [Decimal("0"), Decimal("2"), Decimal("5")])
        assert_ledger_clean()

    def test_decimal_quantity_and_money_rounding_on_the_line(self):
        product = self.product(opening_quantity="0", sku="KG", unit="kg")
        supplier = self.party()
        created = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1.255", "rate": "2.25"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(Decimal(created.data["lines"][0]["quantity"]), Decimal("1.255"))
        self.assertEqual(Decimal(created.data["lines"][0]["amount"]), Decimal("2.82"))
        odd = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1.005", "rate": "1.00"}],
            },
            format="json",
        )
        self.assertEqual(odd.status_code, 201, odd.content)
        self.assertEqual(Decimal(odd.data["lines"][0]["amount"]), Decimal("1.01"))
        self.client.post(f"/api/purchases/{created.data['id']}/confirm/")
        self.client.post(f"/api/purchases/{odd.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("2.260"))
        assert_ledger_clean()

    def test_confirmed_purchase_edit_keeps_stock_and_cost(self):
        from django.utils import timezone

        product = self.product(opening_quantity="10", purchase_rate="10.00", sale_rate="20.00")
        supplier = self.party()
        customer = self.party(name="Noor", party_type="customer")
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": timezone.localdate().isoformat(),
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "5", "rate": "10.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        sale = self.client.post(
            "/api/sales/",
            {
                "date": timezone.localdate().isoformat(),
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "12", "rate": "20.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        blocked = self.client.put(
            f"/api/purchases/{purchase.data['id']}/",
            {
                "date": timezone.localdate().isoformat(),
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        edited = self.client.put(
            f"/api/purchases/{purchase.data['id']}/",
            {
                "date": timezone.localdate().isoformat(),
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "5", "rate": "20.00"}],
            },
            format="json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(Decimal(edited.data["total"]), Decimal("100.00"))
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(Decimal(dashboard.data["periods"]["all"]["profit"]), Decimal("80.00"))
        sale_edit = self.client.put(
            f"/api/sales/{sale.data['id']}/",
            {
                "date": timezone.localdate().isoformat(),
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "10", "rate": "20.00"}],
            },
            format="json",
        )
        self.assertEqual(sale_edit.status_code, 200, sale_edit.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("5"))
        self.assertEqual(Decimal(sale_edit.data["total"]), Decimal("200.00"))
        assert_ledger_clean()

    def test_deleting_an_edited_purchase_removes_only_the_current_quantity(self):
        product = self.product(opening_quantity="0")
        supplier = self.party()
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "22", "rate": "10.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("22"))
        edited = self.client.put(
            f"/api/purchases/{purchase.data['id']}/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "20", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("20"))
        deleted = self.client.delete(f"/api/purchases/{purchase.data['id']}/")
        self.assertEqual(deleted.status_code, 204, deleted.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("0"))
        self.assertEqual(self.client.get(f"/api/purchases/{purchase.data['id']}/").status_code, 404)
        assert_ledger_clean()

    def test_cannot_delete_a_purchase_when_its_current_quantity_was_sold(self):
        product = self.product(opening_quantity="0")
        supplier = self.party()
        customer = self.party(name="Noor", party_type="customer")
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "22", "rate": "10.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        self.client.put(
            f"/api/purchases/{purchase.data['id']}/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "20", "rate": "10.00"}],
            },
            format="json",
        )
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "20", "rate": "15.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("0"))
        blocked = self.client.delete(f"/api/purchases/{purchase.data['id']}/")
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("0"))
        self.assertEqual(self.client.get(f"/api/purchases/{purchase.data['id']}/").status_code, 200)
        assert_ledger_clean()

    def test_deleting_an_edited_sale_returns_the_current_quantity(self):
        product = self.product(opening_quantity="30")
        customer = self.party(name="Noor", party_type="customer")
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "22", "rate": "15.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("8"))
        edited = self.client.put(
            f"/api/sales/{sale.data['id']}/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "20", "rate": "15.00"}],
            },
            format="json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("10"))
        deleted = self.client.delete(f"/api/sales/{sale.data['id']}/")
        self.assertEqual(deleted.status_code, 204, deleted.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("30"))
        self.assertEqual(self.client.get(f"/api/sales/{sale.data['id']}/").status_code, 404)
        assert_ledger_clean()

    def test_cannot_cancel_purchase_when_the_stock_was_sold(self):
        product = self.product(opening_quantity="10")
        supplier = self.party()
        customer = self.party(name="Noor", party_type="customer")
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "5", "rate": "10.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("15"))
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "12", "rate": "12.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        rejected = self.client.post(f"/api/purchases/{purchase.data['id']}/cancel/")
        self.assertEqual(rejected.status_code, 400, rejected.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        self.assertEqual(self.client.get(f"/api/purchases/{purchase.data['id']}/").data["status"], "confirmed")
        assert_ledger_clean()

    def test_old_invoice_keeps_its_rate_and_name(self):
        product = self.product(name="Rice", opening_quantity="10")
        customer = self.party(name="Noor", party_type="customer")
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "320.00"}],
            },
            format="json",
        )
        self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        renamed = self.client.patch(
            f"/api/products/{product['id']}/",
            {"name": "Renamed Rice", "sale_rate": "999.00"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        detail = self.client.get(f"/api/sales/{sale.data['id']}/")
        self.assertEqual(detail.data["lines"][0]["product_name"], "Rice")
        self.assertEqual(Decimal(detail.data["lines"][0]["rate"]), Decimal("320.00"))
        self.assertEqual(Decimal(detail.data["lines"][0]["amount"]), Decimal("320.00"))
        self.assertEqual(self.quantity(product["id"]), Decimal("9"))
        assert_ledger_clean()

    def test_party_role_is_enforced_and_used_parties_stay(self):
        product = self.product()
        customer = self.party(name="A customer", party_type="customer")
        supplier = self.party(name="A supplier", party_type="supplier")
        both = self.party(name="A both", party_type="both")
        purchase_with_customer = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(purchase_with_customer.status_code, 400)
        sale_with_supplier = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(sale_with_supplier.status_code, 400)
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": both["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(purchase.status_code, 201, purchase.content)
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": both["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "10.00"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.content)
        blocked = self.client.delete(f"/api/parties/{both['id']}/")
        self.assertEqual(blocked.status_code, 400)
        assert_ledger_clean()

    def test_second_invoice_numbers_increment(self):
        product = self.product()
        supplier = self.party()
        customer = self.party(name="Noor", party_type="customer")
        first = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "5.00"}],
            },
            format="json",
        )
        second = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-03",
                "party_id": supplier["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "5.00"}],
            },
            format="json",
        )
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-03",
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "8.00"}],
            },
            format="json",
        )
        self.assertEqual(first.data["number"], "PUR-0001")
        self.assertEqual(second.data["number"], "PUR-0002")
        self.assertEqual(sale.data["number"], "SAL-0001")

    def test_profit_is_sale_minus_purchase_cost(self):
        from django.utils import timezone

        product = self.product(opening_quantity="10")
        customer = self.party("Noor General Store", "customer")
        today = timezone.localdate().isoformat()
        created = self.client.post(
            "/api/sales/",
            {
                "date": today,
                "party_id": customer["id"],
                "lines": [{"product_id": product["id"], "quantity": "2", "rate": "320.00"}],
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        confirmed = self.client.post(f"/api/sales/{created.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(dashboard.status_code, 200, dashboard.content)
        for key in ("today", "week", "month", "all"):
            self.assertEqual(Decimal(dashboard.data["periods"][key]["sales"]), Decimal("640.00"))
            self.assertEqual(Decimal(dashboard.data["periods"][key]["cogs"]), Decimal("560.00"))
            self.assertEqual(Decimal(dashboard.data["periods"][key]["revenue"]), Decimal("640.00"))
            self.assertEqual(Decimal(dashboard.data["periods"][key]["profit"]), Decimal("80.00"))
        cancelled = self.client.post(f"/api/sales/{created.data['id']}/cancel/")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        after = self.client.get("/api/dashboard/")
        self.assertEqual(Decimal(after.data["periods"]["all"]["profit"]), Decimal("0.00"))

    def test_sales_tax_and_service_lines_keep_stock_on_products_only(self):
        from django.utils import timezone

        product = self.product(opening_quantity="10", sale_rate="1000.00", purchase_rate="400.00")
        customer = self.party(name="Noor", party_type="customer")
        supplier = self.party()
        today = timezone.localdate().isoformat()
        sale = self.client.post(
            "/api/sales/",
            {
                "date": today,
                "party_id": customer["id"],
                "lines": [
                    {
                        "line_type": "product",
                        "product_id": product["id"],
                        "quantity": "1",
                        "rate": "1000.00",
                        "tax_percent": "10",
                    },
                    {"line_type": "service", "name": "Petrol", "quantity": "1", "rate": "100.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.content)
        self.assertEqual(Decimal(sale.data["lines"][0]["amount"]), Decimal("1100.00"))
        self.assertEqual(Decimal(sale.data["lines"][0]["tax_percent"]), Decimal("10.00"))
        self.assertEqual(sale.data["lines"][1]["product_name"], "Petrol")
        self.assertEqual(Decimal(sale.data["total"]), Decimal("1200.00"))
        confirmed = self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("9"))
        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(Decimal(dashboard.data["periods"]["all"]["sales"]), Decimal("1200.00"))
        self.assertEqual(Decimal(dashboard.data["periods"]["all"]["profit"]), Decimal("700.00"))
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": today,
                "party_id": supplier["id"],
                "lines": [{"line_type": "service", "name": "Freight", "quantity": "1", "rate": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(purchase.status_code, 201, purchase.content)
        confirmed_purchase = self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        self.assertEqual(confirmed_purchase.status_code, 200, confirmed_purchase.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("9"))
        assert_ledger_clean()

    def test_discount_percent_and_amount_stay_in_step(self):
        from django.utils import timezone

        product = self.product(opening_quantity="5", sale_rate="100.00", purchase_rate="40.00")
        customer = self.party(name="Noor", party_type="customer")
        supplier = self.party()
        today = timezone.localdate().isoformat()
        by_percent = self.client.post(
            "/api/sales/",
            {
                "date": today,
                "party_id": customer["id"],
                "discount_percent": "10",
                "discount_by": "percent",
                "lines": [
                    {
                        "product_id": product["id"],
                        "quantity": "1",
                        "rate": "100.00",
                        "tax_percent": "10",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(by_percent.status_code, 201, by_percent.content)
        self.assertEqual(Decimal(by_percent.data["lines"][0]["rate"]), Decimal("100.00"))
        self.assertEqual(Decimal(by_percent.data["lines"][0]["amount"]), Decimal("110.00"))
        self.assertEqual(Decimal(by_percent.data["subtotal"]), Decimal("110.00"))
        self.assertEqual(Decimal(by_percent.data["discount_percent"]), Decimal("10.00"))
        self.assertEqual(Decimal(by_percent.data["discount_amount"]), Decimal("11.00"))
        self.assertEqual(Decimal(by_percent.data["total"]), Decimal("99.00"))
        confirmed = self.client.post(f"/api/sales/{by_percent.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("4"))
        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(Decimal(dashboard.data["periods"]["all"]["sales"]), Decimal("99.00"))
        self.assertEqual(Decimal(dashboard.data["periods"]["all"]["profit"]), Decimal("50.00"))

        by_amount = self.client.post(
            "/api/purchases/",
            {
                "date": today,
                "party_id": supplier["id"],
                "discount_amount": "10",
                "discount_by": "amount",
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(by_amount.status_code, 201, by_amount.content)
        self.assertEqual(Decimal(by_amount.data["discount_percent"]), Decimal("10.00"))
        self.assertEqual(Decimal(by_amount.data["discount_amount"]), Decimal("10.00"))
        self.assertEqual(Decimal(by_amount.data["total"]), Decimal("90.00"))
        too_much = self.client.post(
            "/api/purchases/",
            {
                "date": today,
                "party_id": supplier["id"],
                "discount_amount": "150",
                "discount_by": "amount",
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(too_much.status_code, 400, too_much.content)
        assert_ledger_clean()

    def test_purchase_unit_converts_into_sale_stock(self):
        from inventory.services import get_default_warehouse

        warehouse = get_default_warehouse()
        product = self.product(
            name="Flour",
            unit="pcs",
            purchase_unit="kg",
            units_per_purchase="10",
            opening_quantity="0",
            sale_rate="50.00",
            purchase_rate="400.00",
        )
        supplier = self.party()
        customer = self.party(name="Buyer", party_type="customer")
        purchase = self.client.post(
            "/api/purchases/",
            {
                "date": "2026-12-11",
                "party_id": supplier["id"],
                "warehouse_id": warehouse.id,
                "lines": [{"product_id": product["id"], "quantity": "4", "rate": "400.00"}],
            },
            format="json",
        )
        self.assertEqual(purchase.status_code, 201, purchase.content)
        self.assertEqual(purchase.data["lines"][0]["unit"], "kg")
        self.assertEqual(Decimal(purchase.data["lines"][0]["quantity"]), Decimal("4.000"))
        self.assertEqual(Decimal(purchase.data["lines"][0]["stock_quantity"]), Decimal("40.000"))
        self.assertEqual(Decimal(purchase.data["total"]), Decimal("1600.00"))
        confirmed = self.client.post(f"/api/purchases/{purchase.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("40"))
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-11",
                "party_id": customer["id"],
                "warehouse_id": warehouse.id,
                "lines": [{"product_id": product["id"], "quantity": "15", "rate": "50.00"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.content)
        sold = self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(sold.status_code, 200, sold.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("25"))
        detail = self.client.get(f"/api/products/{product['id']}/")
        self.assertEqual(Decimal(detail.data["purchase_quantity_on_hand"]), Decimal("2.500"))
        assert_ledger_clean()

    def test_warehouse_stock_is_separate_for_sales(self):
        from inventory.services import create_warehouse, get_default_warehouse

        main = get_default_warehouse()
        other = create_warehouse(name="Store B")
        product = self.product(opening_quantity="5", warehouse_id=main.id)
        customer = self.party(name="Noor", party_type="customer")
        sale = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-08",
                "party_id": customer["id"],
                "warehouse_id": other.id,
                "lines": [{"product_id": product["id"], "quantity": "1", "rate": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(sale.status_code, 201, sale.content)
        blocked = self.client.post(f"/api/sales/{sale.data['id']}/confirm/")
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("5"))
        ok = self.client.post(
            "/api/sales/",
            {
                "date": "2026-12-08",
                "party_id": customer["id"],
                "warehouse_id": main.id,
                "lines": [{"product_id": product["id"], "quantity": "2", "rate": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(ok.status_code, 201, ok.content)
        confirmed = self.client.post(f"/api/sales/{ok.data['id']}/confirm/")
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        self.assertEqual(self.quantity(product["id"]), Decimal("3"))
        stocked = self.client.get("/api/products/", {"warehouse": main.id, "page_size": 100})
        row = next(item for item in stocked.data["results"] if item["id"] == product["id"])
        self.assertEqual(Decimal(row["warehouse_quantity"]), Decimal("3"))
        assert_ledger_clean()

    def test_dashboard_and_check_stock_command(self):
        product = self.product(opening_quantity="0")
        dashboard = self.client.get("/api/dashboard/")
        self.assertEqual(dashboard.status_code, 200, dashboard.content)
        self.assertEqual(dashboard.data["low_stock"], 1)
        self.assertEqual(set(dashboard.data["periods"]), {"today", "week", "month", "all"})
        self.assertEqual(Decimal(dashboard.data["periods"]["today"]["profit"]), Decimal("0.00"))
        self.assertEqual(dashboard.data["active_products"], 1)
        self.assertEqual(len(dashboard.data["trend"]), 14)
        self.assertIn("sales", dashboard.data["trend"][0])
        self.assertIn("stock_bars", dashboard.data)
        self.assertIn("stock_value", dashboard.data)
        assert_ledger_clean()
        Product.objects.filter(pk=product["id"]).update(quantity_on_hand=Decimal("999"))
        with self.assertRaises(CommandError):
            call_command("check_stock")
