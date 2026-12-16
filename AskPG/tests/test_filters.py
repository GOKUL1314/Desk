import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from askpg_app.events import (
    EventSearch,
    _matches_interest_query,
    _matches_price_filter,
    _normalize_location,
    list_region_counts,
)
from askpg_app.locations import PICKER_LOCATIONS
from askpg_app.pricing import Comparison, Offer


def _comp(price: str, currency: str = "USD", fees: str = "0") -> list[Comparison]:
    return [
        Comparison(
            ticket_type="Standard",
            offers=[
                Offer(
                    site="eventbrite.com",
                    url="https://www.eventbrite.com/e/test",
                    ticket_type="Standard",
                    currency=currency,
                    price=Decimal(price),
                    fees=Decimal(fees),
                    recorded=None,
                )
            ],
            recommendation="",
            has_winner=False,
        )
    ]


class FilterFixTests(unittest.TestCase):
    def test_currency_aware_under40_and_free_fallback(self) -> None:
        # INR 499 (~$6 USD) must pass Under $40
        self.assertTrue(_matches_price_filter("under40", _comp("499", "INR"), []))
        # GBP 39 (~$49.53 USD) must NOT pass Under $40
        self.assertFalse(_matches_price_filter("under40", _comp("39", "GBP"), []))
        # USD 34 passes Under $40
        self.assertTrue(_matches_price_filter("under40", _comp("34", "USD"), []))
        # Free via registration_status fallback even when comparisons is empty
        self.assertTrue(_matches_price_filter("free", [], [{"registration_status": "Free"}]))
        self.assertTrue(_matches_price_filter("under40", [], [{"registration_status": "Free"}]))
        self.assertFalse(_matches_price_filter("free", [], [{"registration_status": "USD 25"}]))

    def test_location_normalization(self) -> None:
        self.assertEqual(_normalize_location("All Cities"), "")
        self.assertEqual(_normalize_location("Montréal"), "montreal")
        self.assertEqual(_normalize_location("Kraków"), "krakow")
        self.assertEqual(_normalize_location("sf"), "san francisco")
        self.assertEqual(_normalize_location("NYC"), "new york")
        self.assertEqual(_normalize_location("Online / Virtual"), "online")
        self.assertEqual(_normalize_location("Remote"), "online")
        self.assertEqual(_normalize_location("Bengaluru"), "bangalore")

    @patch("askpg_app.events.readonly_cursor")
    def test_picker_includes_locations_without_events_and_merges_aliases(self, cursor):
        names = ["Bengaluru", "Bangalore", "Hyderabad", "Montreal", "Montréal", "Brooklyn"]
        cursor.return_value.__enter__.return_value.fetchall.return_value = [
            (name, date(2099, 1, 1), None, "Venue") for name in names
        ]
        items = list_region_counts(SimpleNamespace(event_timezone="UTC"))
        counts = {item["name"]: item["count"] for item in items}
        self.assertEqual(list(counts), [n for n in PICKER_LOCATIONS if n != "All Cities"] + ["Hyderabad"])
        self.assertEqual(counts["Bengaluru"], 2)
        self.assertEqual(counts["India"], 3)
        self.assertEqual(counts["Montréal"], 2)
        self.assertEqual(counts["Kings County"], 1)
        self.assertEqual(counts["Tokyo"], 0)

    def test_flexible_interest_keyword_matching(self) -> None:
        self.assertTrue(_matches_interest_query("live music", "Jazz Music Showcase at Fillmore"))
        self.assertTrue(_matches_interest_query("AI startups", "Agentic AI Hackathon 2.0"))
        self.assertTrue(_matches_interest_query("AI startups", "SF Founder Startup Mixer"))
        self.assertFalse(_matches_interest_query("pottery", "Agentic AI Hackathon 2.0"))

    def test_event_search_accepts_price(self) -> None:
        s = EventSearch(interests="AI", location="Online / Virtual", price="free")
        self.assertEqual(s.price, "free")


if __name__ == "__main__":
    unittest.main()
