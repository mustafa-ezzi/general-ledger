from django.db import migrations


def zero_service_stock(apps, schema_editor):
    SalesLine = apps.get_model("sales", "SalesLine")
    SalesLine.objects.filter(line_type="service").update(stock_quantity=0)


class Migration(migrations.Migration):
    dependencies = [
        ("sales", "0006_backfill_stock_quantity"),
    ]

    operations = [
        migrations.RunPython(zero_service_stock, migrations.RunPython.noop),
    ]
