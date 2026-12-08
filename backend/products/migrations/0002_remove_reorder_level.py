from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="product",
            name="product_reorder_gte_0",
        ),
        migrations.RemoveField(
            model_name="product",
            name="reorder_level",
        ),
    ]
