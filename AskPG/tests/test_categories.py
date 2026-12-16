import unittest

from askpg_app.categories import (
    CATEGORIES,
    classify_event_categories,
    classify_primary_category,
    resolve_continent,
)


class CategoryClassifierTests(unittest.TestCase):
    def test_twelve_categories_exist(self) -> None:
        slugs = [c.slug for c in CATEGORIES]
        self.assertEqual(
            slugs,
            [
                "family", "books", "games", "tech", "food_drink", "ai",
                "running", "arts_culture", "climate", "fitness", "wellness", "crypto",
            ],
        )

    def test_single_primary_category_without_false_positives(self) -> None:
        # Each event returns at most ONE primary category (no double-counting)
        self.assertEqual(
            classify_event_categories("Reading Rhythms Book Club", "Literary Society"),
            ["books"],
        )
        self.assertEqual(
            classify_primary_category(
                "Agentic AI Hackathon 2.0",
                "Build Club",
                "Book your spot now! Free pizza and drinks provided. Run your LLM tokens fast.",
            ),
            "ai",
        )
        self.assertEqual(
            classify_primary_category(
                "Compute Stack Forum: Conversation with Mike Davies, Intel",
                "Intel",
                "Exploring our next-gen chip family and software compute stack.",
            ),
            "tech",
        )
        self.assertEqual(
            classify_primary_category("Frank Ocean - Blonde : LISTEN | Envelop SF (9pm)"),
            "arts_culture",
        )
        self.assertEqual(
            classify_primary_category("El Niño, Explained"),
            "climate",
        )
        self.assertEqual(
            classify_primary_category("Solana Web3 & DeFi Summit"),
            "crypto",
        )
        self.assertEqual(
            classify_primary_category("The Comedy Run Club 5K"),
            "running",
        )
        self.assertEqual(
            classify_primary_category("The Egyptian Book of the Dead: Passport for the Afterlife"),
            "books",
        )

    def test_continent_mapping(self) -> None:
        self.assertEqual(resolve_continent("San Francisco"), "North America")
        self.assertEqual(resolve_continent("Toronto"), "North America")
        self.assertEqual(resolve_continent("Hyderabad"), "Asia & Pacific")
        self.assertEqual(resolve_continent("Honolulu"), "Asia & Pacific")
        self.assertEqual(resolve_continent("London"), "Europe")


if __name__ == "__main__":
    unittest.main()
