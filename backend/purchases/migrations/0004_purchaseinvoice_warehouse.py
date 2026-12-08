from django.db import migrations, models
import django.db.models.deletion


def assign_main(apps, schema_editor):
    Warehouse = apps.get_model("inventory", "Warehouse")
    PurchaseInvoice = apps.get_model("purchases", "PurchaseInvoice")
    warehouse = Warehouse.objects.filter(is_default=True).first() or Warehouse.objects.order_by("id").first()
    if warehouse:
        PurchaseInvoice.objects.filter(warehouse__isnull=True).update(warehouse=warehouse)


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0002_warehouse_and_stock"),
        ("purchases", "0003_purchaseinvoice_discount_amount_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="purchaseinvoice",
            name="warehouse",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="purchase_invoices",
                to="inventory.warehouse",
            ),
        ),
        migrations.RunPython(assign_main, migrations.RunPython.noop),
    ]
