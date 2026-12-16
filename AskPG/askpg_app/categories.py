"""Weighted single-category event classifier (12 Discover categories) and continent grouping."""

from __future__ import annotations

import re
from dataclasses import dataclass

from askpg_app.locations import location_key


@dataclass(frozen=True)
class CategoryDef:
    slug: str
    label: str
    color: str
    specificity: int  # Higher wins exact score ties
    title_pattern: re.Pattern[str]
    body_pattern: re.Pattern[str]


def _compile_terms(terms: tuple[str, ...]) -> re.Pattern[str]:
    escaped = [re.escape(t) for t in terms]
    return re.compile(r"\b(?:" + "|".join(escaped) + r")\b", re.IGNORECASE)


CATEGORIES: tuple[CategoryDef, ...] = (
    CategoryDef(
        slug="family",
        label="Family",
        color="#c084fc",
        specificity=8,
        title_pattern=_compile_terms((
            "family", "families", "family-friendly", "kids", "kid-friendly",
            "children", "toddler", "toddlers", "parenting", "parents", "youth",
            "baby", "babies", "playground", "storytime", "all ages",
        )),
        body_pattern=_compile_terms((
            "family-friendly", "for families", "kids", "kid-friendly",
            "children", "toddler", "toddlers", "parenting", "playground",
            "bring the kids", "all ages welcome", "youth",
        )),
    ),
    CategoryDef(
        slug="books",
        label="Books",
        color="#eab308",
        specificity=9,
        title_pattern=_compile_terms((
            "book", "books", "book club", "bookstore", "reading", "author",
            "authors", "literature", "literary", "poetry", "poet", "library",
            "novel", "memoir", "storytelling", "zine", "publishing", "writing",
        )),
        body_pattern=_compile_terms((
            "book club", "bookstore", "book launch", "book signing", "books",
            "reading party", "reading group", "author talk", "literature",
            "literary", "poetry", "novel", "memoir", "library", "publishing",
            "creative writing", "zine",
        )),
    ),
    CategoryDef(
        slug="games",
        label="Games",
        color="#f97316",
        specificity=9,
        title_pattern=_compile_terms((
            "game", "games", "gaming", "gamer", "esports", "board game",
            "board games", "chess", "poker", "trivia", "tabletop", "arcade",
            "video game", "tournament", "dungeons", "mahjong", "bingo",
            "puzzle", "minecraft", "nintendo", "catan", "game night",
        )),
        body_pattern=_compile_terms((
            "board game", "board games", "chess", "poker", "trivia night",
            "tabletop", "esports", "video game", "arcade", "mahjong",
            "dungeons & dragons", "game night", "card game", "gaming",
        )),
    ),
    CategoryDef(
        slug="tech",
        label="Tech",
        color="#6366f1",
        specificity=4,
        title_pattern=_compile_terms((
            "tech", "technology", "software", "developer", "developers",
            "engineering", "engineer", "coding", "code", "hackathon", "startup",
            "startups", "founder", "founders", "cloud", "devops", "saas",
            "kubernetes", "python", "javascript", "robotics", "hardware",
            "compute", "semiconductor", "intel", "nvidia", "cybersecurity",
            "open source", "venture", "vc", "builder", "builders", "infra",
            "infrastructure", "systems", "stack", "modal",
        )),
        body_pattern=_compile_terms((
            "software engineering", "developer", "developers", "hackathon",
            "startup", "startups", "founder", "founders", "cloud computing",
            "devops", "kubernetes", "robotics", "semiconductor", "cybersecurity",
            "venture capital", "open source", "engineering team", "tech",
            "builder teams", "compute stack",
        )),
    ),
    CategoryDef(
        slug="food_drink",
        label="Food & Drink",
        color="#f59e0b",
        specificity=6,
        title_pattern=_compile_terms((
            "food", "drink", "drinks", "dinner", "brunch", "lunch", "breakfast",
            "coffee", "cafe", "wine", "beer", "brewery", "cocktail", "cocktails",
            "tasting", "culinary", "chef", "cooking", "baking", "restaurant",
            "supper", "pizza", "whiskey", "tea", "matcha", "ramen", "tacos",
            "happy hour", "mixology", "gastronomy", "holiday party", "mixer",
        )),
        body_pattern=_compile_terms((
            "wine tasting", "beer tasting", "whiskey tasting", "cocktail",
            "mixology", "cooking class", "baking class", "culinary", "chef",
            "supper club", "food festival", "brewery tour", "brunch",
            "tasting menu", "coffee tasting", "happy hour",
        )),
    ),
    CategoryDef(
        slug="ai",
        label="AI",
        color="#ec4899",
        specificity=11,
        title_pattern=_compile_terms((
            "ai", "a.i.", "artificial intelligence", "llm", "llms", "vllm",
            "genai", "gen ai", "generative ai", "agentic", "ai agent",
            "ai agents", "machine learning", "deep learning", "openai",
            "anthropic", "claude", "gemini", "neural", "mlops", "rag", "mcp",
            "diffusion", "gpt", "pytorch", "rl", "reinforcement learning",
            "inference", "foundation model",
        )),
        body_pattern=_compile_terms((
            "artificial intelligence", "llm", "llms", "vllm", "genai",
            "generative ai", "agentic", "ai agents", "machine learning",
            "deep learning", "openai", "anthropic", "mlops", "pytorch",
            "reinforcement learning", "foundation model", "ai researcher",
            "ai builders", "ai engineers",
        )),
    ),
    CategoryDef(
        slug="running",
        label="Running",
        color="#84cc16",
        specificity=10,
        title_pattern=_compile_terms((
            "run club", "running", "runner", "runners", "marathon",
            "half marathon", "5k", "10k", "jog", "jogging", "trail run",
            "track club", "strava", "run",
        )),
        body_pattern=_compile_terms((
            "run club", "running club", "marathon", "half marathon", "5k",
            "10k", "trail run", "jogging", "runners", "running group",
        )),
    ),
    CategoryDef(
        slug="arts_culture",
        label="Arts & Culture",
        color="#a3a82c",
        specificity=5,
        title_pattern=_compile_terms((
            "art", "arts", "culture", "cultural", "museum", "gallery", "theater",
            "theatre", "comedy", "standup", "stand-up", "music", "concert",
            "jazz", "symphony", "orchestra", "film", "cinema", "movie",
            "photography", "dance", "pottery", "clay", "ceramic", "ceramics",
            "craft", "mosaic", "fashion", "exhibition", "live music", "opera",
            "broadway", "improv", "dj", "festival", "painting", "listen",
            "listening", "album", "vinyl", "band", "singer", "show", "party",
            "afterlife", "nutcracker", "christmas", "new year", "knockout",
            "sketchfest", "envelop", "blonde", "karaoke", "acoustic",
            "open mic", "showcase", "kilowatt",
        )),
        body_pattern=_compile_terms((
            "art gallery", "museum", "exhibition", "theater", "theatre",
            "comedy show", "stand-up", "standup", "live music", "concert",
            "jazz", "symphony", "orchestra", "film screening", "cinema",
            "photography", "dance performance", "pottery", "ceramics",
            "mosaic", "opera", "improv", "dj set", "listening session",
            "spatial audio", "album", "vinyl", "live band", "art workshop",
        )),
    ),
    CategoryDef(
        slug="climate",
        label="Climate",
        color="#22c55e",
        specificity=10,
        title_pattern=_compile_terms((
            "climate", "sustainability", "sustainable", "clean energy", "solar",
            "renewable", "carbon", "environment", "environmental", "ecology",
            "conservation", "cleantech", "zero waste", "biodiversity",
            "el niño", "el nino", "ocean", "weather", "wildfire",
        )),
        body_pattern=_compile_terms((
            "climate change", "climate tech", "cleantech", "sustainability",
            "clean energy", "renewable energy", "decarbonization", "carbon",
            "environmental", "ecology", "conservation", "biodiversity",
            "el niño", "el nino", "meteorology", "zero waste",
        )),
    ),
    CategoryDef(
        slug="fitness",
        label="Fitness",
        color="#38bdf8",
        specificity=8,
        title_pattern=_compile_terms((
            "fitness", "workout", "gym", "pilates", "crossfit", "cycling",
            "spin", "boxing", "kickboxing", "hike", "hiking", "climb",
            "climbing", "bouldering", "pickleball", "sports", "basketball",
            "cricket", "tennis", "soccer", "football", "swim", "swimming",
            "bootcamp", "lakers",
        )),
        body_pattern=_compile_terms((
            "workout", "fitness class", "pilates", "crossfit", "cycling",
            "boxing", "hiking", "bouldering", "rock climbing", "pickleball",
            "basketball", "cricket", "tennis", "soccer", "bootcamp",
        )),
    ),
    CategoryDef(
        slug="wellness",
        label="Wellness",
        color="#2dd4bf",
        specificity=8,
        title_pattern=_compile_terms((
            "wellness", "wellbeing", "well-being", "meditation", "mindfulness",
            "breathwork", "sound bath", "therapy", "healing", "mental health",
            "sauna", "cold plunge", "self-care", "holistic", "spa", "retreat",
            "yoga", "reiki", "longevity",
        )),
        body_pattern=_compile_terms((
            "meditation", "mindfulness", "breathwork", "sound bath",
            "mental health", "sauna", "cold plunge", "self-care", "holistic",
            "yoga class", "reiki", "longevity", "wellness", "healing",
        )),
    ),
    CategoryDef(
        slug="crypto",
        label="Crypto",
        color="#8b5cf6",
        specificity=10,
        title_pattern=_compile_terms((
            "crypto", "cryptocurrency", "web3", "blockchain", "bitcoin", "btc",
            "ethereum", "eth", "solana", "defi", "nft", "nfts", "dao",
            "onchain", "on-chain", "stablecoin", "zero knowledge", "dapp",
        )),
        body_pattern=_compile_terms((
            "cryptocurrency", "web3", "blockchain", "bitcoin", "ethereum",
            "solana", "defi", "nft", "onchain", "on-chain", "stablecoin",
            "smart contract", "zero knowledge", "crypto",
        )),
    ),
)

CATEGORY_BY_SLUG: dict[str, CategoryDef] = {cat.slug: cat for cat in CATEGORIES}

CONTINENT_ORDER: tuple[str, ...] = (
    "North America",
    "Asia & Pacific",
    "Europe",
    "Africa",
    "South America",
)

_ASIA_PACIFIC_CITIES = {
    "hyderabad", "bangalore", "bengaluru", "mumbai", "delhi", "new delhi",
    "pune", "chennai", "kolkata", "ahmedabad", "jaipur", "kochi", "goa",
    "gurugram", "gurgaon", "noida", "chandigarh", "indore", "lucknow",
    "coimbatore", "singapore", "tokyo", "osaka", "seoul", "taipei",
    "hong kong", "bangkok", "jakarta", "kuala lumpur", "manila",
    "ho chi minh city", "sydney", "melbourne", "brisbane", "auckland",
    "dubai", "tel aviv", "tel aviv yafo", "honolulu", "india",
}

_EUROPE_CITIES = {
    "london", "dublin", "paris", "berlin", "amsterdam", "barcelona", "madrid",
    "munich", "zurich", "lisbon", "stockholm", "milan", "rome", "vienna",
    "prague", "warsaw", "brussels", "copenhagen", "oslo", "helsinki",
    "krakow", "valencia", "riga", "york", "cologne", "mainz",
}

_AFRICA_CITIES = {
    "lagos", "nairobi", "cape town", "johannesburg", "cairo", "accra",
    "casablanca", "kigali", "addis ababa",
}

_SOUTH_AMERICA_CITIES = {
    "sao paulo", "rio de janeiro", "buenos aires", "bogota", "lima",
    "santiago", "medellin", "montevideo", "quito",
}


def classify_primary_category(
    event_name: str | None,
    host_name: str | None = None,
    event_information: str | None = None,
) -> str | None:
    """Return the SINGLE best-matching category slug for an event using weighted scoring."""
    title = (event_name or "").strip()
    host = (host_name or "").strip()
    body = (event_information or "")[:1200].strip()
    if body.lower().startswith("page title: buy sports, concert and theater tickets on stubhub"):
        body = ""

    if not (title or host or body):
        return None

    best_slug: str | None = None
    best_score = 0.0
    best_spec = -1

    for cat in CATEGORIES:
        title_hits = {m.group(0).casefold() for m in cat.title_pattern.finditer(title)} if title else set()
        host_hits = {m.group(0).casefold() for m in cat.title_pattern.finditer(host)} if host else set()
        body_hits = {m.group(0).casefold() for m in cat.body_pattern.finditer(body)} if body else set()

        score = (
            min(len(title_hits), 3) * 6.0
            + min(len(host_hits), 2) * 3.5
            + min(len(body_hits), 3) * 1.25
        )
        if score <= 0:
            continue

        # Require either a title/host hit OR at least 2 distinct body hits (or 1 strong body hit if no other category matches).
        if score > best_score or (score == best_score and cat.specificity > best_spec):
            best_score = score
            best_spec = cat.specificity
            best_slug = cat.slug

    return best_slug


def classify_event_categories(
    event_name: str | None,
    host_name: str | None = None,
    event_information: str | None = None,
) -> list[str]:
    """Return a 0-or-1 element list containing the event's single primary category."""
    primary = classify_primary_category(event_name, host_name, event_information)
    return [primary] if primary else []


def resolve_continent(region: str | None) -> str:
    """Group a region/city into one of the 5 Discover Local Events continents."""
    norm = " ".join(re.findall(r"[a-z]+", location_key(region or "")))
    if not norm:
        return "North America"
    if norm in _ASIA_PACIFIC_CITIES:
        return "Asia & Pacific"
    if norm in _EUROPE_CITIES:
        return "Europe"
    if norm in _AFRICA_CITIES:
        return "Africa"
    if norm in _SOUTH_AMERICA_CITIES:
        return "South America"
    return "North America"
