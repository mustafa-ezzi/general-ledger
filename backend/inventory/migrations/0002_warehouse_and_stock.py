from decimal import Decimal

from django.db import migrations, models
import django.db.models.deletion
import django.db.models.functions.text


def seed_warehouses(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    WarehouseStock = apps.get_model("inventory", "WarehouseStock")
    InventoryMovement = apps.get_model("inventory", "InventoryMovement")
    Product = apps.get_model("products", "Product")

    warehouse, _ = Warehouse.objects.get_or_create(
        name="Main",
        defaults={"is_active": True, "is_default": True},
    )
    if not warehouse.is_default:
        warehouse.is_default = True
        warehouse.is_active = True
        warehouse.save(update_fields=["is_default", "is_active"])

    InventoryMovement.objects.filter(warehouse__isnull=True).update(warehouse=warehouse)

    for product in Product.objects.all():
        WarehouseStock.objects.update_or_create(
            warehouse=warehouse,
            product=product,
            defaults={"quantity": product.quantity_on_hand or Decimal("0")},
        )


def unseed_warehouses(apps, schema_editor):
    WarehouseStock = apps.get_model("inventory", "WarehouseStock")
    WarehouseStock.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0001_initial"),
        ("products", "0003_product_brand_size_image"),
    ]

    operations = [
        migrations.CreateModel(
            name="Warehouse",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("is_active", models.BooleanField(default=True)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.AddConstraint(
            model_name="warehouse",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("name"),
                name="warehouse_name_lower_uniq",
            ),
        ),
        migrations.CreateModel(
            name="WarehouseStock",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("quantity", models.DecimalField(decimal_places=3, default=0, max_digits=14)),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="warehouse_stocks",
                        to="products.product",
                    ),
                ),
                (
                    "warehouse",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="stocks",
                        to="inventory.warehouse",
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="warehousestock",
            constraint=models.UniqueConstraint(fields=("warehouse", "product"), name="warehouse_product_uniq"),
        ),
        migrations.AddConstraint(
            model_name="warehousestock",
            constraint=models.CheckConstraint(
                condition=models.Q(("quantity__gte", 0)),
                name="warehouse_stock_qty_gte_0",
            ),
        ),
        migrations.AddField(
            model_name="inventorymovement",
            name="warehouse",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="movements",
                to="inventory.warehouse",
            ),
        ),
        migrations.AddIndex(
            model_name="inventorymovement",
            index=models.Index(fields=["warehouse", "product", "occurred_at"], name="inventory_m_warehou_7f3c1a_idx"),
        ),
        migrations.RunPython(seed_warehouses, unseed_warehouses),
    ]
