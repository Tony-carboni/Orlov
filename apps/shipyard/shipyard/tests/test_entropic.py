"""The Entropic page (0.45.0): the three stages per size, make or buy, the decryptor table, the refresh hooks, the gate."""
import datetime as dt
from unittest import mock

from allianceauth.tests.auth_utils import AuthUtils
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from ..models import BlueprintContractPrice, Facility, MarketLocation, ModuleBuild, PriceSnapshot
from ..services import contracts, entropic, everef

T1, T1_BP, T2, T2_BP, VELES, VELES_BP = 47272, 47969, 47914, 47970, 47915, 52348
TRIT, ZPC, CI10, MORPHITE, DC_HEP, DC_LASER, PROCESS = 34, 48112, 47975, 11399, 20411, 20413, 34205


def _mats(**quantities):
    return [{"type_id": int(k.lstrip("t")), "quantity": v} for k, v in quantities.items()]


class EntropicData(TestCase):
    """Light size only, with round numbers: every figure below is worked out in the comments."""

    def setUp(self):
        self.fac = Facility.objects.create(name="Raitaru", structure_type_id=35825, structure_name="Raitaru", system_id=30001387, system_name="Isikano", is_default=True)
        self.market = MarketLocation.objects.create(name="Jita", station_id=60003760, is_default=True)
        now = timezone.now()
        for tid, sell, buy in ((TRIT, 5, 4), (ZPC, 40_000, 39_000), (CI10, 50_000, 49_000), (MORPHITE, 18_000, 17_000), (DC_HEP, 100_000, 90_000),
                               (DC_LASER, 110_000, 100_000), (PROCESS, 160_000, 150_000), (T1, 29_000_000, 18_000_000), (T2, 21_000_000, 18_500_000),
                               (VELES, 33_000_000, 32_000_000)):
            PriceSnapshot.objects.create(type_id=tid, location=self.market, sell_min=sell, buy_max=buy, fetched_at=now)
        for bp, per_run in ((T1_BP, 50_000), (T2_BP, 1_000_000), (VELES_BP, 16_000_000)):
            BlueprintContractPrice.objects.create(blueprint_type_id=bp, price_per_run=per_run, lowest_per_run=per_run, contracts=3, runs_available=30, snapshot_at=now)
        # T1: 10 runs; per gun 10 Tritanium (50) + 450 Zero-Point Condensate (18,000,000) + job 10,000 + one run of the copy 50,000 = 18,060,050
        ModuleBuild.objects.create(facility=self.fac, product_type_id=T1, runs=10, materials=_mats(t34=100, t48112=4_500), job_cost=100_000)
        # T2 without a decryptor: 10 runs at ME 2; per gun the T1 gun + 6 Morphite (108,000) + job 20,000
        # invention: 50 % at V, 10 runs, an attempt = 100,000 + 110,000 datacores + 1,000 job + 50,000 T1 copy run = 261,000, for 5 guns = 52,200 a gun
        ModuleBuild.objects.create(facility=self.fac, product_type_id=T2, decryptor_type_id=0, runs=10, me=2, te=4, materials=_mats(t47272=10, t11399=60), job_cost=200_000,
                                   invention={"probability": 0.5, "runs_per_copy": 10, "materials": _mats(t20411=1, t20413=1), "job_cost": 1_000})
        # T2 with Process: ME 5 saves Morphite (5.7 a gun = 102,600); 55 %, an attempt = 261,000 + 160,000 = 421,000 for 5.5 guns = 76,545.45 a gun
        ModuleBuild.objects.create(facility=self.fac, product_type_id=T2, decryptor_type_id=PROCESS, runs=10, me=5, te=10, materials=_mats(t47272=10, t11399=57), job_cost=200_000,
                                   invention={"probability": 0.55, "runs_per_copy": 10, "materials": _mats(t20411=1, t20413=1, t34205=1), "job_cost": 1_000})
        # Veles: 10 runs; per gun the T2 gun + 8 Crystalline Isogen-10 (400,000) + no job cost + one run of the copy 16,000,000
        ModuleBuild.objects.create(facility=self.fac, product_type_id=VELES, runs=10, materials=_mats(t47914=10, t47975=80), job_cost=0)

    def light(self, skills=None):
        return entropic.page(self.fac, self.market, None, skills)["sizes"][0]


class EntropicPageTests(EntropicData):
    def test_three_stages_each_made_from_the_cheaper_stage_before(self):
        size = self.light()
        t1, t2, veles = size["stages"]
        self.assertEqual((size["label"], size["has_veles"]), ("Light", True))
        self.assertAlmostEqual(t1["total"], 18_060_050)
        self.assertEqual([(line["name"], line["quantity"]) for line in t1["lines"]], [("Zero-Point Condensate", 450.0), ("Tritanium", 10.0)])
        self.assertEqual((t1["verdict"]["kind"], round(t1["verdict"]["diff"])), ("build", 10_939_950))  # 29 M to buy
        # T2 takes the T1 gun it can make for 18.06 M, not the 29 M one on the market
        self.assertEqual((t2["input"]["use"], t2["input"]["built"], t2["input"]["bought"]), ("built", t1["total"], 29_000_000))
        self.assertAlmostEqual(t2["total"], 18_060_050 + 108_000 + 20_000 + 52_200)
        self.assertEqual((t2["blueprint"]["label"], t2["verdict"]["kind"]), ("Invention, no decryptor", "build"))
        self.assertAlmostEqual(t2["invention"]["t1_copy"], 10_000)  # 50,000 a run over 5 guns
        # Veles: the T2 gun it can make, 8 Crystalline Isogen-10 and a 16 M copy: dearer than the 33 M on the market
        self.assertAlmostEqual(veles["total"], t2["total"] + 400_000 + 16_000_000)
        self.assertEqual((veles["input"]["use"], veles["verdict"]["kind"], round(veles["verdict"]["diff"])), ("built", "buy", 1_640_250))
        self.assertAlmostEqual(veles["profit"], 33_000_000 - veles["total"])  # no rates given: no tax

    def test_the_decryptor_table_marks_the_cheapest_per_gun(self):
        rows = {r["name"]: r for r in self.light()["rows"]}
        self.assertEqual(list(rows), ["No decryptor", "Process", "Copy bought on a contract"])
        plain, process, bought = rows["No decryptor"], rows["Process"], rows["Copy bought on a contract"]
        self.assertEqual((plain["probability"], plain["units"], plain["attempt"], plain["invention"]), (50.0, 5.0, 261_000.0, 52_200.0))
        self.assertAlmostEqual(process["units"], 5.5)
        self.assertAlmostEqual(process["invention"], 421_000 / 5.5)
        self.assertAlmostEqual(process["build"], 18_060_050 + 102_600 + 20_000)  # ME 5 saves Morphite
        self.assertAlmostEqual(process["vs_plain"], 421_000 / 5.5 - 52_200 - 5_400)
        self.assertAlmostEqual(bought["total"], 1_000_000 + plain["build"])
        self.assertEqual([r["best"] for r in (plain, process, bought)], [True, False, False])
        # a cheaper decryptor turns the table: Process at 20,000 is worth its Morphite saving
        PriceSnapshot.objects.filter(type_id=PROCESS).update(sell_min=20_000)
        rows = {r["name"]: r for r in self.light()["rows"]}
        self.assertEqual([rows[n]["best"] for n in ("No decryptor", "Process")], [False, True])
        self.assertEqual(self.light()["stages"][1]["blueprint"]["label"], "Invention, Process decryptor")

    def test_a_cheap_gun_on_the_market_is_bought_not_made(self):
        PriceSnapshot.objects.filter(type_id=T1).update(sell_min=10_000_000)
        t1, t2, _ = self.light()["stages"]
        self.assertEqual((t1["verdict"]["kind"], t2["input"]["use"], t2["input"]["price"]), ("buy", "bought", 10_000_000))
        self.assertAlmostEqual(t2["total"], 10_000_000 + 108_000 + 20_000 + 52_200)

    def test_your_own_skills_change_the_chance(self):
        self.assertAlmostEqual(entropic.skill_factor(), 1 + 10 / 30 + 5 / 40)
        row = self.light({"physics": 4, "laser": 4, "encryption": 4})["rows"][0]
        self.assertAlmostEqual(row["probability"], 50.0 * (1 + 8 / 30 + 4 / 40) / (1 + 10 / 30 + 5 / 40))
        self.assertGreater(row["invention"], 52_200)

    def test_a_blueprint_nobody_offers_is_left_out_and_marked(self):
        BlueprintContractPrice.objects.filter(blueprint_type_id=VELES_BP).update(snapshot_at=timezone.now() - dt.timedelta(days=5))  # stale counts as gone
        BlueprintContractPrice.objects.filter(blueprint_type_id=T1_BP).delete()
        t1, t2, veles = self.light()["stages"]
        self.assertEqual((t1["blueprint"]["known"], veles["blueprint"]["known"], t2["invention"]["t1_copy_known"]), (False, False, False))
        self.assertAlmostEqual(t1["total"], 18_010_050)
        self.assertAlmostEqual(veles["total"], t2["total"] + 400_000)

    def test_a_material_without_a_price_gives_no_total(self):
        PriceSnapshot.objects.filter(type_id=ZPC).delete()
        t1, t2, _ = self.light()["stages"]
        self.assertIsNone(t1["total"])
        self.assertIsNone(t1["verdict"])
        self.assertEqual((t2["input"]["use"], t2["input"]["built"]), ("bought", None))  # only the market price is left

    def test_sizes_without_data_and_the_ultratidal_without_veles(self):
        sizes = entropic.page(self.fac, self.market)["sizes"]
        self.assertEqual([s["label"] for s in sizes], ["Light", "Heavy", "Supratidal", "Ultratidal"])
        self.assertEqual((sizes[1]["stages"], sizes[1]["rows"]), ([None, None, None], []))
        self.assertFalse(sizes[3]["has_veles"])
        self.assertFalse(entropic.page(None, self.market)["ready"])

    def test_what_the_page_prices(self):
        self.assertEqual(entropic.blueprint_type_ids(), {47969, 47970, 52348, 47971, 47972, 52349, 47973, 47974, 52350, 53030, 92654})
        ids = entropic.type_ids()
        self.assertTrue({T1, T2, VELES, 52915, 92514, ZPC, CI10, DC_HEP, PROCESS, 34206, TRIT} <= ids)
        self.assertFalse(ids & entropic.blueprint_type_ids())


@override_settings(SHIPYARD_STANDALONE_HOST="")
class EntropicViewTests(EntropicData):
    def _client(self, name, codename, character_id):
        user = get_user_model().objects.create_user(name, password="x")
        AuthUtils.add_main_character_2(user, name.title(), character_id, corp_id=98843356, corp_name="OARMI", alliance_id=None, alliance_name="")
        user.user_permissions.add(Permission.objects.get(codename=codename, content_type__app_label="shipyard"))
        client = Client()
        client.force_login(get_user_model().objects.get(pk=user.pk))
        return client

    def test_the_page_for_full_access_only(self):
        self.assertIn(self._client("officer", "projects_access", 7001).get(reverse("shipyard:entropic")).status_code, (302, 403))  # sent to their own tab, or refused
        client = self._client("builder", "basic_access", 7002)
        r = client.get(reverse("shipyard:entropic"))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        for text in ("Entropic disintegrators", "Light Entropic Disintegrator I", "Veles Light Entropic Disintegrator", "Cheapest per gun",
                     "Make it:", "Buy it:", "There is no Veles version of this size.", "No build data for this stage yet.", "Process"):
            self.assertIn(text, html)
        self.assertIn(f'href="{reverse("shipyard:entropic")}"', html)  # the tab
        # the skills picked on the page stay for the login
        r = client.get(reverse("shipyard:entropic"), {"physics": 3, "laser": 9, "encryption": "x"})
        self.assertEqual(client.session["shipyard_entropic_skills"], {"physics": 3, "laser": 5, "encryption": 5})
        self.assertEqual(dict((k, v) for k, _, v in client.get(reverse("shipyard:entropic")).context["skills"]), {"physics": 3, "laser": 5, "encryption": 5})


class EntropicRefreshTests(TestCase):
    def test_builds_per_size_and_decryptor_from_the_cost_api(self):
        fac = Facility.objects.create(name="Raitaru", structure_type_id=35825, structure_name="Raitaru", system_id=30001387, system_name="Isikano", facility_tax=0.1)
        calls = []

        def fake(product, **kw):
            calls.append((product, kw["me"], kw["runs"], kw["decryptor_id"]))
            data = {"manufacturing": {str(product): {"materials": {"34": {"quantity": 10.0 * kw["runs"]}}, "total_job_cost": 1_000 * kw["runs"], "time_per_run": "PT15M"}}}
            if product in (47914, 47918, 47922, 92514):
                data["invention"] = {"1": {"runs": 2.0, "probability": 0.5, "runs_per_copy": kw["runs"], "me": kw["me"], "te": kw["te"], "total_job_cost": 700.0, "time": "PT4H",
                                           "materials": {"20411": {"quantity": 2.0}, "20413": {"quantity": 2.0}}}}
            return data

        with mock.patch.object(everef, "industry_cost", side_effect=fake), mock.patch.object(entropic, "polite_pause"):
            n, errors = entropic.refresh_builds(fac)
        self.assertEqual((n, errors, ModuleBuild.objects.count()), (43, [], 43))  # 4 T1, 4 x 9 T2, 3 Veles
        self.assertIn((47914, 4, 11, 34201), calls)   # Accelerant: +2 ME, +1 run
        self.assertIn((47914, 0, 19, 34203), calls)   # Augmentation: -2 ME, +9 runs
        self.assertIn((92514, 2, 5, None), calls)     # the capital copy has 5 runs
        self.assertIn((52915, 0, 1, None), calls)     # and its T1 is taken one run at a time
        row = ModuleBuild.objects.get(product_type_id=47914, decryptor_type_id=34201)
        self.assertEqual((row.runs, row.me, row.te, row.job_cost, row.time_seconds), (11, 4, 14, 11_000.0, 900))
        self.assertEqual(row.invention, {"probability": 0.5, "runs_per_copy": 11, "me": 4, "te": 14, "job_cost": 350.0, "time_seconds": 7200,
                                         "materials": [{"type_id": 20411, "quantity": 1.0}, {"type_id": 20413, "quantity": 1.0}]})
        self.assertEqual(ModuleBuild.objects.get(product_type_id=47272).invention, {})
        # one failing call is reported and the rest still stored
        with mock.patch.object(everef, "industry_cost", side_effect=lambda product, **kw: fake(product, **kw) if product != 47915 else {}), mock.patch.object(entropic, "polite_pause"):
            n, errors = entropic.refresh_builds(fac)
        self.assertEqual((n, len(errors)), (42, 1))
        self.assertIn("Veles Light Entropic Disintegrator@Raitaru", errors[0])

    def test_blueprint_prices_from_the_contract_snapshot(self):
        at = timezone.now()
        quotes = {47969: contracts.ShipQuote(47969, [contracts.Offer(1, 300_000, 5), contracts.Offer(2, 60_000, 1), contracts.Offer(3, 9_000_000_000, 1)]),
                  52348: contracts.ShipQuote(52348, [])}
        BlueprintContractPrice.objects.create(blueprint_type_id=52348, price_per_run=1, lowest_per_run=1, snapshot_at=at)
        with mock.patch.object(contracts, "parse_snapshot", return_value=(quotes, at)) as parse:
            result = contracts.refresh_blueprints([47969, 52348], "snapshot.tar.bz2")
        parse.assert_called_once_with("snapshot.tar.bz2", {47969, 52348})
        self.assertEqual((result["blueprints"], result["priced"], result["offers"]), (2, 1, 3))
        row = BlueprintContractPrice.objects.get(blueprint_type_id=47969)
        self.assertEqual((float(row.price_per_run), float(row.lowest_per_run), row.runs_used, row.contracts, row.runs_available), (60_000.0, 60_000.0, 5, 3, 7))  # the 9 B one is an outlier
        self.assertFalse(BlueprintContractPrice.objects.filter(blueprint_type_id=52348).exists())  # no offer: no row


class InventionBlockTests(SimpleTestCase):
    def test_one_attempt_from_the_api_answer_for_one_copy(self):
        block = {"runs": 2.0168067226890756, "probability": 0.49583333333333335, "runs_per_copy": 10, "me": 2, "te": 4, "total_job_cost": 731.35, "time": "PT5H35M8.571S",
                 "materials": {"20411": {"quantity": 2.0168067226890756}, "20413": {"quantity": 2.0168067226890756}}}
        inv = everef.normalise_invention_block(block)
        self.assertEqual((inv["runs_per_copy"], inv["me"], inv["te"]), (10, 2, 4))
        self.assertAlmostEqual(inv["probability"], 0.4958333)
        self.assertEqual([(m["type_id"], round(m["quantity"], 6)) for m in inv["materials"]], [(20411, 1.0), (20413, 1.0)])
        self.assertAlmostEqual(inv["job_cost"], 362.63, places=2)
        self.assertEqual(inv["time_seconds"], 9970)  # 3 h 50 m, the Light's invention time less the skills
