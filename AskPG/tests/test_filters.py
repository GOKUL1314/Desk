import unittest
from decimal import Decimal

from askpg_app.events import (
    EventSearch,
    _matches_interest_query,
    _matches_price_filter,
    _normalize_location,
)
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
        self.assertEqual(_normalize_location("sf"), "san francisco")
        self.assertEqual(_normalize_location("NYC"), "new york")
        self.assertEqual(_normalize_location("Online / Virtual"), "online")
        self.assertEqual(_normalize_location("Remote"), "online")
        self.assertEqual(_normalize_location("Bengaluru"), "bangalore")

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
