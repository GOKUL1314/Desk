import datetime as dt
import unittest

from zoneinfo import ZoneInfo

from askpg_app.locations import PICKER_LOCATIONS
from askpg_app.timezones import check_event_active, resolve_region_timezone


class RegionTimezoneActiveTests(unittest.TestCase):
    def test_picker_timezones(self) -> None:
        for name, zone in PICKER_LOCATIONS.items():
            if zone:
                with self.subTest(name=name):
                    self.assertEqual(resolve_region_timezone(name), ZoneInfo(zone).key)
        self.assertEqual(resolve_region_timezone("York"), "Europe/London")
        self.assertEqual(resolve_region_timezone(None, "Queens, New York"), "America/New_York")
        self.assertEqual(resolve_region_timezone("Kraków"), "Europe/Warsaw")
        self.assertEqual(resolve_region_timezone("Montréal"), "America/Toronto")

    def test_region_timezone_resolution(self) -> None:
        self.assertEqual(resolve_region_timezone("San Francisco"), "America/Los_Angeles")
        self.assertEqual(resolve_region_timezone("New York"), "America/New_York")
        self.assertEqual(resolve_region_timezone("Chicago"), "America/Chicago")
        self.assertEqual(resolve_region_timezone("Hyderabad"), "Asia/Kolkata")
        self.assertEqual(resolve_region_timezone("Honolulu"), "Pacific/Honolulu")
        self.assertEqual(resolve_region_timezone("Halifax"), "America/Halifax")
        self.assertEqual(resolve_region_timezone(None, "Mission St, San Francisco, CA"), "America/Los_Angeles")
        self.assertEqual(resolve_region_timezone(None, "Downtown Austin, TX"), "America/Chicago")

    def test_same_utc_instant_active_in_us_but_ended_in_india(self) -> None:
        # 2026-12-15 12:10 UTC == 17:40 IST (Hyderabad) == 04:10 PST (San Francisco) == 07:10 EST (New York)
        now_utc = dt.datetime(2026, 12, 15, 12, 10, tzinfo=dt.timezone.utc)

        # Hyderabad 2:00 PM IST has ALREADY ENDED (local time is 5:40 PM IST)
        hyd_past = check_event_active(
            dt.date(2026, 12, 15), dt.time(14, 0), "Hyderabad", now_utc=now_utc
        )
        self.assertFalse(hyd_past.is_active)
        self.assertEqual(hyd_past.timezone_abbr, "IST")

        # Hyderabad 7:00 PM IST is ACTIVE (starts in 1h 20m)
        hyd_future = check_event_active(
            dt.date(2026, 12, 15), dt.time(19, 0), "Hyderabad", now_utc=now_utc
        )
        self.assertTrue(hyd_future.is_active)
        self.assertIn("1h 20m", hyd_future.status_label)

        # San Francisco 10:00 AM PST is ACTIVE (local time is 4:10 AM PST)
        sf_morning = check_event_active(
            dt.date(2026, 12, 15), dt.time(10, 0), "San Francisco", now_utc=now_utc
        )
        self.assertTrue(sf_morning.is_active)
        self.assertEqual(sf_morning.timezone_abbr, "PST")
        self.assertIn("5h 50m", sf_morning.status_label)

        # New York 7:00 AM EST has ALREADY ENDED (local time is 7:10 AM EST)
        ny_past = check_event_active(
            dt.date(2026, 12, 15), dt.time(7, 0), "New York", now_utc=now_utc
        )
        self.assertFalse(ny_past.is_active)
        self.assertEqual(ny_past.timezone_abbr, "EST")

    def test_cross_midnight_date_boundary(self) -> None:
        # 2026-12-16 02:00 UTC == Dec 15 18:00 PST (SF) == Dec 16 07:30 IST (Hyderabad)
        now_utc = dt.datetime(2026, 12, 16, 2, 0, tzinfo=dt.timezone.utc)

        # SF Dec 15 7:00 PM is still ACTIVE (it's only Dec 15 6:00 PM in SF!)
        sf_evening = check_event_active(
            dt.date(2026, 12, 15), dt.time(19, 0), "San Francisco", now_utc=now_utc
        )
        self.assertTrue(sf_evening.is_active)

        # Hyderabad Dec 15 11:00 PM has ENDED (it's already Dec 16 7:30 AM in Hyderabad!)
        hyd_yesterday = check_event_active(
            dt.date(2026, 12, 15), dt.time(23, 0), "Hyderabad", now_utc=now_utc
        )
        self.assertFalse(hyd_yesterday.is_active)

    def test_today_without_time_is_active_and_past_date_is_inactive(self) -> None:
        now_utc = dt.datetime(2026, 12, 15, 12, 10, tzinfo=dt.timezone.utc)
        no_time = check_event_active(
            dt.date(2026, 12, 15), None, "San Francisco", now_utc=now_utc
        )
        self.assertTrue(no_time.is_active)

        yesterday = check_event_active(
            dt.date(2026, 12, 14), dt.time(23, 59), "San Francisco", now_utc=now_utc
        )
        self.assertFalse(yesterday.is_active)


if __name__ == "__main__":
    unittest.main()
