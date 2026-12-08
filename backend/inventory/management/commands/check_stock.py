from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from inventory.models import InventoryMovement
from inventory.services import qty
from products.models import Product


class Command(BaseCommand):
    help = "Compare each product quantity with its inventory ledger."

    def handle(self, *args, **options):
        mismatches = []
        products = Product.objects.all().order_by("id")
        for product in products:
            running = Decimal("0")
            for movement in product.movements.order_by("occurred_at", "id"):
                if movement.direction == InventoryMovement.IN:
                    running = qty(running + movement.quantity)
                elif movement.direction == InventoryMovement.OUT:
                    running = qty(running - movement.quantity)
                else:
                    mismatches.append(f"{product.sku}: movement {movement.id} has an unknown direction.")
                    continue
                if qty(movement.balance_after) != running:
                    mismatches.append(
                        f"{product.sku}: movement {movement.id} says balance {movement.balance_after}, ledger walk is {running}."
                    )
            if qty(product.quantity_on_hand) != running:
                mismatches.append(
                    f"{product.sku}: quantity on hand is {product.quantity_on_hand}, ledger total is {running}."
                )
        if mismatches:
            for line in mismatches:
                self.stdout.write(self.style.ERROR(line))
            raise CommandError(f"{len(mismatches)} mismatch(es) in {products.count()} product(s).")
        self.stdout.write(self.style.SUCCESS(f"Checked {products.count()} product(s). Ledger matches quantity on hand."))
