"""
Pricing engine — computes the exact final price for every PricingScenario.

Discount application order:
  1. Platform percentage offer (applied on base_price, capped if applicable).
  2. Coupon discounts (flat + at most one percent, on the original base_price).
  3. Time-based discount (on base_price).
  4. Card discount (on the post-coupon/offer price).
  5. Add delivery fee to get the grand total.
"""

from dataclasses import dataclass

from tools.coupon_engine import PricingScenario
from tools.deal_extractor import ResolvedCoupon
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class PricedScenario:
    """A fully priced scenario with all savings broken down."""

    scenario: PricingScenario

    offer_savings: float        # from platform % offer
    coupon_savings: float       # from applied coupons
    time_savings: float         # from time-slot discount
    card_savings: float         # from credit/debit card
    total_discount: float       # sum of all above
    final_price: float          # what the user actually pays
    original_price: float       # base_price + delivery_fee (no discounts)
    savings_pct: float          # (total_discount / original_price) * 100

    def summary_label(self) -> str:
        parts = []
        if self.scenario.applied_coupons:
            parts.append("coupons: " + ", ".join(self.scenario.applied_coupons))
        if self.scenario.applied_platform_offer:
            parts.append(f"offer: {self.scenario.applied_platform_offer.percent_off:.0f}% OFF")
        if self.scenario.applied_card:
            parts.append(f"card: {self.scenario.applied_card} ({self.scenario.card_discount_pct:.0f}% off)")
        if self.scenario.applied_time_discount_pct:
            parts.append(f"time discount: {self.scenario.applied_time_discount_pct:.0f}% OFF")
        return "; ".join(parts) if parts else "No discounts applied"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _compute_offer_savings(base_price: float, scenario: PricingScenario) -> float:
    """Platform percentage offer savings (with cap if defined)."""
    if not scenario.applied_platform_offer:
        return 0.0
    offer = scenario.applied_platform_offer
    raw = base_price * offer.percent_off / 100.0
    if offer.cap is not None:
        raw = min(raw, offer.cap)
    return raw


def _compute_coupon_savings(
    base_price: float,
    scenario: PricingScenario,
) -> float:
    """
    Flat coupons sum + best single percent coupon (applied on base_price).
    Total capped at base_price.
    """
    # Reconstruct ResolvedCoupon objects from the deal's coupon list
    # We only need code → type/value, which is embedded in the scenario label.
    # Since we stored applied_coupons as codes, we import the catalog here.
    from tools.deal_extractor import _COUPON_CATALOG  # noqa: PLC0415

    flat_total = 0.0
    best_pct = 0.0

    for code in scenario.applied_coupons:
        entry = _COUPON_CATALOG.get(code.upper())
        if not entry:
            continue
        dtype, value = entry
        if dtype == "flat":
            flat_total += value
        elif dtype == "percent":
            if value > best_pct:
                best_pct = value

    pct_savings = base_price * best_pct / 100.0
    return min(flat_total + pct_savings, base_price)


def _compute_time_savings(base_price: float, scenario: PricingScenario) -> float:
    """Time-based discount savings on base_price."""
    if not scenario.applied_time_discount_pct:
        return 0.0
    return base_price * scenario.applied_time_discount_pct / 100.0


def _compute_card_savings(post_discount_price: float, scenario: PricingScenario) -> float:
    """Card discount applied on the price after coupon/offer/time deductions."""
    if not scenario.applied_card or not scenario.card_discount_pct:
        return 0.0
    return post_discount_price * scenario.card_discount_pct / 100.0


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def price_scenario(scenario: PricingScenario) -> PricedScenario:
    """
    Compute all discount amounts and the final price for a single scenario.

    Args:
        scenario: A PricingScenario produced by the coupon engine.

    Returns:
        PricedScenario with full pricing breakdown.
    """
    base = scenario.base_price
    delivery = scenario.delivery_fee
    original_price = base + delivery

    # Step-by-step discount calculation
    offer_sav = _compute_offer_savings(base, scenario)
    coupon_sav = _compute_coupon_savings(base, scenario)
    time_sav = _compute_time_savings(base, scenario)

    # Ensure we never discount below ₹0 on the item price
    post_discount = max(base - offer_sav - coupon_sav - time_sav, 0.0)
    card_sav = _compute_card_savings(post_discount, scenario)
    post_discount = max(post_discount - card_sav, 0.0)

    final_price = post_discount + delivery
    total_discount = offer_sav + coupon_sav + time_sav + card_sav
    savings_pct = (total_discount / original_price * 100.0) if original_price > 0 else 0.0

    return PricedScenario(
        scenario=scenario,
        offer_savings=round(offer_sav, 2),
        coupon_savings=round(coupon_sav, 2),
        time_savings=round(time_sav, 2),
        card_savings=round(card_sav, 2),
        total_discount=round(total_discount, 2),
        final_price=round(final_price, 2),
        original_price=round(original_price, 2),
        savings_pct=round(savings_pct, 1),
    )


def price_all_scenarios(scenarios: list[PricingScenario]) -> list[PricedScenario]:
    """
    Price every scenario in the list.

    Args:
        scenarios: All PricingScenario objects from the coupon engine.

    Returns:
        List of PricedScenario objects, sorted by final_price ascending.
    """
    logger.info("Pricing %d scenario(s)…", len(scenarios))

    priced: list[PricedScenario] = [price_scenario(s) for s in scenarios]
    priced.sort(key=lambda p: p.final_price)

    if priced:
        best = priced[0]
        logger.info(
            "Cheapest scenario: %s → final ₹%.0f (saves ₹%.0f / %.1f%%)",
            best.scenario.platform,
            best.final_price,
            best.total_discount,
            best.savings_pct,
        )

    return priced
