"""Regression tests for matching listings and comparing equivalent tickets."""

import unittest
from datetime import date, datetime, time
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from askpg_app.config import Settings
from askpg_app.events import Event, EventSearch, _offers, _same_occurrence
from askpg_app.gemini_service import GeminiChatService
from askpg_app.pricing import Offer, compare_offers, listing_offer


def listing(**changes):
    return {
        "id": 1, "event_name": "Music & Arts", "event_date": date(2030, 4, 8),
        "event_time": time(18), "region": "San Francisco", "location": "City Hall",
        "host_name": None, "registration_link": "https://one.example/music",
        "registration_status": "USD 25", "event_information": "", "created_at": datetime(2030, 3, 1),
        **changes,
    }


def quote(site, price, fees=None, ticket_type="Standard", currency="USD"):
    return Offer(
        site=site, url=f"https://{site}/tickets", ticket_type=ticket_type,
        currency=currency, price=price, fees=fees, recorded=date(2030, 3, 1),
    )


class TicketTests(unittest.TestCase):
    def test_standard_cost_overrides_free_badge_and_other_tiers(self):
        info = "## Tickets\nStandard (USD 22.50)\nEarly Bird (USD 10.00)\nSponsor (USD 1000)"
        offer = listing_offer(listing(registration_status="Free", event_information=info))
        self.assertEqual(offer.price, Decimal("22.50"))
        self.assertIsNone(offer.total)

    def test_prizes_and_credits_are_not_ticket_prices(self):
        row = listing(registration_status=None, event_information="$5000 in prizes. Get $10 in credits.")
        self.assertIsNone(listing_offer(row).price)
        row["event_information"] += "\nTicket Price\n\n$16.50"
        self.assertEqual(listing_offer(row).price, Decimal("16.50"))

    def test_closed_and_untrusted_listings(self):
        for status in ("Registration Closed", "Sold Out", "Waitlist", "Cancelled"):
            self.assertIsNone(listing_offer(listing(registration_status=status)))
        self.assertIsNone(listing_offer(listing(registration_link="javascript:alert(1)")))

    def test_fees_change_the_winner_and_savings_are_exact(self):
        result, = compare_offers([
            quote("one.example", "30.10", "8.20"), quote("two.example", 33, 1),
            quote("three.example", 50, 0),
        ])
        self.assertTrue(result.has_winner)
        self.assertEqual(result.offers[0].site, "two.example")
        self.assertIn("USD 4.30 less than one.example", result.recommendation)

    def test_missing_fees_and_ties(self):
        base, = compare_offers([quote("one.example", 12), quote("two.example", 11)])
        self.assertIn("Lowest listed price", base.recommendation)
        self.assertIsNone(base.offers[0].total)
        mixed, = compare_offers([quote("one.example", 12, 7), quote("two.example", 13)])
        self.assertFalse(mixed.has_winner)
        tied, = compare_offers([quote("one.example", 10, 5), quote("two.example", 15, 0)])
        self.assertFalse(tied.has_winner)

    def test_duplicate_sites_different_currencies_and_tiers(self):
        groups = compare_offers([
            quote("one.example", 30), quote("one.example", 30),
            quote("two.example", 25, currency="CAD"), quote("three.example", 20, ticket_type="VIP"),
        ])
        self.assertEqual(len(groups), 3)
        self.assertTrue(all(len(g.offers) == 1 and not g.has_winner for g in groups))

    def test_inactive_offer_suppresses_old_price(self):
        inactive = {"booking_url": "https://one.example/new", "ticket_type": "GA", "active": False}
        self.assertEqual(_offers([listing()], {1: [inactive]}), [])

    def test_matching_needs_the_same_performance(self):
        other = listing(event_name="Music and Arts", location="City Hall, SF",
                        registration_link="https://two.example/show")
        self.assertTrue(_same_occurrence(listing(), other))
        for change in ({"region": "Boston"}, {"event_time": time(20)}, {"location": "Lake Park"},
                       {"event_date": date(2030, 4, 9)}, {"event_name": "Music & Arts Afterparty"}):
            self.assertFalse(_same_occurrence(listing(), other | change))

    def test_invalid_window(self):
        with self.assertRaises(ValidationError):
            EventSearch(earliest="19:00", latest="17:30")
        with self.assertRaises(ValidationError):
            EventSearch(start_date="2030-03-21", end_date="2030-03-20")

    def test_automatic_prices_are_scoped_to_the_chat_turn(self):
        settings = Settings("fixture", "fixture", "localhost", 5432, "db", "user", "")
        event = Event(
            id=1, name="Music & Arts", date="2030-04-08", time="18:00", location="City Hall",
            comparisons=compare_offers([quote("one.example", 33, 1), quote("two.example", 35, 2)]),
        )

        def reply(message, config):
            if message.startswith("Recommend"):
                tool = next(tool for tool in config.tools if tool.__name__ == "recommend_events")
                tool(interests="music", location="SF", earliest="17:00")
            return SimpleNamespace(text="Ordinary chat response")

        with patch("askpg_app.gemini_service.genai.Client") as client:
            client.return_value.chats.create.return_value.send_message.side_effect = reply
            service = GeminiChatService(settings, "")
            service.has_events = True
            with patch("askpg_app.gemini_service.search_calendar", return_value=[event]) as search:
                answer = service.answer("a", "Recommend music in SF after 5 pm")
                search.assert_called_once_with(settings, EventSearch(interests="music", location="SF", earliest="17:00"))
                self.assertEqual(answer.events, [event])
                self.assertIn("USD 3.00 less", answer.reply)
                self.assertEqual(service.answer("a", "Thanks").events, [])
