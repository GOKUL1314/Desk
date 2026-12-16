"""Turn event listings and seller quotes into comparable per-ticket prices."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

from pydantic import BaseModel, computed_field


class Offer(BaseModel):
    site: str
    url: str
    ticket_type: str
    currency: str | None
    price: Decimal | None
    fees: Decimal | None
    recorded: date | None

    @computed_field
    @property
    def total(self) -> Decimal | None:
        if self.price is None or self.fees is None:
            return None
        return self.price + self.fees


class Comparison(BaseModel):
    ticket_type: str
    offers: list[Offer]
    recommendation: str
    has_winner: bool


def seller(url: str) -> str | None:
    """Use the actual registration site, which can differ from the listing source."""
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username:
            return None
        if re.search(r"[\s\\]", url):
            return None
        domain = parsed.hostname.removeprefix("www.")
    except ValueError:
        return None
    if domain in {"lu.ma", "luma.com"}:
        return "luma.com"
    if re.fullmatch(r"eventbrite\.(com|ca|ie|hk|sg|co\.uk)", domain):
        return "eventbrite.com"
    return domain


def ticket_type(label: str) -> str:
    label = " ".join(label.split())
    if label.casefold() in {"ga", "standard", "general admission", "standard admission"}:
        return "Standard"
    return label


_AMOUNT = r"([A-Z]{3})\s+(\d{1,9}(?:\.\d{1,2})?)"
_STANDARD_LINE = re.compile(
    rf"^(?:standard|general admission|ga)\s*\({_AMOUNT}\)\s*$", re.I | re.M
)
_PRICE_LABEL = re.compile(
    rf"^ticket price[ \t]*:?\s*(?:{_AMOUNT}|\$(\d{{1,9}}(?:\.\d{{1,2}})?))[ \t]*$", re.I | re.M
)
_CLOSED = re.compile(r"sold[\s-]*out|wait[\s-]*list|closed|cancelled|canceled|unavailable", re.I)


def listing_offer(row: dict) -> Offer | None:
    url = (row["registration_link"] or "").strip()
    site = seller(url)
    status = (row["registration_status"] or "").strip()
    if not site or _CLOSED.search(status):
        return None

    # Descriptions also contain prizes, donations, sponsor tiers and other events.
    # An explicit standard ticket takes precedence over a generic "Free" badge.
    info = (row["event_information"] or "").replace("\r\n", "\n")
    section = re.search(r"^## Tickets[ \t]*\n(.*?)(?=^## |\Z)", info, re.M | re.S | re.I)
    standard = _STANDARD_LINE.search(section[1]) if section else None
    amount = standard or re.fullmatch(_AMOUNT, status, re.I)
    currency = price = fees = None
    if amount:
        currency, price = amount[1].upper(), Decimal(amount[2])
    elif label := _PRICE_LABEL.search(info):
        currency = (label[1] or "USD").upper()
        price = Decimal(label[2] or label[3])
    elif status.casefold() == "free":
        price = fees = Decimal(0)

    return Offer(
        site=site, url=url, ticket_type="Standard", currency=currency,
        price=price, fees=fees, recorded=row["created_at"].date() if row["created_at"] else None,
    )


def _compare(offers: list[Offer]) -> Comparison:
    category = offers[0].ticket_type
    priced = [offer for offer in offers if offer.price is not None]
    include_fees = all(offer.total is not None for offer in priced)
    mixed_fees = not include_fees and any(offer.fees for offer in priced)
    basis = "total" if include_fees else "listed price"

    def cost(offer: Offer) -> Decimal:
        value = offer.total if offer.total is not None else offer.price
        return value if value is not None else Decimal("Infinity")

    offers.sort(key=lambda offer: (cost(offer), offer.site))
    first = offers[0]
    winner = False
    if not priced:
        note = "Price unavailable. Check the registration site."
    elif len(priced) == 1:
        note = f"One price listed on {first.site}."
    elif mixed_fees:
        note = "Only some sites include fees, so final prices may differ."
    elif cost(first) == cost(offers[1]):
        note = f"Multiple sites share the lowest {basis}."
    else:
        winner = True
        difference = cost(offers[1]) - cost(first)
        currency = first.currency or offers[1].currency
        note = (
            f"Lowest {basis} on {first.site}. "
            f"{currency} {difference:,.2f} less than {offers[1].site}."
        )
    if not include_fees and not mixed_fees:
        note += " Confirm fees at checkout."
    return Comparison(ticket_type=category, offers=offers, recommendation=note, has_winner=winner)


def compare_offers(offers: list[Offer]) -> list[Comparison]:
    """Compare equivalent tickets across distinct sellers. Never convert currencies."""
    by_type = defaultdict(list)
    for offer in offers:
        by_type[offer.ticket_type.casefold()].append(offer)
    results = []
    for category in sorted(by_type, key=lambda key: (key != "standard", key)):
        group = by_type[category]
        currencies = {offer.currency for offer in group if offer.currency}
        default_currency = next(iter(currencies)) if len(currencies) == 1 else None
        by_currency = defaultdict(dict)
        for offer in group:
            sellers = by_currency[offer.currency or default_currency]
            prior = sellers.get(offer.site)
            if prior is None or (offer.recorded or date.min) > (prior.recorded or date.min):
                sellers[offer.site] = offer
        results.extend(_compare(list(sellers.values())) for sellers in by_currency.values())
    return results
