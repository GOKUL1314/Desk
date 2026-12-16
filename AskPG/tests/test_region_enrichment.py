import datetime as dt
import unittest

from askpg_app.region_enrichment import (
    _normalize_city_lookup,
    extract_date_from_text,
    extract_date_from_url,
    extract_fields_from_html,
    extract_region_from_html,
    extract_region_from_url,
    extract_time_from_text,
    extract_time_from_url,
    infer_missing_fields_from_row,
    infer_region_from_row,
)


class RegionEnrichmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.canonical, self.ordered = _normalize_city_lookup(
            ["San Francisco", "New York", "Oakland", "Stanford"]
        )

    def test_stubhub_event_slug_extracts_city_and_date(self) -> None:
        url = "https://www.stubhub.com/martin-garrix-hyderabad-tickets-3-19-2027/event/162629719/"
        self.assertEqual(
            extract_region_from_url(url, self.canonical, self.ordered),
            "Hyderabad",
        )
        self.assertEqual(extract_date_from_url(url), dt.date(2027, 3, 19))

    def test_eventbrite_directory_and_query_params(self) -> None:
        self.assertEqual(
            extract_region_from_url(
                "https://www.eventbrite.com/d/united-states--san-francisco/music/",
                self.canonical,
                self.ordered,
            ),
            "San Francisco",
        )
        self.assertEqual(
            extract_region_from_url(
                "https://example.com/events?city=austin&date=2026-12-20&time=7:30pm",
                self.canonical,
                self.ordered,
            ),
            "Austin",
        )
        self.assertEqual(
            extract_date_from_url("https://example.com/events?city=austin&date=2026-12-20&time=7:30pm"),
            dt.date(2026, 12, 20),
        )
        self.assertEqual(
            extract_time_from_url("https://example.com/events?city=austin&date=2026-12-20&time=7:30pm"),
            dt.time(19, 30),
        )

    def test_html_jsonld_locality_date_time_and_subevent_preference(self) -> None:
        page = """
        <html><head>
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "Event",
          "location": {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": "Seattle"}},
          "subEvent": [
            {"@type": "Event", "startDate": "2026-11-01T18:00:00-08:00"},
            {"@type": "Event", "startDate": "2026-12-22T20:30:00-08:00"},
            {"@type": "Event", "startDate": "2027-01-10T19:00:00-08:00"}
          ]
        }
        </script>
        </head></html>
        """
        fields = extract_fields_from_html(
            page, self.canonical, self.ordered, today=dt.date(2026, 12, 15)
        )
        self.assertIsNotNone(fields.region)
        self.assertEqual(fields.region.value, "Seattle")
        self.assertIsNotNone(fields.event_date)
        self.assertEqual(fields.event_date.value, dt.date(2026, 12, 22))
        self.assertIsNotNone(fields.event_time)
        self.assertEqual(fields.event_time.value, dt.time(20, 30))

        virtual_page = """
        <html><head>
        <script type="application/ld+json">
        {"@type":"Event","location":{"@type":"VirtualLocation","url":"https://zoom.us/j/123"}}
        </script>
        </head></html>
        """
        v_match = extract_region_from_html(virtual_page, self.canonical, self.ordered)
        self.assertIsNotNone(v_match)
        self.assertEqual(v_match.region, "Online")

    def test_html_time_tag_and_meta_fallback(self) -> None:
        page = """
        <html><head>
        <title>Sunset Jazz Night in New Orleans, LA | Tickets</title>
        </head><body>
        <time datetime="2026-12-31T20:00:00-06:00">Dec 31, 2026 8:00 PM</time>
        </body></html>
        """
        fields = extract_fields_from_html(page, self.canonical, self.ordered)
        self.assertEqual(fields.region.value, "New Orleans")
        self.assertEqual(fields.event_date.value, dt.date(2026, 12, 31))
        self.assertEqual(fields.event_time.value, dt.time(20, 0))

    def test_text_date_and_time_extraction(self) -> None:
        info = "Grammy nominee Sugaray Rayford rings in 2027 on December 31, 2026. Early show 8pm."
        self.assertEqual(extract_date_from_text(info), dt.date(2026, 12, 31))
        self.assertEqual(extract_time_from_text(info), dt.time(20, 0))
        self.assertEqual(extract_time_from_text("Doors: 19:15 sharp"), dt.time(19, 15))

    def test_junk_locations_ignored_and_peer_fields_resolved(self) -> None:
        row = {
            "event_name": "Arijit Singh",
            "location": "1 event near you",
            "region": None,
            "event_date": None,
            "event_time": None,
            "registration_link": "https://www.stubhub.com/arijit-singh-tickets/performer/1494474",
            "source_website": "https://www.stubhub.com",
            "event_information": "",
        }
        self.assertIsNone(
            infer_region_from_row(row, self.canonical, self.ordered, fetch_remote=False)
        )

        enriched = infer_missing_fields_from_row(
            row,
            self.canonical,
            self.ordered,
            fetch_remote=False,
            peer_regions_by_name={"arijit singh": {"Hyderabad"}},
            peer_dates_by_name={"arijit singh": {dt.date(2027, 5, 15)}},
            peer_times_by_name={"arijit singh": {dt.time(18, 0)}},
        )
        self.assertEqual(enriched.region.value, "Hyderabad")
        self.assertEqual(enriched.event_date.value, dt.date(2027, 5, 15))
        self.assertEqual(enriched.event_time.value, dt.time(18, 0))

        # Ambiguous multi-date peers must NOT guess.
        ambiguous = infer_missing_fields_from_row(
            row,
            self.canonical,
            self.ordered,
            fetch_remote=False,
            peer_dates_by_name={"arijit singh": {dt.date(2027, 5, 15), dt.date(2027, 6, 1)}},
        )
        self.assertIsNone(ambiguous.event_date)


if __name__ == "__main__":
    unittest.main()
