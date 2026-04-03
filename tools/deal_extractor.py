"""
Deal extractor — cleans and standardises raw platform listings into structured deals.

Parses free-text offer strings, resolves coupon types, and attaches
any active time-based discount to each deal.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from tools.search_tool import PlatformListing
from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

_COUPON_CATALOG: dict[str, tuple[str, float]] = {
    # code → (type, value)   type: "flat" | "percent"
    "SAVE100": ("flat", 100.0),
    "FLAT50": ("flat", 50.0),
    "NEWUSER200": ("flat", 200.0),
    "WEEKEND20": ("percent", 20.0),
    "ZOM50": ("flat", 50.0),
    "ZOM100": ("flat", 100.0),
    "FIRST200": ("flat", 200.0),
    "GOLD25": ("percent", 25.0),
    "DINE25": ("percent", 25.0),
    "DINE30": ("percent", 30.0),
    "WEEKDAY20": ("percent", 20.0),
    "MP20": ("percent", 20.0),
    "MP30": ("percent", 30.0),
    "MPNEW50": ("flat", 50.0),
}

# Some coupons cannot stack with each other (mutually exclusive groups)
_EXCLUSIVE_GROUPS: list[frozenset[str]] = [
    frozenset({"NEWUSER200", "FIRST200", "MPNEW50"}),  # new-user codes
    frozenset({"WEEKEND20", "WEEKDAY20"}),             # day-specific codes
]


@dataclass
class ResolvedCoupon:
    """A coupon with its resolved discount type and value."""

    code: str
    discount_type: str   # "flat" | "percent"
    discount_value: float


@dataclass
class ParsedOffer:
    """A parsed platform-level percentage offer."""

    description: str
    percent_off: float
    cap: Optional[float] = None  # maximum savings cap in INR


@dataclass
class ExtractedDeal:
    """Fully cleaned deal ready for the coupon and pricing engines."""

    platform: str
    listing_type: str          # "delivery" | "dine-in"
    base_price: float
    delivery_fee: float
    min_order: float
    rating: float
    eta_minutes: int
    resolved_coupons: list[ResolvedCoupon]
    parsed_offers: list[ParsedOffer]
    card_offers: dict[str, float]       # card → % off
    active_time_discount: Optional[float]  # % off if within a time slot
    exclusive_groups: list[frozenset[str]]  # coupon exclusivity rules

    def to_dict(self) -> dict:
        return {
            "platform": self.platform,
            "listing_type": self.listing_type,
            "base_price": self.base_price,
            "delivery_fee": self.delivery_fee,
            "min_order": self.min_order,
            "rating": self.rating,
            "eta_minutes": self.eta_minutes,
            "resolved_coupons": [
                {"code": c.code, "type": c.discount_type, "value": c.discount_value}
                for c in self.resolved_coupons
            ],
            "parsed_offers": [
                {"description": o.description, "percent_off": o.percent_off, "cap": o.cap}
                for o in self.parsed_offers
            ],
            "card_offers": self.card_offers,
            "active_time_discount": self.active_time_discount,
        }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_HOUR_NOW = datetime.now().hour


def _resolve_coupon(code: str) -> Optional[ResolvedCoupon]:
    """Look up a coupon code and return its resolved form, or None if unknown."""
    entry = _COUPON_CATALOG.get(code.upper())
    if not entry:
        logger.debug("Unknown coupon code '%s' — skipping.", code)
        return None
    discount_type, value = entry
    return ResolvedCoupon(code=code.upper(), discount_type=discount_type, discount_value=value)


def _parse_offer_string(offer: str) -> Optional[ParsedOffer]:
    """
    Parse a free-text offer string into a structured ParsedOffer.

    Handles patterns like:
      - "20% OFF up to ₹100"
      - "25% OFF (Zomato Gold)"
      - "Free delivery on orders above ₹299"  → ignored (handled separately)
    """
    # Match "N% OFF [up to ₹M]"
    percent_match = re.search(r"(\d+(?:\.\d+)?)\s*%\s*OFF", offer, re.IGNORECASE)
    cap_match = re.search(r"up\s+to\s+[₹₨]?\s*(\d+(?:\.\d+)?)", offer, re.IGNORECASE)

    if percent_match:
        percent = float(percent_match.group(1))
        cap = float(cap_match.group(1)) if cap_match else None
        return ParsedOffer(description=offer.strip(), percent_off=percent, cap=cap)

    return None


def _active_time_discount(time_based_offers: dict[str, float]) -> Optional[float]:
    """Return the time-based discount percentage active right now, if any."""
    slot = (
        "lunch" if 12 <= _HOUR_NOW < 15
        else "dinner" if 19 <= _HOUR_NOW < 22
        else None
    )
    if slot and slot in time_based_offers:
        discount = time_based_offers[slot]
        logger.debug("Active time slot '%s' → %.0f%% off", slot, discount)
        return discount
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def extract_deals(listings: list[PlatformListing]) -> list[ExtractedDeal]:
    """
    Transform a list of raw PlatformListings into cleaned ExtractedDeals.

    Args:
        listings: Raw listings returned by search_tool.search_restaurant.

    Returns:
        List of ExtractedDeal objects ready for the coupon engine.

    Raises:
        ValueError: If listings list is empty.
    """
    if not listings:
        raise ValueError("No listings to extract deals from.")

    logger.info("Extracting deals from %d platform listing(s)…", len(listings))
    extracted: list[ExtractedDeal] = []

    for lst in listings:
        logger.debug("Processing listing: %s", lst.platform)

        # Resolve coupons
        resolved_coupons: list[ResolvedCoupon] = []
        for code in lst.available_coupons:
            resolved = _resolve_coupon(code)
            if resolved:
                resolved_coupons.append(resolved)

        # Parse platform offers
        parsed_offers: list[ParsedOffer] = []
        for offer_str in lst.offers:
            parsed = _parse_offer_string(offer_str)
            if parsed:
                parsed_offers.append(parsed)

        # Time-based discount
        active_time = _active_time_discount(lst.time_based_offers)

        deal = ExtractedDeal(
            platform=lst.platform,
            listing_type=lst.type,
            base_price=lst.base_price,
            delivery_fee=lst.delivery_fee,
            min_order=lst.min_order,
            rating=lst.rating,
            eta_minutes=lst.eta_minutes,
            resolved_coupons=resolved_coupons,
            parsed_offers=parsed_offers,
            card_offers=lst.card_offers,
            active_time_discount=active_time,
            exclusive_groups=_EXCLUSIVE_GROUPS,
        )

        logger.info(
            "%-10s | coupons=%d | offers=%d | card_offers=%d | time_discount=%s%%",
            lst.platform,
            len(resolved_coupons),
            len(parsed_offers),
            len(lst.card_offers),
            str(active_time) if active_time else "None",
        )
        extracted.append(deal)

    return extracted
