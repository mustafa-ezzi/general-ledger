from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from inventory.services import (
    confirm_purchase,
    confirm_sale,
    create_product,
    create_purchase,
    create_sale,
    get_default_warehouse,
)
from parties.models import Party
from products.models import Product


class Command(BaseCommand):
    help = "Create a local admin user and, if the ledger is empty, a small demo shop."

    def handle(self, *args, **options):
        user, created = User.objects.get_or_create(
            username="admin",
            defaults={"first_name": "Admin", "is_staff": True, "is_superuser": True},
        )
        if created:
            user.set_password("admin123")
            user.is_staff = True
            user.is_superuser = True
            user.save()
            self.stdout.write(self.style.SUCCESS("Created local user admin / admin123"))
        else:
            self.stdout.write("Admin user already exists.")

        if Product.objects.exists():
            self.stdout.write("Demo data already present.")
            return

        with transaction.atomic():
            rice = create_product(
                name="Basmati Rice",
                unit="kg",
                sale_rate=Decimal("320.00"),
                purchase_rate=Decimal("280.00"),
                opening_quantity=Decimal("25"),
            )
            oil = create_product(
                name="Sunflower Oil",
                unit="ltr",
                sale_rate=Decimal("540.00"),
                purchase_rate=Decimal("490.00"),
                opening_quantity=Decimal("8"),
            )
            sugar = create_product(
                name="White Sugar",
                unit="kg",
                sale_rate=Decimal("180.00"),
                purchase_rate=Decimal("155.00"),
                opening_quantity=Decimal("40"),
            )
            tea = create_product(
                name="Tapal Tea",
                unit="pcs",
                sale_rate=Decimal("450.00"),
                purchase_rate=Decimal("390.00"),
                opening_quantity=Decimal("6"),
            )
            habib = Party.objects.create(
                name="Habib Wholesale",
                party_type=Party.SUPPLIER,
                phone="021-34981220",
                address="Bolton Market, Karachi",
            )
            noor = Party.objects.create(
                name="Noor General Store",
                party_type=Party.CUSTOMER,
                phone="0300-5550192",
                address="Saddar, Karachi",
            )
            Party.objects.create(
                name="City Mart",
                party_type=Party.BOTH,
                phone="021-35880011",
                address="Gulshan, Karachi",
            )
            today = timezone.localdate()
            warehouse = get_default_warehouse()
            purchase = create_purchase(
                party=habib,
                warehouse=warehouse,
                date=today,
                notes="Morning delivery.",
                lines=[
                    {"product_id": rice.id, "quantity": Decimal("10"), "rate": Decimal("280.00")},
                    {"product_id": oil.id, "quantity": Decimal("4"), "rate": Decimal("490.00")},
                ],
            )
            confirm_purchase(purchase.id)
            sale = create_sale(
                party=noor,
                warehouse=warehouse,
                date=today,
                notes="Counter sale.",
                lines=[
                    {"product_id": rice.id, "quantity": Decimal("2"), "rate": Decimal("320.00")},
                    {"product_id": tea.id, "quantity": Decimal("1")},
                ],
            )
            confirm_sale(sale.id)
            create_purchase(
                party=habib,
                warehouse=warehouse,
                date=today,
                notes="Waiting for the delivery note.",
                lines=[{"product_id": sugar.id, "quantity": Decimal("20"), "rate": Decimal("155.00")}],
            )

        self.stdout.write(self.style.SUCCESS("Demo ledger ready. Rice 33 kg, oil 12 ltr, sugar 40 kg, tea 5 pcs."))
