"""
Decision engine — selects the best pricing scenario and produces the
final structured recommendation, including top alternatives and a verdict.
"""

from dataclasses import dataclass, field
from typing import Optional

from tools.pricing_engine import PricedScenario
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class AlternativeOption:
    """A runner-up option shown alongside the best recommendation."""

    rank: int
    platform: str
    listing_type: str
    final_price: float
    original_price: float
    total_discount: float
    savings_pct: float
    steps: list[str]
    rating: float
    eta_minutes: int


@dataclass
class Recommendation:
    """Complete decision output returned to the controller."""

    restaurant_name: str
    best_platform: str
    best_listing_type: str
    best_final_price: float
    best_original_price: float
    best_total_discount: float
    best_savings_pct: float
    best_steps: list[str]
    best_rating: float
    best_eta_minutes: int

    alternatives: list[AlternativeOption] = field(default_factory=list)
    verdict: str = ""
    user_preference_note: str = ""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_steps(ps: PricedScenario) -> list[str]:
    """Convert a priced scenario into human-readable action steps."""
    steps: list[str] = []
    s = ps.scenario

    if s.applied_platform_offer:
        steps.append(
            f"Platform offer applied: {s.applied_platform_offer.description} "
            f"(saves ₹{ps.offer_savings:.0f})"
        )
    for code in s.applied_coupons:
        steps.append(f"Apply coupon: {code}")
    if ps.coupon_savings:
        steps.append(f"Coupon savings: ₹{ps.coupon_savings:.0f}")
    if s.applied_card:
        steps.append(
            f"Pay with {s.applied_card} card "
            f"({s.card_discount_pct:.0f}% off → saves ₹{ps.card_savings:.0f})"
        )
    if s.applied_time_discount_pct:
        steps.append(
            f"Time-slot discount active: {s.applied_time_discount_pct:.0f}% OFF "
            f"(saves ₹{ps.time_savings:.0f})"
        )
    if not steps:
        steps.append("No special discounts — standard pricing applies.")

    if s.delivery_fee:
        steps.append(f"Delivery fee: ₹{s.delivery_fee:.0f}")

    return steps


def _deduplicate_by_platform(priced: list[PricedScenario]) -> list[PricedScenario]:
    """Keep only the best (lowest final price) scenario per platform."""
    seen: dict[str, PricedScenario] = {}
    for ps in priced:
        key = ps.scenario.platform
        if key not in seen or ps.final_price < seen[key].final_price:
            seen[key] = ps
    return sorted(seen.values(), key=lambda p: p.final_price)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def select_best(
    restaurant_name: str,
    priced_scenarios: list[PricedScenario],
    user_preference: Optional[str] = None,  # "delivery" | "dine-in" | None
    top_n_alternatives: int = 2,
) -> Recommendation:
    """
    Select the best option and build a full Recommendation.

    Args:
        restaurant_name: Used for display in the recommendation.
        priced_scenarios: All priced scenarios, sorted cheapest first.
        user_preference: Optional filter — show preference-matched option first.
        top_n_alternatives: How many runner-ups to include.

    Returns:
        A Recommendation dataclass with best option, alternatives, and verdict.

    Raises:
        ValueError: If priced_scenarios is empty.
    """
    if not priced_scenarios:
        raise ValueError("No priced scenarios to evaluate.")

    logger.info(
        "Selecting best option from %d scenario(s) (preference=%s)…",
        len(priced_scenarios),
        user_preference or "any",
    )

    # Deduplicate: one best scenario per platform
    best_per_platform = _deduplicate_by_platform(priced_scenarios)

    # Apply user preference filter (soft — fall back to global best if no match)
    preference_note = ""
    filtered = best_per_platform
    if user_preference:
        preferred = [
            p for p in best_per_platform
            if p.scenario.listing_type == user_preference
        ]
        if preferred:
            filtered = preferred
            preference_note = f"Filtered to '{user_preference}' options per your preference."
        else:
            preference_note = (
                f"No '{user_preference}' options found — showing overall best."
            )
            logger.warning(preference_note)

    best = filtered[0]
    alternatives_raw = filtered[1: top_n_alternatives + 1]

    logger.info(
        "Best: %-10s | final ₹%.0f | saves ₹%.0f (%.1f%%)",
        best.scenario.platform,
        best.final_price,
        best.total_discount,
        best.savings_pct,
    )

    alternatives: list[AlternativeOption] = []
    for rank, alt in enumerate(alternatives_raw, start=1):
        alternatives.append(
            AlternativeOption(
                rank=rank,
                platform=alt.scenario.platform,
                listing_type=alt.scenario.listing_type,
                final_price=alt.final_price,
                original_price=alt.original_price,
                total_discount=alt.total_discount,
                savings_pct=alt.savings_pct,
                steps=_build_steps(alt),
                rating=alt.scenario.rating,
                eta_minutes=alt.scenario.eta_minutes,
            )
        )

    # Verdict: compare best vs next alternative
    verdict = ""
    if alternatives:
        diff = alternatives[0].final_price - best.final_price
        if diff > 0:
            verdict = (
                f"Ordering via {best.scenario.platform} is cheaper by "
                f"₹{diff:.0f} compared to {alternatives[0].platform}."
            )
        else:
            verdict = (
                f"Both {best.scenario.platform} and {alternatives[0].platform} "
                f"offer similar pricing — choose based on convenience."
            )
    else:
        verdict = f"{best.scenario.platform} is the only available option."

    return Recommendation(
        restaurant_name=restaurant_name,
        best_platform=best.scenario.platform,
        best_listing_type=best.scenario.listing_type,
        best_final_price=best.final_price,
        best_original_price=best.original_price,
        best_total_discount=best.total_discount,
        best_savings_pct=best.savings_pct,
        best_steps=_build_steps(best),
        best_rating=best.scenario.rating,
        best_eta_minutes=best.scenario.eta_minutes,
        alternatives=alternatives,
        verdict=verdict,
        user_preference_note=preference_note,
    )
