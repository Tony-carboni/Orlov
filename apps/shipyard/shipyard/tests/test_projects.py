"""Corp projects: payouts and contributions from snapshots."""
import datetime as dt
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from ..models import CorpProject, ProjectContribution, ProjectSnapshot
from ..services import projects


class SnapshotTests(TestCase):
    def setUp(self):
        now = timezone.now()
        cid = projects.corp_id()
        self.p = CorpProject.objects.create(project_id="p1", corporation_id=cid, name="Haul ore", state="Active", kind="deliver_item",
                                            reward_initial=100_000_000, reward_remaining=40_000_000, reward_per_contribution=1000,
                                            progress_current=60_000, progress_desired=100_000, created=now - dt.timedelta(days=20))
        # first snapshot (10 days ago) saw 70 M remaining: 30 M had been paid before we watched; then 40 M → 30 M more
        ProjectSnapshot.objects.create(project=self.p, taken_at=now - dt.timedelta(days=10), state="Active", progress_current=30_000, reward_remaining=70_000_000)
        ProjectSnapshot.objects.create(project=self.p, taken_at=now - dt.timedelta(days=2), state="Active", progress_current=60_000, reward_remaining=40_000_000)
        ProjectContribution.objects.create(project=self.p, taken_at=now - dt.timedelta(days=10), character_id=1, character_name="Alice", contributed=20_000)
        ProjectContribution.objects.create(project=self.p, taken_at=now - dt.timedelta(days=10), character_id=2, character_name="Bob", contributed=10_000)
        ProjectContribution.objects.create(project=self.p, taken_at=now - dt.timedelta(days=2), character_id=1, character_name="Alice", contributed=45_000)
        ProjectContribution.objects.create(project=self.p, taken_at=now - dt.timedelta(days=2), character_id=2, character_name="Bob", contributed=15_000)

    def test_payouts_and_contributors(self):
        deltas = projects.payout_deltas()
        self.assertEqual([round(d["paid"]) for d in deltas], [30_000_000, 30_000_000])  # newest first
        self.assertEqual([d["progress"] for d in deltas], [30_000, 30_000])
        recent = projects.payout_deltas(timezone.now() - dt.timedelta(days=5))
        self.assertEqual(len(recent), 1)
        piv = projects.pivot(deltas, "month")
        self.assertEqual(piv["rows"][0][0], "Haul ore")
        self.assertAlmostEqual(piv["rows"][0][3], 60_000_000)
        c = projects.contributors(projects.contributor_deltas(), "week")
        self.assertEqual([(r["name"], r["units"], round(r["isk"])) for r in c], [("Alice", 45_000, 45_000_000), ("Bob", 15_000, 15_000_000)])
        self.assertEqual(self.p.paid_out, 60_000_000)
        self.assertAlmostEqual(self.p.progress_pct, 60.0)

    def test_kind_and_dates(self):
        self.assertEqual(projects._kind([{"deliver_item": {"items": []}}]), "deliver_item")
        self.assertEqual(projects._kind([]), "unknown")
        self.assertEqual(projects._parse_dt("2026-10-14T10:00:00Z").isoformat(), "2026-10-14T10:00:00+00:00")
        self.assertIsNone(projects._parse_dt(None))

    def test_the_list_is_read_in_both_cursor_directions(self):
        """EVE's first page is the 100 most recently modified projects; the older ones sit behind cursor.before (0.44.0)."""
        pages = {
            None: {"projects": [{"id": "new-1"}, {"id": "new-2"}], "cursor": {"before": "B1", "after": "A1"}},
            ("before", "B1"): {"projects": [{"id": "old-1"}, {"id": "old-2"}], "cursor": {"before": "B2", "after": "A0"}},
            ("before", "B2"): {"projects": [{"id": "old-2"}, {"id": "oldest"}], "cursor": {"before": "B3"}},  # an overlap is taken once
            ("before", "B3"): {"projects": []},
            ("after", "A1"): {"projects": [], "cursor": None},
        }
        calls = []

        def fake_get(path, access_token, params=None):
            key = next(((d, params[d]) for d in ("before", "after") if d in params), None)
            calls.append(key)
            return pages[key]

        with mock.patch.object(projects, "_get", side_effect=fake_get), mock.patch.object(projects, "polite_pause"):
            rows = projects._paged("/corporations/1/projects", "token", "projects", {"state": "All"})
        self.assertEqual([r["id"] for r in rows], ["new-1", "new-2", "old-1", "old-2", "oldest"])
        self.assertEqual(calls, [None, ("before", "B1"), ("before", "B2"), ("before", "B3"), ("after", "A1")])

    def test_a_project_listed_again_is_no_longer_flagged_as_gone(self):
        self.p.missing = True
        self.p.details = {"configuration": [{"deliver_item": {"items": []}}]}
        self.p.save()
        gone = CorpProject.objects.create(project_id="p2", corporation_id=projects.corp_id(), name="Deleted long ago", state="Closed")
        listed = [{"id": "p1", "name": "Haul ore", "state": "Active", "progress": {"current": 60_000, "desired": 100_000},
                   "reward": {"initial": 100_000_000, "remaining": 40_000_000}}]
        token = mock.Mock(valid_access_token=mock.Mock(return_value="token"))
        with mock.patch.object(projects, "token", return_value=token), mock.patch.object(projects, "_paged", return_value=listed), \
                mock.patch.object(projects, "polite_pause"):
            result = projects.refresh()
        self.p.refresh_from_db()
        gone.refresh_from_db()
        self.assertEqual((self.p.missing, gone.missing), (False, True))
        self.assertEqual((result["projects"], result["snapshots"], result["missing"]), (1, 0, 1))
