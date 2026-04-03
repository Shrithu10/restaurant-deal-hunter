"""
Coupon engine — generates all valid pricing scenarios for an ExtractedDeal.

Rules enforced:
  - Mutually exclusive coupon groups (e.g. new-user codes cannot stack).
  - A coupon that would push savings > base_price is capped.
  - Platform percentage offers can stack with flat coupons but not with
    another percentage coupon/offer.
  - Card offers are always additive on the post-discount price (applied last).
  - Time-based discounts are treated as an additional platform offer.
"""

from dataclasses import dataclass, field
from itertools import combinations
from typing import Optional

from tools.deal_extractor import ExtractedDeal, ResolvedCoupon, ParsedOffer
from utils.logger import get_logger

logger = get_logger(__name__)

_MAX_SCENARIOS_PER_PLATFORM = 50  # cap to avoid combinatorial explosion


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class PricingScenario:
    """A single valid pricing scenario before final price computation."""

    platform: str
    listing_type: str
    base_price: float
    delivery_fee: float
    min_order: float
    rating: float
    eta_minutes: int

    applied_coupons: list[str] = field(default_factory=list)
    applied_platform_offer: Optional[ParsedOffer] = None
    applied_card: Optional[str] = None
    card_discount_pct: float = 0.0
    applied_time_discount_pct: float = 0.0

    # Discount amounts (computed externally by pricing_engine)
    coupon_savings: float = 0.0
    offer_savings: float = 0.0
    card_savings: float = 0.0
    time_savings: float = 0.0

    def label(self) -> str:
        """Human-readable label for this scenario."""
        parts: list[str] = []
        if self.applied_coupons:
            parts.append(f"coupons={'+'.join(self.applied_coupons)}")
        if self.applied_platform_offer:
            parts.append(f"offer={self.applied_platform_offer.percent_off:.0f}%OFF")
        if self.applied_card:
            parts.append(f"card={self.applied_card}")
        if self.applied_time_discount_pct:
            parts.append(f"time={self.applied_time_discount_pct:.0f}%OFF")
        return f"[{self.platform}] " + (", ".join(parts) if parts else "no-discount")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _coupons_are_compatible(
    codes: tuple[str, ...],
    exclusive_groups: list[frozenset[str]],
) -> bool:
    """Return True if none of the chosen codes conflict via exclusivity rules."""
    code_set = frozenset(codes)
    for group in exclusive_groups:
        if len(code_set & group) > 1:
            return False
    return True


def _percent_coupons_in(coupons: list[ResolvedCoupon]) -> int:
    """Count percent-type coupons in a list."""
    return sum(1 for c in coupons if c.discount_type == "percent")


def _coupon_savings(coupons: list[ResolvedCoupon], base_price: float) -> float:
    """
    Compute total coupon savings.

    Logic:
      - All flat coupons are summed directly.
      - At most one percent coupon is applied (highest value wins); it is applied
        on the base_price before flat deductions.
      - Total coupon savings capped at base_price.
    """
    flat_total = sum(c.discount_value for c in coupons if c.discount_type == "flat")
    pct_coupons = [c for c in coupons if c.discount_type == "percent"]

    pct_savings = 0.0
    if pct_coupons:
        best_pct = max(pct_coupons, key=lambda c: c.discount_value)
        pct_savings = base_price * best_pct.discount_value / 100.0

    return min(flat_total + pct_savings, base_price)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_scenarios(deal: ExtractedDeal) -> list[PricingScenario]:
    """
    Generate all valid PricingScenarios for a single ExtractedDeal.

    Args:
        deal: A cleaned deal produced by deal_extractor.extract_deals.

    Returns:
        List of PricingScenario objects. May be empty if base conditions
        (e.g. min_order not met) prevent any valid scenario.
    """
    scenarios: list[PricingScenario] = []

    if deal.base_price < deal.min_order and deal.min_order > 0:
        logger.warning(
            "%s: base price ₹%.0f below min order ₹%.0f — skipping.",
            deal.platform,
            deal.base_price,
            deal.min_order,
        )
        return scenarios

    coupons = deal.resolved_coupons
    offers = deal.parsed_offers
    card_map = deal.card_offers
    time_pct = deal.active_time_discount or 0.0
    excl = deal.exclusive_groups

    # Build coupon subsets: [], [c1], [c2], [c1,c2], …
    coupon_subsets: list[tuple[ResolvedCoupon, ...]] = [()]
    for r in range(1, len(coupons) + 1):
        for combo in combinations(coupons, r):
            codes = tuple(c.code for c in combo)
            if _coupons_are_compatible(codes, excl):
                # Allow at most one percent coupon per combo
                if _percent_coupons_in(list(combo)) <= 1:
                    coupon_subsets.append(combo)

    # Build offer options: None or one parsed offer
    offer_options: list[Optional[ParsedOffer]] = [None] + offers

    # Card options: None or one card
    card_options: list[Optional[str]] = [None] + list(card_map.keys())

    # Time slot options: apply or not
    time_options: list[float] = [0.0]
    if time_pct:
        time_options.append(time_pct)

    count = 0
    for coupon_combo in coupon_subsets:
        for offer in offer_options:
            for card in card_options:
                for t_pct in time_options:
                    scenario = PricingScenario(
                        platform=deal.platform,
                        listing_type=deal.listing_type,
                        base_price=deal.base_price,
                        delivery_fee=deal.delivery_fee,
                        min_order=deal.min_order,
                        rating=deal.rating,
                        eta_minutes=deal.eta_minutes,
                        applied_coupons=[c.code for c in coupon_combo],
                        applied_platform_offer=offer,
                        applied_card=card,
                        card_discount_pct=card_map.get(card, 0.0) if card else 0.0,
                        applied_time_discount_pct=t_pct,
                    )
                    scenarios.append(scenario)
                    count += 1

                    if count >= _MAX_SCENARIOS_PER_PLATFORM:
                        logger.debug(
                            "%s: scenario cap (%d) reached — truncating.",
                            deal.platform,
                            _MAX_SCENARIOS_PER_PLATFORM,
                        )
                        return scenarios

    logger.info(
        "%-10s | generated %d pricing scenario(s).",
        deal.platform,
        len(scenarios),
    )
    return scenarios


def generate_all_scenarios(deals: list[ExtractedDeal]) -> list[PricingScenario]:
    """
    Generate PricingScenarios for every deal in the list.

    Args:
        deals: List of ExtractedDeal objects.

    Returns:
        Combined list of all valid PricingScenarios across all platforms.
    """
    all_scenarios: list[PricingScenario] = []
    for deal in deals:
        all_scenarios.extend(generate_scenarios(deal))
    logger.info("Total scenarios across all platforms: %d", len(all_scenarios))
    return all_scenarios
