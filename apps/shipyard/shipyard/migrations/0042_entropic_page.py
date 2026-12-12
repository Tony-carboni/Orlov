# Shipyard 0.45.0: the Entropic page (owner, 2026-12-12). Blueprint copy prices from public contracts for blueprints
# that belong to no ship, and the stored build figures of a module per facility and decryptor.

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shipyard", "0041_lpdonation_counted"),
    ]

    operations = [
        migrations.CreateModel(
            name="BlueprintContractPrice",
            fields=[
                ("blueprint_type_id", models.PositiveIntegerField(primary_key=True, serialize=False)),
                ("price_per_run", models.DecimalField(decimal_places=2, max_digits=15)),
                ("lowest_per_run", models.DecimalField(decimal_places=2, max_digits=15)),
                ("runs_used", models.PositiveIntegerField(default=0, help_text="Runs that went into the average")),
                ("offers_used", models.PositiveIntegerField(default=0, help_text="Contracts that went into the average")),
                ("contracts", models.PositiveIntegerField(default=0, help_text="Matching contracts in the snapshot")),
                ("runs_available", models.PositiveIntegerField(default=0, help_text="Runs on offer in all matching contracts")),
                ("offers", models.JSONField(blank=True, default=list, help_text="The cheapest contracts: price, runs, ME/TE, station")),
                ("snapshot_at", models.DateTimeField(help_text="EVE Ref scrape time of the snapshot")),
                ("fetched_at", models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                "verbose_name": "blueprint contract price",
            },
        ),
        migrations.CreateModel(
            name="ModuleBuild",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("product_type_id", models.PositiveIntegerField()),
                ("decryptor_type_id", models.PositiveIntegerField(default=0, help_text="0 = no decryptor, or a module that is not invented")),
                ("runs", models.PositiveIntegerField(default=1)),
                ("me", models.SmallIntegerField(default=0)),
                ("te", models.SmallIntegerField(default=0)),
                ("materials", models.JSONField(default=list, help_text="[{type_id, quantity}] for all the runs together")),
                ("job_cost", models.FloatField(default=0, help_text="Total job cost for all the runs, incl. SCC and facility tax")),
                ("time_seconds", models.PositiveIntegerField(default=0)),
                ("invention", models.JSONField(blank=True, default=dict, help_text="{probability (all skills V), runs_per_copy, materials [{type_id, quantity}] and job_cost per attempt}")),
                ("fetched_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("facility", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="module_builds", to="shipyard.facility")),
            ],
            options={
                "unique_together": {("facility", "product_type_id", "decryptor_type_id")},
            },
        ),
    ]
