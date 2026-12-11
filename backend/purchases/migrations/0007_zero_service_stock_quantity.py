from django.db import migrations


def zero_service_stock(apps, schema_editor):
    PurchaseLine = apps.get_model("purchases", "PurchaseLine")
    PurchaseLine.objects.filter(line_type="service").update(stock_quantity=0)


class Migration(migrations.Migration):
    dependencies = [
        ("purchases", "0006_backfill_stock_quantity"),
    ]

    operations = [
        migrations.RunPython(zero_service_stock, migrations.RunPython.noop),
    ]
