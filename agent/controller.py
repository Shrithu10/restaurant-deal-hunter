"""
Agent controller — orchestrates the full deal-hunting pipeline.

Flow:
  Step 1 → search_tool      : fetch listings from all platforms
  Step 2 → deal_extractor   : clean and normalise raw data
  Step 3 → coupon_engine    : generate all valid pricing scenarios
  Step 4 → pricing_engine   : calculate exact final prices
  Step 5 → decision_engine  : pick best option + alternatives
  Step 6 → format & return  : produce the final human-readable result
"""

from dataclasses import dataclass
from typing import Optional

from tools.search_tool import search_restaurant
from tools.deal_extractor import extract_deals
from tools.coupon_engine import generate_all_scenarios
from tools.pricing_engine import price_all_scenarios
from tools.decision_engine import select_best, Recommendation
from utils.logger import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class AgentInput:
    """All inputs the agent needs to run a full deal-hunt."""

    restaurant_name: str
    city: Optional[str] = None
    order_type: Optional[str] = None      # "delivery" | "dine-in" | None (both)
    user_cards: Optional[list[str]] = None
    debug: bool = False


@dataclass
class AgentResult:
    """Structured result returned by the controller."""

    success: bool
    recommendation: Optional[Recommendation] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Controller
# ---------------------------------------------------------------------------


class DealHunterController:
    """
    Orchestrates the Restaurant Deal Hunter pipeline.

    Usage:
        controller = DealHunterController()
        result = controller.run(AgentInput(restaurant_name="Truffles", city="Bangalore"))
    """

    def run(self, agent_input: AgentInput) -> AgentResult:
        """
        Execute the complete deal-hunting pipeline.

        Args:
            agent_input: User-supplied parameters.

        Returns:
            AgentResult with a Recommendation on success or an error message.
        """
        logger.info("=" * 60)
        logger.info("RESTAURANT DEAL HUNTER — starting pipeline")
        logger.info("Restaurant : %s", agent_input.restaurant_name)
        logger.info("City       : %s", agent_input.city or "Not specified")
        logger.info("Order type : %s", agent_input.order_type or "Any")
        logger.info("Cards      : %s", ", ".join(agent_input.user_cards or []) or "None")
        logger.info("=" * 60)

        try:
            # ── Step 1: Search ──────────────────────────────────────────────
            logger.info("[Step 1/5] Searching platforms…")
            listings = search_restaurant(
                restaurant_name=agent_input.restaurant_name,
                city=agent_input.city,
                user_cards=agent_input.user_cards,
                order_type=agent_input.order_type,
            )

            if not listings:
                return AgentResult(
                    success=False,
                    error=(
                        f"No listings found for '{agent_input.restaurant_name}'. "
                        "Try a different name or remove the order-type filter."
                    ),
                )

            # ── Step 2: Extract deals ───────────────────────────────────────
            logger.info("[Step 2/5] Extracting and normalising deals…")
            deals = extract_deals(listings)

            # ── Step 3: Generate coupon scenarios ───────────────────────────
            logger.info("[Step 3/5] Generating pricing scenarios…")
            scenarios = generate_all_scenarios(deals)

            if not scenarios:
                return AgentResult(
                    success=False,
                    error="Could not generate any valid pricing scenarios.",
                )

            # ── Step 4: Price scenarios ─────────────────────────────────────
            logger.info("[Step 4/5] Calculating final prices…")
            priced = price_all_scenarios(scenarios)

            # ── Step 5: Select best ─────────────────────────────────────────
            logger.info("[Step 5/5] Selecting best option…")
            recommendation = select_best(
                restaurant_name=agent_input.restaurant_name,
                priced_scenarios=priced,
                user_preference=agent_input.order_type,
            )

            logger.info("Pipeline complete. Best: %s @ ₹%.0f",
                        recommendation.best_platform,
                        recommendation.best_final_price)

            return AgentResult(success=True, recommendation=recommendation)

        except ValueError as exc:
            logger.error("Validation error: %s", exc)
            return AgentResult(success=False, error=str(exc))

        except Exception as exc:  # noqa: BLE001
            logger.exception("Unexpected error in pipeline: %s", exc)
            return AgentResult(
                success=False,
                error=f"An unexpected error occurred: {exc}",
            )
