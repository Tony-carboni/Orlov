# Shipyard 0.43.0: a wallet count of the corporation's LP from the Finance page (owner, 2026-12-04).
# The difference against the books may be negative, so units loses its sign restriction; counted marks the row as a count.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shipyard", "0040_projects_access"),
    ]

    operations = [
        migrations.AlterField(
            model_name="lpdonation",
            name="units",
            field=models.IntegerField(help_text="Loyalty points received. On a wallet count: the difference against the books, negative when the wallet held fewer"),
        ),
        migrations.AlterField(
            model_name="lpdonation",
            name="donor",
            field=models.CharField(blank=True, help_text="Who gave them (on a wallet count: who counted), for the log", max_length=100),
        ),
        migrations.AddField(
            model_name="lpdonation",
            name="counted",
            field=models.BigIntegerField(blank=True, help_text="Leave empty for a donation. Set by Finance's Update LP in stock: the LP the corporation wallet showed at that moment", null=True),
        ),
    ]
