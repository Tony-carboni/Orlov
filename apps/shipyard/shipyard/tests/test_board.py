from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase

from ..models import (
    BuildSnapshot, Facility, MarketLocation, MaterialType, MemberBlueprintPrice, PriceSnapshot, Ship, ShipConfig,
    ShipMarketStats,
)
from .. import constants
from ..services import board, pricing


class BoardTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("tony", password="x")
        # Alliance Auth lets only users with a main character into app pages
        from allianceauth.tests.auth_utils import AuthUtils
        AuthUtils.add_main_character_2(self.user, "Tony Main", 9001, corp_id=9002, corp_name="Corp", alliance_id=None, alliance_name="")
        self.fac = Facility.objects.create(name="Raitaru", structure_type_id=35825, structure_name="Raitaru",
                                           system_id=30001387, system_name="Isikano", rig_type_ids=[43732], is_default=True)
        self.market = MarketLocation.objects.create(name="Jita", station_id=60003760, is_default=True)
        self.ship = Ship.objects.create(type_id=17740, name="Vindicator", group_id=27, hull_size="Battleship",
                                        category="Pirate", faction_id=500020, blueprint_type_id=17741)
        ShipConfig.objects.create(ship=self.ship, bpc_price_isk=23_000_000)
        MaterialType.objects.create(type_id=34, name="Tritanium", volume=0.01)
        BuildSnapshot.objects.create(ship=self.ship, facility=self.fac, me=0,
                                     materials=[{"type_id": 34, "quantity": 1000}], job_cost=17_985_640, time_seconds=8323)
        PriceSnapshot.objects.create(type_id=34, location=self.market, sell_min=818_135.38, sell_volume=1e9)
        PriceSnapshot.objects.create(type_id=17740, location=self.market, sell_min=999_900_000, sell_volume=53)
        ShipMarketStats.objects.create(ship=self.ship, avg_daily_volume=7.57)

    def test_set_facility_from_the_dashboard(self):
        from django.contrib.auth.models import Permission
        from django.test import Client, override_settings
        from django.urls import reverse
        other = Facility.objects.create(name="Piekura public", structure_type_id=35825, structure_name="Raitaru",
                                        system_id=30001391, system_name="Piekura", rig_type_ids=[])
        self.user.user_permissions.add(Permission.objects.get(codename="basic_access", content_type__app_label="shipyard"))
        client = Client()
        client.force_login(self.user)
        # the front door may be switched on where the tests run; keep this test on auth's own host
        with override_settings(SHIPYARD_STANDALONE_HOST=""):
            response = client.post(reverse("shipyard:set_facility", args=[other.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(board.get_user_settings(self.user).facility, other)
        # GET is not allowed, an inactive facility is a 404
        with override_settings(SHIPYARD_STANDALONE_HOST=""):
            self.assertEqual(client.get(reverse("shipyard:set_facility", args=[other.pk])).status_code, 405)
            other.is_active = False
            other.save()
            self.assertEqual(client.post(reverse("shipyard:set_facility", args=[other.pk])).status_code, 404)

    def test_own_blueprint_price(self):
        from django.contrib.auth.models import Permission
        from django.test import Client, override_settings
        from django.urls import reverse
        s = board.get_user_settings(self.user)
        s.manual_sales_tax = 4.81
        s.manual_broker_fee = 0
        s.save()
        # the member typed 23 M for the Vindicator copy: it replaces "Price not known"
        MemberBlueprintPrice.objects.create(user=self.user, ship=self.ship, price_isk=23_000_000)
        rows = board.dashboard_rows(s)
        e = rows[0].econ
        self.assertEqual(e.bpc_source, "own")
        self.assertFalse(e.bpc_excluded)
        self.assertAlmostEqual(e.bpc_cost, 23_000_000.0)
        self.assertAlmostEqual(e.net_profit, 92_683_787.9, delta=10)
        self.assertEqual(rows[0].own_price, 23_000_000.0)
        # the detail page follows, unless the simulation types another price
        self.assertEqual(board.ship_detail(self.ship, s)["econ"].bpc_source, "own")
        self.assertEqual(board.ship_detail(self.ship, s, bpc=1)["econ"].bpc_cost, 1.0)
        # the right-click form: set, change, clear; only active ships
        self.user.user_permissions.add(Permission.objects.get(codename="basic_access", content_type__app_label="shipyard"))
        client = Client()
        client.force_login(self.user)
        with override_settings(SHIPYARD_STANDALONE_HOST=""):
            url = reverse("shipyard:set_bpc_price", args=[self.ship.type_id])
            self.assertEqual(client.post(url, {"price": "25,000,000"}).status_code, 302)
            self.assertEqual(float(MemberBlueprintPrice.objects.get(user=self.user, ship=self.ship).price_isk), 25_000_000.0)
            self.assertEqual(client.post(url, {"price": ""}).status_code, 302)
            self.assertFalse(MemberBlueprintPrice.objects.filter(user=self.user, ship=self.ship).exists())
            self.assertEqual(client.get(url).status_code, 405)
            self.assertEqual(client.post(reverse("shipyard:set_bpc_price", args=[999999]), {"price": "1"}).status_code, 404)
        self.assertEqual(board.dashboard_rows(s)[0].econ.bpc_source, "public")

    def test_contract_price_on_the_board(self):
        from ..models import ContractPrice
        from django.utils import timezone
        s = board.get_user_settings(self.user)
        s.manual_sales_tax = 4.81
        s.manual_broker_fee = 0
        s.save()
        ContractPrice.objects.create(ship=self.ship, price_per_run=16_200_000, lowest_per_run=15_000_000, runs_used=5,
                                     offers_used=4, contracts=6, runs_available=24, snapshot_at=timezone.now(),
                                     offers=[{"per_run": 15e6, "runs": 1, "me": 0, "te": 0}])
        # information only: the contract figure rides along but never enters the numbers
        rows = board.dashboard_rows(s)
        e = rows[0].econ
        self.assertEqual(e.bpc_source, "public")
        self.assertTrue(e.bpc_excluded)
        self.assertAlmostEqual(e.net_profit, 92_683_787.9 + 23_000_000, delta=10)
        self.assertEqual(rows[0].contract.contracts, 6)
        self.assertEqual(board.ship_detail(self.ship, s)["econ"].bpc_source, "public")
        self.assertEqual(board.ship_detail(self.ship, s)["contract"].contracts, 6)
        # the member's own price is what the numbers use; the contract figure stays visible
        MemberBlueprintPrice.objects.create(user=self.user, ship=self.ship, price_isk=23_000_000)
        rows = board.dashboard_rows(s)
        self.assertEqual(rows[0].econ.bpc_source, "own")
        self.assertAlmostEqual(rows[0].econ.net_profit, 92_683_787.9, delta=10)
        self.assertEqual(rows[0].contract.contracts, 6)

    def test_refresh_button(self):
        from django.contrib.auth.models import Permission
        from django.core.cache import cache
        from django.test import Client, override_settings
        from django.urls import reverse
        from .. import views
        cache.delete(views.REFRESH_COOLDOWN_KEY)
        perms = Permission.objects.filter(codename__in=("basic_access", "manage_shipyard"), content_type__app_label="shipyard")
        client = Client()
        client.force_login(self.user)
        url = reverse("shipyard:refresh_now")
        with override_settings(SHIPYARD_STANDALONE_HOST=""),              mock.patch("shipyard.tasks.refresh_prices_and_stats.delay") as p1,              mock.patch("shipyard.tasks.refresh_contract_prices.delay") as p2:
            # members without the manage permission cannot press it
            self.user.user_permissions.add(perms.get(codename="basic_access"))
            self.assertIn(client.post(url).status_code, (302, 403))
            self.assertEqual(p1.call_count, 0)
            self.user.user_permissions.add(perms.get(codename="manage_shipyard"))
            self.user = type(self.user).objects.get(pk=self.user.pk)  # permission cache
            client.force_login(self.user)
            self.assertEqual(client.post(url).status_code, 302)
            self.assertEqual((p1.call_count, p2.call_count), (1, 1))
            # second press inside the cooldown queues nothing
            self.assertEqual(client.post(url).status_code, 302)
            self.assertEqual((p1.call_count, p2.call_count), (1, 1))
            self.assertEqual(client.get(url).status_code, 405)
        cache.delete(views.REFRESH_COOLDOWN_KEY)

    def test_refresh_permission_alone(self):
        """0.37.0: `refresh_prices` presses both Refresh buttons without the manager rights (owner: Hamu)."""
        from django.contrib.auth.models import Permission
        from django.core.cache import cache
        from django.test import Client, override_settings
        from django.urls import reverse
        from .. import views
        cache.delete(views.REFRESH_COOLDOWN_KEY)
        perms = Permission.objects.filter(content_type__app_label="shipyard")
        client = Client()
        with override_settings(SHIPYARD_STANDALONE_HOST=""), \
                mock.patch("shipyard.tasks.refresh_prices_and_stats.delay") as p1, \
                mock.patch("shipyard.tasks.refresh_contract_prices.delay") as p2, \
                mock.patch("shipyard.tasks.refresh_bargain_prices.delay") as p3:
            self.user.user_permissions.add(perms.get(codename="reprocessing_access"))
            client.force_login(self.user)
            self.assertEqual(client.post(reverse("shipyard:refresh_now")).status_code, 403)
            self.assertEqual(client.post(reverse("shipyard:bargains_refresh")).status_code, 403)
            self.assertEqual((p1.call_count, p3.call_count), (0, 0))
            self.user.user_permissions.add(perms.get(codename="refresh_prices"))
            self.user = type(self.user).objects.get(pk=self.user.pk)  # permission cache
            client.force_login(self.user)
            self.assertEqual(client.post(reverse("shipyard:refresh_now"), {"next": "reprocessing"}).status_code, 302)
            self.assertEqual((p1.call_count, p2.call_count), (1, 1))
            self.assertEqual(client.post(reverse("shipyard:bargains_refresh")).status_code, 302)
            self.assertEqual(p3.call_count, 1)
            self.assertTrue(views._can_refresh(self.user))
            self.assertFalse(self.user.has_perm("shipyard.manage_shipyard"))
        cache.delete(views.REFRESH_COOLDOWN_KEY)

    def test_researched_defaults(self):
        self.assertEqual(Ship(category="Base").default_me_te, (10, 20))
        self.assertEqual(Ship(category="Fuel").default_me_te, (10, 20))
        self.assertEqual(Ship(category="Pirate").default_me_te, (0, 0))
        # a base hull reads its ME 10 snapshot, not an ME 0 one
        base = Ship.objects.create(type_id=621, name="Caracal", group_id=26, hull_size="Cruiser", category="Base", blueprint_type_id=688)
        BuildSnapshot.objects.create(ship=base, facility=self.fac, me=0, materials=[{"type_id": 34, "quantity": 1000}], job_cost=1, time_seconds=1)
        BuildSnapshot.objects.create(ship=base, facility=self.fac, me=10, materials=[{"type_id": 34, "quantity": 900}], job_cost=1, time_seconds=1)
        PriceSnapshot.objects.create(type_id=621, location=self.market, sell_min=10_000_000, sell_volume=1)
        s = board.get_user_settings(self.user)
        row = [r for r in board.dashboard_rows(s) if r.ship.name == "Caracal"][0]
        self.assertEqual(row.econ.materials[0].quantity, 900)
        d = board.ship_detail(base, s)
        self.assertEqual((d["me"], d["te"], d["source"]), (10, 20, "snapshot"))
        self.assertEqual(d["econ"].materials[0].quantity, 900)
        # the ship page says which ME the numbers are at (0.37.2: the caption used to read "ME 0" for every hull)
        from django.contrib.auth.models import Permission
        from django.test import Client, override_settings
        self.user.user_permissions.add(Permission.objects.get(codename="basic_access", content_type__app_label="shipyard"))
        client = Client()
        client.force_login(self.user)
        with override_settings(SHIPYARD_STANDALONE_HOST=""), mock.patch("shipyard.services.characters.ensure_fresh", return_value=None):
            response = client.get("/shipyard/ship/621/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("ME 10 / TE 20", html)
        self.assertIn("ME 10 · TE 20 ·", html)
        self.assertNotIn("ME 0", html)

    def test_fuel_block_rows_are_per_run(self):
        fuel = Ship.objects.create(type_id=4247, name="Helium Fuel Block", group_id=1136, hull_size="Fuel block",
                                   category="Fuel", blueprint_type_id=4313, units_per_run=40, volume=5)
        BuildSnapshot.objects.create(ship=fuel, facility=self.fac, me=10,
                                     materials=[{"type_id": 34, "quantity": 10}], job_cost=1000, time_seconds=600)
        PriceSnapshot.objects.create(type_id=4247, location=self.market, sell_min=20_000, sell_volume=1e6)
        s = board.get_user_settings(self.user)
        s.manual_sales_tax = 0
        s.manual_broker_fee = 0
        s.save()
        # the fuel tab sees only fuel, the ship dashboard never does
        fuel_rows = board.dashboard_rows(s, categories=["Fuel"])
        self.assertEqual([r.ship.name for r in fuel_rows], ["Helium Fuel Block"])
        self.assertEqual([r.ship.name for r in board.dashboard_rows(s, exclude=["Fuel"])], ["Vindicator"])
        e = fuel_rows[0].econ
        self.assertAlmostEqual(e.sell_price, 20_000 * 40)        # revenue per run of 40 blocks
        self.assertEqual(e.bpc_source, "free")                   # own BPO
        self.assertAlmostEqual(e.net_profit, 800_000 - 10 * 818_135.38 - 1000, delta=1)
        self.assertAlmostEqual(board.ship_detail(fuel, s)["econ"].sell_price, 800_000)

    def test_materials_rows_on_the_dashboard_make_against_buy(self):
        """0.46.0 (owner): construction components as things to build, type Materials, per run of 3, with making against buying."""
        from django.contrib.auth.models import Permission
        from django.test import Client, override_settings
        from ..services import business
        seal = Ship.objects.create(type_id=57478, name="Auto-Integrity Preservation Seal", group_id=334, hull_size="Component",
                                   category="Materials", blueprint_type_id=57515, units_per_run=3, volume=16)
        unit = Ship.objects.create(type_id=57486, name="Life Support Backup Unit", group_id=334, hull_size="Component",
                                   category="Materials", blueprint_type_id=57523, units_per_run=3, volume=45)
        self.assertEqual((seal.default_me_te, constants.bpc_policy("Materials", "Component", seal.name)), ((10, 20), "free"))
        for ship, tritanium in ((seal, 20), (unit, 60)):  # Tritanium is 818,135.38 in this fixture
            BuildSnapshot.objects.create(ship=ship, facility=self.fac, me=10, materials=[{"type_id": 34, "quantity": tritanium}], job_cost=100_000, time_seconds=1440)
            PriceSnapshot.objects.create(type_id=ship.type_id, location=self.market, sell_min=10_000_000, sell_volume=5_000)
        s = board.get_user_settings(self.user)
        s.manual_sales_tax = 0
        s.manual_broker_fee = 0
        s.save()
        rows = {r.ship.name: r.econ for r in board.dashboard_rows(s, exclude=["Fuel"])}
        e = rows["Auto-Integrity Preservation Seal"]
        self.assertEqual((e.sell_price, e.bpc_source, e.bpc_cost), (30_000_000, "free", 0))   # three units a run, the original costs nothing per run
        self.assertAlmostEqual(e.build_cost, 20 * 818_135.38 + 100_000, delta=1)
        self.assertAlmostEqual(e.build_saving, 30_000_000 - 20 * 818_135.38 - 100_000, delta=1)  # making three is cheaper than buying three
        self.assertLess(rows["Life Support Backup Unit"].build_saving, 0)                        # here buying is cheaper
        self.assertIsNone(pricing.ShipEconomics(sell_price=None).build_saving)
        self.assertNotIn(57478, business.catalog())  # Finance counts what it counted before
        # 0.46.1: the build figures are asked for a hundred runs and divided back, here and in the six-hourly refresh
        from .. import tasks
        answer = {"materials": {"34": {"quantity": 357.0}}, "total_job_cost": 600_000, "time_per_run": "PT13M52S"}
        with mock.patch.object(board.everef, "manufacturing_cost", return_value=answer) as cost:
            d = board.simulate_build(seal, self.fac, me=7, te=14)
        self.assertEqual((cost.call_args.kwargs["runs"], d["materials"], d["job_cost"]), (100, [{"type_id": 34, "quantity": 3.57}], 6_000.0))
        with mock.patch.object(tasks.everef, "manufacturing_cost", return_value=answer) as cost, mock.patch.object(tasks, "polite_pause"), \
                mock.patch.object(tasks, "refresh_entropic_builds"), mock.patch.object(tasks, "_ensure_material_names"):
            tasks.refresh_builds()
        self.assertEqual({c.args[0]: c.kwargs["runs"] for c in cost.call_args_list}, {57478: 100, 57486: 100, self.ship.type_id: 1})
        self.assertEqual(BuildSnapshot.objects.get(ship=seal, facility=self.fac, me=10).materials, [{"type_id": 34, "quantity": 3.57}])
        for ship, tritanium in ((seal, 20), (unit, 60)):  # back to the figures above for the page
            BuildSnapshot.objects.filter(ship=ship).update(materials=[{"type_id": 34, "quantity": tritanium}], job_cost=100_000)
        self.user.user_permissions.add(Permission.objects.get(codename="basic_access", content_type__app_label="shipyard"))
        client = Client()
        client.force_login(self.user)
        with override_settings(SHIPYARD_STANDALONE_HOST=""), mock.patch("shipyard.services.characters.ensure_fresh", return_value=None):
            html = client.get("/shipyard/").content.decode()
            detail = client.get("/shipyard/ship/57478/").content.decode()
        for text in ('shipyard-cat-materials">Materials</span>', "run of 3", "build saves 13.54 M", "buy saves 19.19 M", "own BPO",
                     'id="filter-cat-materials"', 'id="filter-hull-component"', "<strong>Materials:</strong>"):
            self.assertIn(text, html)
        self.assertIn("figures per blueprint run of 3 units", detail)
        self.assertIn("taken from a job of 100 runs", detail)

    def test_settings_defaults(self):
        s = board.get_user_settings(self.user)
        self.assertEqual(s.facility, self.fac)
        self.assertEqual(s.market, self.market)

    def test_dashboard_rows(self):
        s = board.get_user_settings(self.user)
        s.manual_sales_tax = 4.81
        s.manual_broker_fee = 0
        s.save()
        rows = board.dashboard_rows(s)
        self.assertEqual(len(rows), 1)
        e = rows[0].econ
        # a pirate hull: the corp cannot supply the copy, so the typed 23 M blueprint is
        # left out of the cost and the profit is marked as "without blueprint"
        self.assertAlmostEqual(e.net_profit, 92_683_787.9 + 23_000_000, delta=10)
        self.assertTrue(e.bpc_excluded)
        self.assertEqual(e.bpc_source, "public")
        self.assertTrue(e.complete)
        self.assertAlmostEqual(e.market_depth_days, 7.0, places=1)

    def test_detail_uses_snapshot_for_me0_and_live_for_sim(self):
        s = board.get_user_settings(self.user)
        d = board.ship_detail(self.ship, s)
        self.assertEqual(d["source"], "snapshot")
        fake = {"materials": [{"type_id": 34, "quantity": 900}], "estimated_item_value": 1, "job_cost": 17_000_000,
                "system_cost_isk": 0, "scc_surcharge": 0, "facility_tax_isk": 0, "time_seconds": 8000, "materials_volume": 9}
        with mock.patch.object(board.everef, "manufacturing_cost", return_value={}), \
             mock.patch.object(board.everef, "normalise_cost_block", return_value=fake):
            d = board.ship_detail(self.ship, s, me=10)
        self.assertEqual(d["source"], "live")
        self.assertEqual(d["econ"].materials[0].quantity, 900)
        # the stored snapshot is untouched
        self.assertEqual(BuildSnapshot.objects.get(ship=self.ship).materials[0]["quantity"], 1000)

    def test_detail_bpc_override(self):
        s = board.get_user_settings(self.user)
        # pirate hull: no blueprint source by policy
        d = board.ship_detail(self.ship, s)
        self.assertEqual(d["econ"].bpc_cost, 0.0)
        self.assertTrue(d["econ"].bpc_excluded)
        # a typed price is a real quote and overrides the policy in the simulation
        d = board.ship_detail(self.ship, s, bpc=23_000_000)
        self.assertEqual(d["econ"].bpc_cost, 23_000_000.0)
        self.assertFalse(d["econ"].bpc_excluded)
        d = board.ship_detail(self.ship, s, bpc=0)
        self.assertEqual(d["econ"].bpc_cost, 0.0)
        self.assertFalse(d["econ"].bpc_excluded)
