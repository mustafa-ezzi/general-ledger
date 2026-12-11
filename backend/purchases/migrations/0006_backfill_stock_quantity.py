from django.db import migrations
from django.db.models import F


def copy_quantity_to_stock(apps, schema_editor):
    PurchaseLine = apps.get_model("purchases", "PurchaseLine")
    PurchaseLine.objects.filter(stock_quantity=0, line_type="product").exclude(quantity=0).update(
        stock_quantity=F("quantity"),
        units_per_purchase=1,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("purchases", "0005_unit_conversion"),
    ]

    operations = [
        migrations.RunPython(copy_quantity_to_stock, migrations.RunPython.noop),
    ]
