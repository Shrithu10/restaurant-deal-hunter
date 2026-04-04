# Restaurant Deal Hunter Agent

An intelligent AI agent that finds the **best possible way** to order food or dine at a restaurant with maximum savings — across Swiggy, Zomato, Dineout, and MagicPin.

Available as both a **web app with maps** and a **CLI tool**.

---

## Features

- Multi-platform deal search — Swiggy, Zomato, Dineout, MagicPin
- Coupon stacking with exclusivity rules (no invalid combinations)
- Credit/debit card offer integration (HDFC, SBI, ICICI, Axis, Kotak, AMEX, Paytm)
- Time-based discount detection (lunch 12–15h, dinner 19–22h)
- Decision engine evaluates every combination and picks the cheapest option
- **Interactive dark-theme web UI** with live map and nearby suggestions
- **12 nearest restaurants** shown on map with best deal per platform
- Step-by-step instructions for each recommended deal

---

## Project Structure

```
restaurant-deal-hunter/
├── agent/
│   └── controller.py           # Orchestrates the full 5-step pipeline
├── tools/
│   ├── search_tool.py          # Simulates platform listings (Swiggy/Zomato/Dineout/MagicPin)
│   ├── deal_extractor.py       # Parses and normalises raw platform data
│   ├── coupon_engine.py        # Generates all valid coupon combinations
│   ├── pricing_engine.py       # Computes exact final price per scenario
│   ├── decision_engine.py      # Selects best option + top 2 alternatives
│   └── nearby_tool.py          # Geo-aware nearby restaurant suggestions
├── utils/
│   └── logger.py               # Centralised UTF-8 logging
├── frontend/
│   ├── index.html              # Single-page web app
│   ├── css/styles.css          # Dark glassmorphism theme
│   └── js/
│       ├── app.js              # Search form controller
│       ├── map.js              # Leaflet map + marker management
│       └── results.js          # Deal cards and comparison table renderer
├── app.py                      # Flask web server + REST API
├── main.py                     # CLI entry point
└── requirements.txt
```

---

## Quick Start — Web UI

```bash
git clone https://github.com/Shrithu10/restaurant-deal-hunter.git
cd restaurant-deal-hunter
pip install -r requirements.txt
python app.py
```

Open **http://localhost:5000** in your browser.

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Serves the web UI |
| `POST` | `/api/search` | Run full deal-hunter pipeline |
| `POST` | `/api/nearby` | Get nearby restaurants with deals |
| `GET` | `/api/geocode?q=<city>` | City → coordinates (Nominatim proxy) |

**`POST /api/search` request body:**
```json
{
  "restaurant_name": "Truffles",
  "city": "Bangalore",
  "order_type": "delivery",
  "cards": ["HDFC", "SBI"]
}
```

---

## Web UI

- **Dark map** using Leaflet.js + CartoDB dark tiles (no API key required)
- **Colour-coded markers** — each pin colour matches the platform with the best deal at that restaurant
- **Nearby sidebar** — 12 closest restaurants, click any to pan map and see its popup
- **Best deal card** — platform, final price, savings badge, step-by-step coupon instructions
- **Platform comparison table** — all platforms side by side with savings highlighted
- **Verdict line** — "Zomato is cheaper by ₹60 compared to Swiggy"
- Skeleton loaders while fetching, error toasts, Enter key triggers search

---

## CLI Usage

```bash
python main.py              # interactive mode
python main.py --debug      # verbose step-by-step logging
python main.py --multi      # search multiple restaurants without restarting
```

**Example output:**

```
========================================================
  Restaurant Deal Hunter — Results for: Truffles
========================================================

  BEST OPTION
--------------------------------------------------------
  Platform    : Zomato  (delivery)
  Original    : ₹394
  Final Price : ₹19
  You Save    : ₹375  (95.2%)
  ETA         : ~20 min
  Rating      : 4.5/5
  Steps:
  - Platform offer applied: 25% OFF (Zomato Gold) (saves ₹94)
  - Apply coupon: FIRST200  (saves ₹200)
  - Apply coupon: GOLD25    (saves ₹75)
  - Pay with HDFC card (15% off → saves ₹6)
  - Delivery fee: ₹19

--------------------------------------------------------
  ALTERNATIVE #1
  Platform    : Swiggy (delivery)
  Final Price : ₹96  (was ₹421, saves ₹325 / 77.1%)
  ...

--------------------------------------------------------
  VERDICT: Ordering via Zomato is cheaper by ₹77 compared to Swiggy.

========================================================
```

---

## Supported Cards

| Card   | Swiggy | Zomato | Dineout | MagicPin |
|--------|--------|--------|---------|----------|
| HDFC   | 10%    | 15%    | 5%      | 8%       |
| ICICI  | 5%     | —      | —       | —        |
| SBI    | —      | 10%    | —       | —        |
| Axis   | 7.5%   | —      | —       | —        |
| Kotak  | —      | 5%     | —       | —        |
| AMEX   | —      | —      | 10%     | —        |
| Paytm  | —      | —      | —       | 5%       |

## Time-Based Offers

| Slot   | Time window | Swiggy | Zomato | Dineout | MagicPin |
|--------|-------------|--------|--------|---------|----------|
| Lunch  | 12:00–15:00 | 15%    | 20%    | 30%     | 25%      |
| Dinner | 19:00–22:00 | 10%    | 12%    | 20%     | 15%      |

---

## Architecture

The agent runs a strict 5-step pipeline:

```
Step 1  search_tool      →  fetch listings from all 4 platforms
Step 2  deal_extractor   →  parse offers, resolve coupons, detect time slots
Step 3  coupon_engine    →  enumerate every valid combination (capped at 50/platform)
Step 4  pricing_engine   →  compute final price for each scenario
Step 5  decision_engine  →  rank by price, apply user preference filter, build recommendation
```

**Key rules:**
- No LangChain or heavy AI frameworks — pure Python orchestration
- Coupon exclusivity groups prevent invalid stacking (e.g. two new-user codes can't combine)
- Discount application order: platform offer → coupons → time slot → card
- Card discount always applied last, on the already-discounted price

---

## Running Tests

```bash
pytest
```
