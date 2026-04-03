"""
Restaurant Deal Hunter — CLI entry point.

Usage:
    python main.py
    python main.py --debug        # print raw platform data too
    python main.py --multi        # simulate multiple orders in a loop
"""

import argparse
import io
import sys

# Ensure UTF-8 output on Windows (supports ₹ and other Unicode symbols)
if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )
if hasattr(sys.stderr, "buffer"):
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )

from agent.controller import DealHunterController, AgentInput
from tools.decision_engine import Recommendation, AlternativeOption
from utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

_RUPEE = "\u20b9"  # ₹


def _divider(char: str = "-", width: int = 56) -> str:
    return char * width


def _fmt_steps(steps: list[str]) -> str:
    return "\n".join(f"  - {step}" for step in steps)


def _fmt_alternative(alt: AlternativeOption) -> str:
    rating_str = f"Rating: {alt.rating}/5" if alt.rating else ""
    eta_str = f" | ETA: {alt.eta_minutes} min" if alt.eta_minutes else ""
    lines = [
        f"  Platform    : {alt.platform} ({alt.listing_type})",
        f"  Final Price : {_RUPEE}{alt.final_price:.0f}  "
        f"(was {_RUPEE}{alt.original_price:.0f}, saves {_RUPEE}{alt.total_discount:.0f} / "
        f"{alt.savings_pct:.1f}%)",
    ]
    if rating_str or eta_str:
        lines.append(f"  {rating_str}{eta_str}")
    lines.append("  Steps:")
    for step in alt.steps:
        lines.append(f"    - {step}")
    return "\n".join(lines)


def format_recommendation(rec: Recommendation) -> str:
    """Render a Recommendation into a clean, human-readable string."""

    lines: list[str] = [
        "",
        _divider("="),
        f"  Restaurant Deal Hunter — Results for: {rec.restaurant_name}",
        _divider("="),
        "",
    ]

    # ── Best option ──────────────────────────────────────────────────────────
    eta_note = (
        f"  ETA         : ~{rec.best_eta_minutes} min\n"
        if rec.best_eta_minutes
        else ""
    )
    rating_note = (
        f"  Rating      : {rec.best_rating}/5\n" if rec.best_rating else ""
    )

    lines += [
        "  BEST OPTION",
        _divider(),
        f"  Platform    : {rec.best_platform}  ({rec.best_listing_type})",
        f"  Original    : {_RUPEE}{rec.best_original_price:.0f}",
        f"  Final Price : {_RUPEE}{rec.best_final_price:.0f}",
        f"  You Save    : {_RUPEE}{rec.best_total_discount:.0f}  ({rec.best_savings_pct:.1f}%)",
    ]
    if eta_note:
        lines.append(eta_note.rstrip())
    if rating_note:
        lines.append(rating_note.rstrip())
    lines += [
        "  Steps:",
        _fmt_steps(rec.best_steps),
        "",
    ]

    # ── Alternatives ─────────────────────────────────────────────────────────
    if rec.alternatives:
        lines.append(_divider())
        for alt in rec.alternatives:
            lines.append(f"  ALTERNATIVE #{alt.rank}")
            lines.append(_fmt_alternative(alt))
            lines.append("")

    # ── Verdict ──────────────────────────────────────────────────────────────
    lines += [
        _divider(),
        f"  VERDICT: {rec.verdict}",
    ]
    if rec.user_preference_note:
        lines.append(f"  NOTE   : {rec.user_preference_note}")
    lines += ["", _divider("="), ""]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------


def _prompt(question: str, optional: bool = False) -> str:
    suffix = " (optional, press Enter to skip): " if optional else ": "
    try:
        value = input(question + suffix).strip()
    except (KeyboardInterrupt, EOFError):
        print("\nAborted.")
        sys.exit(0)
    return value


def _collect_input(debug: bool = False) -> AgentInput:
    """Interactive prompt to gather user inputs."""
    print()
    print("=" * 56)
    print("  Restaurant Deal Hunter")
    print("=" * 56)

    restaurant_name = ""
    while not restaurant_name:
        restaurant_name = _prompt("Enter restaurant name")
        if not restaurant_name:
            print("  Restaurant name cannot be empty.")

    city = _prompt("Enter city", optional=True)

    order_type_raw = _prompt(
        "Delivery or dine-in? [delivery / dine-in / both]", optional=True
    ).lower()
    order_type: str | None = None
    if order_type_raw in ("delivery", "dine-in"):
        order_type = order_type_raw
    elif order_type_raw and order_type_raw != "both":
        print("  Unrecognised input — searching all types.")

    cards_raw = _prompt(
        "Available credit/debit cards (comma-separated, e.g. HDFC,SBI)",
        optional=True,
    )
    user_cards = (
        [c.strip().upper() for c in cards_raw.split(",") if c.strip()]
        if cards_raw
        else []
    )

    return AgentInput(
        restaurant_name=restaurant_name,
        city=city or None,
        order_type=order_type,
        user_cards=user_cards or None,
        debug=debug,
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def run_once(agent_input: AgentInput) -> None:
    """Execute one deal-hunt and print the result."""
    controller = DealHunterController()
    result = controller.run(agent_input)

    if result.success and result.recommendation:
        print(format_recommendation(result.recommendation))
    else:
        print(f"\n  Error: {result.error}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Restaurant Deal Hunter — find the best way to order or dine."
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose debug logging.",
    )
    parser.add_argument(
        "--multi",
        action="store_true",
        help="Run multiple queries in a loop without restarting.",
    )
    args = parser.parse_args()

    if args.debug:
        import logging
        logging.getLogger().setLevel(logging.DEBUG)

    if args.multi:
        while True:
            agent_input = _collect_input(debug=args.debug)
            run_once(agent_input)
            again = _prompt("\nSearch for another restaurant? [y/N]", optional=True)
            if again.lower() != "y":
                print("  Goodbye!")
                break
    else:
        agent_input = _collect_input(debug=args.debug)
        run_once(agent_input)


if __name__ == "__main__":
    main()
