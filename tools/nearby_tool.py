"""
Nearby restaurant suggestion tool.

Simulates a geo-aware restaurant database and returns nearby restaurants
with their pre-computed best deal across all platforms.
Coordinates are real city-center lat/lng values for accurate map rendering.
"""

import math
import random
from dataclasses import dataclass
from typing import Optional

from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# City coordinate seeds
# ---------------------------------------------------------------------------

_CITY_COORDS: dict[str, tuple[float, float]] = {
    "bangalore": (12.9716, 77.5946),
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
    "kolkata": (22.5726, 88.3639),
    "ahmedabad": (23.0225, 72.5714),
    "jaipur": (26.9124, 75.7873),
    "default": (12.9716, 77.5946),  # fallback: Bangalore
}

# ---------------------------------------------------------------------------
# Restaurant name seeds per cuisine category
# ---------------------------------------------------------------------------

_RESTAURANT_SEEDS: list[dict] = [
    {"name": "Truffles", "cuisine": "Continental", "price_tier": 500},
    {"name": "Barbeque Nation", "cuisine": "BBQ", "price_tier": 700},
    {"name": "Social", "cuisine": "Multi-Cuisine", "price_tier": 600},
    {"name": "The Fatty Bao", "cuisine": "Asian", "price_tier": 550},
    {"name": "Toit Brewpub", "cuisine": "Continental", "price_tier": 650},
    {"name": "MTR", "cuisine": "South Indian", "price_tier": 300},
    {"name": "Chinita", "cuisine": "Mexican", "price_tier": 450},
    {"name": "Byg Brewski", "cuisine": "Continental", "price_tier": 700},
    {"name": "Nagarjuna", "cuisine": "South Indian", "price_tier": 350},
    {"name": "Adyar Ananda Bhavan", "cuisine": "South Indian", "price_tier": 250},
    {"name": "Punjabi Tadka", "cuisine": "North Indian", "price_tier": 400},
    {"name": "Momo Cafe", "cuisine": "Continental", "price_tier": 480},
    {"name": "Flechazo", "cuisine": "Spanish", "price_tier": 600},
    {"name": "The Humming Tree", "cuisine": "Continental", "price_tier": 550},
    {"name": "Shivaji Military Hotel", "cuisine": "South Indian", "price_tier": 200},
    {"name": "Glen's Bakehouse", "cuisine": "Bakery", "price_tier": 350},
    {"name": "Corner House Ice Cream", "cuisine": "Desserts", "price_tier": 280},
    {"name": "Koshy's", "cuisine": "Continental", "price_tier": 400},
    {"name": "Airlines Hotel", "cuisine": "South Indian", "price_tier": 300},
    {"name": "Meghana Foods", "cuisine": "Biryani", "price_tier": 350},
    {"name": "Empire Restaurant", "cuisine": "Biryani", "price_tier": 380},
    {"name": "Mainland China", "cuisine": "Chinese", "price_tier": 600},
    {"name": "Nasi & Mee", "cuisine": "Asian", "price_tier": 480},
    {"name": "Smoke House Deli", "cuisine": "Continental", "price_tier": 550},
    {"name": "Bob's Bar", "cuisine": "Continental", "price_tier": 500},
]

_PLATFORMS = ["Swiggy", "Zomato", "Dineout", "MagicPin"]
_PLATFORM_COLORS = {
    "Swiggy": "#FF5722",
    "Zomato": "#E23744",
    "Dineout": "#1A73E8",
    "MagicPin": "#7C4DFF",
}


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class PlatformDeal:
    platform: str
    original_price: float
    final_price: float
    savings_pct: float
    top_coupon: Optional[str]
    order_type: str
    color: str


@dataclass
class NearbyRestaurant:
    name: str
    cuisine: str
    lat: float
    lng: float
    distance_km: float
    rating: float
    best_deal: PlatformDeal
    all_platform_deals: list[PlatformDeal]
    price_tier: float


# ---------------------------------------------------------------------------
# Simulation helpers
# ---------------------------------------------------------------------------

_COUPONS_BY_PLATFORM = {
    "Swiggy": ["SAVE100", "FLAT50", "WEEKEND20"],
    "Zomato": ["ZOM100", "GOLD25", "FIRST200"],
    "Dineout": ["DINE30", "DINE25"],
    "MagicPin": ["MP30", "MP20"],
}

_DISCOUNT_CATALOG = {
    "SAVE100": ("flat", 100),
    "FLAT50": ("flat", 50),
    "WEEKEND20": ("pct", 20),
    "ZOM100": ("flat", 100),
    "GOLD25": ("pct", 25),
    "FIRST200": ("flat", 200),
    "DINE30": ("pct", 30),
    "DINE25": ("pct", 25),
    "MP30": ("pct", 30),
    "MP20": ("pct", 20),
}


def _best_deal_for(platform: str, base_price: float, rng: random.Random) -> PlatformDeal:
    coupons = _COUPONS_BY_PLATFORM[platform]
    coupon = rng.choice(coupons)
    dtype, val = _DISCOUNT_CATALOG[coupon]
    delivery_fee = rng.choice([0, 20, 30, 40, 49]) if platform in ("Swiggy", "Zomato") else 0
    order_type = "delivery" if platform in ("Swiggy", "Zomato") else "dine-in"

    if dtype == "flat":
        savings = min(val, base_price)
    else:
        savings = base_price * val / 100

    # Platform base % offer on top
    platform_pct = {"Swiggy": 0.20, "Zomato": 0.25, "Dineout": 0.30, "MagicPin": 0.20}[platform]
    offer_savings = min(base_price * platform_pct, 100)
    total_savings = min(savings + offer_savings, base_price)

    original = base_price + delivery_fee
    final = max(base_price - total_savings, 0) + delivery_fee
    savings_pct = round(total_savings / original * 100, 1)

    return PlatformDeal(
        platform=platform,
        original_price=round(original, 0),
        final_price=round(final, 0),
        savings_pct=savings_pct,
        top_coupon=coupon,
        order_type=order_type,
        color=_PLATFORM_COLORS[platform],
    )


def _rand_offset(rng: random.Random, radius_km: float = 5.0) -> tuple[float, float]:
    """Random lat/lng offset within radius_km."""
    # 1 deg lat ≈ 111 km
    d_lat = rng.uniform(-radius_km / 111, radius_km / 111)
    d_lng = rng.uniform(-radius_km / 111, radius_km / 111)
    return d_lat, d_lng


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance in km between two coordinates."""
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def get_nearby_restaurants(
    city: Optional[str] = None,
    target_restaurant: Optional[str] = None,
    count: int = 12,
) -> list[NearbyRestaurant]:
    """
    Return a list of nearby restaurants with best platform deals.

    Args:
        city: City name for coordinates.
        target_restaurant: Used as RNG seed for consistent results.
        count: Number of nearby restaurants to return.

    Returns:
        List of NearbyRestaurant sorted by distance.
    """
    city_key = (city or "").lower().strip()
    center_lat, center_lng = _CITY_COORDS.get(city_key, _CITY_COORDS["default"])
    seed = hash(f"{target_restaurant or ''}{city or ''}")

    logger.info(
        "Building nearby suggestions for '%s' in %s (center: %.4f, %.4f)",
        target_restaurant or "any",
        city or "default city",
        center_lat,
        center_lng,
    )

    nearby: list[NearbyRestaurant] = []
    seen_names = {(target_restaurant or "").lower()}

    pool = _RESTAURANT_SEEDS.copy()
    rng = random.Random(seed)
    rng.shuffle(pool)

    for seed_data in pool:
        if len(nearby) >= count:
            break
        name = seed_data["name"]
        if name.lower() in seen_names:
            continue
        seen_names.add(name.lower())

        rng2 = random.Random(hash(name + (city or "")))
        d_lat, d_lng = _rand_offset(rng2, radius_km=rng2.uniform(0.3, 5.0))
        lat = center_lat + d_lat
        lng = center_lng + d_lng
        distance = round(_haversine(center_lat, center_lng, lat, lng), 2)

        base_price = seed_data["price_tier"] * rng2.uniform(0.8, 1.2)
        all_deals = [_best_deal_for(p, base_price, rng2) for p in _PLATFORMS]
        best_deal = min(all_deals, key=lambda d: d.final_price)
        rating = round(rng2.uniform(3.5, 4.9), 1)

        nearby.append(NearbyRestaurant(
            name=name,
            cuisine=seed_data["cuisine"],
            lat=round(lat, 6),
            lng=round(lng, 6),
            distance_km=distance,
            rating=rating,
            best_deal=best_deal,
            all_platform_deals=all_deals,
            price_tier=round(base_price, 0),
        ))

    nearby.sort(key=lambda r: r.distance_km)
    logger.info("Returning %d nearby restaurants", len(nearby))
    return nearby
