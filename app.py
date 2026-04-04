"""
Flask backend for the Restaurant Deal Hunter web UI.

Endpoints:
  GET  /                    → serve frontend
  POST /api/search          → run deal hunter agent
  POST /api/nearby          → get nearby restaurant suggestions with deals
  GET  /api/geocode?q=...   → forward geocode via Nominatim (CORS proxy)
"""

import json
import urllib.request
import urllib.parse
from typing import Any

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from agent.controller import DealHunterController, AgentInput
from tools.nearby_tool import get_nearby_restaurants
from utils.logger import get_logger

logger = get_logger(__name__)
app = Flask(__name__, static_folder="frontend", static_url_path="")
CORS(app)

controller = DealHunterController()


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------


def _deal_to_dict(deal) -> dict:
    return {
        "platform": deal.platform,
        "original_price": deal.original_price,
        "final_price": deal.final_price,
        "savings_pct": deal.savings_pct,
        "top_coupon": deal.top_coupon,
        "order_type": deal.order_type,
        "color": deal.color,
    }


def _nearby_to_dict(r) -> dict:
    return {
        "name": r.name,
        "cuisine": r.cuisine,
        "lat": r.lat,
        "lng": r.lng,
        "distance_km": r.distance_km,
        "rating": r.rating,
        "price_tier": r.price_tier,
        "best_deal": _deal_to_dict(r.best_deal),
        "all_platform_deals": [_deal_to_dict(d) for d in r.all_platform_deals],
    }


def _recommendation_to_dict(rec) -> dict:
    return {
        "restaurant_name": rec.restaurant_name,
        "best": {
            "platform": rec.best_platform,
            "listing_type": rec.best_listing_type,
            "final_price": rec.best_final_price,
            "original_price": rec.best_original_price,
            "total_discount": rec.best_total_discount,
            "savings_pct": rec.best_savings_pct,
            "steps": rec.best_steps,
            "rating": rec.best_rating,
            "eta_minutes": rec.best_eta_minutes,
        },
        "alternatives": [
            {
                "rank": a.rank,
                "platform": a.platform,
                "listing_type": a.listing_type,
                "final_price": a.final_price,
                "original_price": a.original_price,
                "total_discount": a.total_discount,
                "savings_pct": a.savings_pct,
                "steps": a.steps,
                "rating": a.rating,
                "eta_minutes": a.eta_minutes,
            }
            for a in rec.alternatives
        ],
        "verdict": rec.verdict,
        "preference_note": rec.user_preference_note,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return send_from_directory("frontend", "index.html")


@app.route("/api/search", methods=["POST"])
def search():
    """Run the full deal-hunter pipeline and return structured JSON."""
    body: dict[str, Any] = request.get_json(force=True) or {}

    restaurant_name = (body.get("restaurant_name") or "").strip()
    if not restaurant_name:
        return jsonify({"error": "restaurant_name is required"}), 400

    city = (body.get("city") or "").strip() or None
    order_type_raw = (body.get("order_type") or "").strip().lower()
    order_type = order_type_raw if order_type_raw in ("delivery", "dine-in") else None

    cards_raw = body.get("cards") or []
    if isinstance(cards_raw, str):
        cards_raw = [c.strip() for c in cards_raw.split(",") if c.strip()]
    user_cards = [c.upper() for c in cards_raw] or None

    logger.info(
        "API /search: restaurant=%s city=%s type=%s cards=%s",
        restaurant_name, city, order_type, user_cards,
    )

    result = controller.run(AgentInput(
        restaurant_name=restaurant_name,
        city=city,
        order_type=order_type,
        user_cards=user_cards,
    ))

    if not result.success:
        return jsonify({"error": result.error}), 422

    return jsonify({
        "success": True,
        "recommendation": _recommendation_to_dict(result.recommendation),
    })


@app.route("/api/nearby", methods=["POST"])
def nearby():
    """Return nearby restaurant suggestions with best deals."""
    body: dict[str, Any] = request.get_json(force=True) or {}
    city = (body.get("city") or "").strip() or None
    target = (body.get("restaurant_name") or "").strip() or None
    count = min(int(body.get("count", 12)), 20)

    restaurants = get_nearby_restaurants(city=city, target_restaurant=target, count=count)
    return jsonify({
        "success": True,
        "restaurants": [_nearby_to_dict(r) for r in restaurants],
    })


@app.route("/api/geocode")
def geocode():
    """Proxy to Nominatim to avoid CORS issues from the browser."""
    q = request.args.get("q", "")
    if not q:
        return jsonify({"error": "q param required"}), 400
    url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(q)}&format=json&limit=1"
    req = urllib.request.Request(url, headers={"User-Agent": "RestaurantDealHunter/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
        return jsonify(data)
    except Exception as exc:
        logger.warning("Geocode failed for '%s': %s", q, exc)
        return jsonify([]), 200


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    logger.info("Starting Restaurant Deal Hunter web server on port %d", port)
    app.run(debug=True, port=port, use_reloader=False)
