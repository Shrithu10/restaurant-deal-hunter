"""
Search tool — fetches (simulated) restaurant data from multiple food platforms.

Supported platforms: Swiggy, Zomato, Dineout, MagicPin.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class PlatformListing:
    """Structured representation of a restaurant listing on a single platform."""

    platform: str
    base_price: float
    delivery_fee: float
    available_coupons: list[str]
    offers: list[str]
    type: str  # "delivery" | "dine-in"
    min_order: float = 0.0
    rating: float = 0.0
    eta_minutes: int = 0
    card_offers: dict[str, float] = field(default_factory=dict)  # card → % discount
    time_based_offers: dict[str, float] = field(default_factory=dict)  # slot → % off

    def to_dict(self) -> dict:
        return {
            "platform": self.platform,
            "base_price": self.base_price,
            "delivery_fee": self.delivery_fee,
            "available_coupons": self.available_coupons,
            "offers": self.offers,
            "type": self.type,
            "min_order": self.min_order,
            "rating": self.rating,
            "eta_minutes": self.eta_minutes,
            "card_offers": self.card_offers,
            "time_based_offers": self.time_based_offers,
        }


# ---------------------------------------------------------------------------
# Simulated platform datasets
# ---------------------------------------------------------------------------

_PLATFORM_TEMPLATES: dict[str, dict] = {
    "Swiggy": {
        "type": "delivery",
        "delivery_fee_range": (0, 60),
        "coupon_pool": [
            ("SAVE100", "flat100"),
            ("FLAT50", "flat50"),
            ("NEWUSER200", "flat200"),
            ("WEEKEND20", "percent20"),
        ],
        "offer_pool": ["20% OFF up to ₹100", "Free delivery on orders above ₹299"],
        "card_offers": {
            "HDFC": 10.0,
            "ICICI": 5.0,
            "Axis": 7.5,
        },
        "time_based_offers": {
            "lunch": 15.0,   # 12:00–15:00
            "dinner": 10.0,  # 19:00–22:00
        },
        "min_order": 149.0,
        "rating_range": (3.8, 4.8),
        "eta_range": (25, 55),
    },
    "Zomato": {
        "type": "delivery",
        "delivery_fee_range": (0, 50),
        "coupon_pool": [
            ("ZOM50", "flat50"),
            ("ZOM100", "flat100"),
            ("FIRST200", "flat200"),
            ("GOLD25", "percent25"),
        ],
        "offer_pool": ["25% OFF (Zomato Gold)", "Free delivery for Gold members"],
        "card_offers": {
            "HDFC": 15.0,
            "SBI": 10.0,
            "Kotak": 5.0,
        },
        "time_based_offers": {
            "lunch": 20.0,
            "dinner": 12.0,
        },
        "min_order": 99.0,
        "rating_range": (3.5, 4.9),
        "eta_range": (20, 50),
    },
    "Dineout": {
        "type": "dine-in",
        "delivery_fee_range": (0, 0),
        "coupon_pool": [
            ("DINE25", "percent25"),
            ("DINE30", "percent30"),
            ("WEEKDAY20", "percent20"),
        ],
        "offer_pool": ["25% OFF on dine-in", "Complimentary dessert on 2+ guests"],
        "card_offers": {
            "AMEX": 10.0,
            "HDFC": 5.0,
        },
        "time_based_offers": {
            "lunch": 30.0,
            "dinner": 20.0,
        },
        "min_order": 0.0,
        "rating_range": (3.7, 4.7),
        "eta_range": (0, 0),
    },
    "MagicPin": {
        "type": "dine-in",
        "delivery_fee_range": (0, 0),
        "coupon_pool": [
            ("MP20", "percent20"),
            ("MP30", "percent30"),
            ("MPNEW50", "flat50"),
        ],
        "offer_pool": ["20% cashback via MagicPin wallet", "30% OFF on first visit"],
        "card_offers": {
            "Paytm": 5.0,
            "HDFC": 8.0,
        },
        "time_based_offers": {
            "lunch": 25.0,
            "dinner": 15.0,
        },
        "min_order": 0.0,
        "rating_range": (3.5, 4.6),
        "eta_range": (0, 0),
    },
}

# Determine which time slot we're currently in
_HOUR_NOW = datetime.now().hour
_CURRENT_SLOT: Optional[str] = (
    "lunch" if 12 <= _HOUR_NOW < 15
    else "dinner" if 19 <= _HOUR_NOW < 22
    else None
)


def _simulate_listing(
    platform: str,
    template: dict,
    base_price: float,
    user_cards: list[str],
) -> PlatformListing:
    """Build a simulated PlatformListing from a template."""
    rng = random.Random(hash(platform + str(base_price)))

    delivery_low, delivery_high = template["delivery_fee_range"]
    delivery_fee = (
        float(rng.randint(delivery_low, delivery_high))
        if delivery_low < delivery_high
        else 0.0
    )

    # Pick 1-3 random coupons from pool
    num_coupons = rng.randint(1, min(3, len(template["coupon_pool"])))
    selected_coupons = rng.sample(template["coupon_pool"], num_coupons)
    coupon_codes = [code for code, _ in selected_coupons]

    # Filter card offers to only those the user has
    all_card_offers: dict[str, float] = template.get("card_offers", {})
    relevant_card_offers = (
        {card: disc for card, disc in all_card_offers.items() if card in user_cards}
        if user_cards
        else {}
    )

    rating = round(rng.uniform(*template["rating_range"]), 1)
    eta_low, eta_high = template["eta_range"]
    eta = rng.randint(eta_low, eta_high) if eta_low < eta_high else 0

    return PlatformListing(
        platform=platform,
        base_price=base_price,
        delivery_fee=delivery_fee,
        available_coupons=coupon_codes,
        offers=template["offer_pool"],
        type=template["type"],
        min_order=template["min_order"],
        rating=rating,
        eta_minutes=eta,
        card_offers=relevant_card_offers,
        time_based_offers=template.get("time_based_offers", {}),
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def search_restaurant(
    restaurant_name: str,
    city: Optional[str] = None,
    user_cards: Optional[list[str]] = None,
    order_type: Optional[str] = None,  # "delivery" | "dine-in" | None (both)
) -> list[PlatformListing]:
    """
    Search for the given restaurant across all supported platforms.

    Args:
        restaurant_name: Name of the restaurant to look up.
        city: Optional city for location-aware results.
        user_cards: Credit/debit cards the user holds (for card-specific offers).
        order_type: Filter by order type. None returns all platforms.

    Returns:
        List of PlatformListing objects, one per platform found.

    Raises:
        ValueError: If restaurant_name is empty.
    """
    if not restaurant_name or not restaurant_name.strip():
        raise ValueError("Restaurant name must not be empty.")

    user_cards = [c.upper() for c in (user_cards or [])]
    city_tag = f" in {city}" if city else ""
    logger.info("Searching for '%s'%s across platforms…", restaurant_name, city_tag)

    # Simulate a consistent base price anchored to the restaurant name
    base_seed = sum(ord(c) for c in restaurant_name.lower()) % 400 + 300  # 300–699
    base_price = float(base_seed)

    listings: list[PlatformListing] = []

    for platform, template in _PLATFORM_TEMPLATES.items():
        # Apply order_type filter
        if order_type and template["type"] != order_type:
            logger.debug("Skipping %s (type mismatch: %s)", platform, template["type"])
            continue

        listing = _simulate_listing(platform, template, base_price, user_cards)
        listings.append(listing)
        logger.info(
            "Found on %-10s | base=₹%.0f | fee=₹%.0f | coupons=%s | type=%s",
            platform,
            listing.base_price,
            listing.delivery_fee,
            listing.available_coupons,
            listing.type,
        )

    if not listings:
        logger.warning(
            "No listings found for '%s' with the given filters.", restaurant_name
        )

    return listings
