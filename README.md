# Restaurant Deal Hunter Agent

An intelligent AI agent that finds the **best possible way** to order food or dine at a restaurant with maximum savings — across Swiggy, Zomato, Dineout, and MagicPin.

## Features

- Multi-platform search (Swiggy, Zomato, Dineout, MagicPin)
- Coupon stacking with exclusivity rules
- Credit/debit card offer integration
- Time-based discount detection (lunch / dinner slots)
- Decision engine that compares all combinations and picks the cheapest option
- Clean, readable recommendation output with step-by-step instructions

## Project Structure

```
restaurant-deal-hunter/
├── agent/
│   └── controller.py       # Orchestrates the full pipeline
├── tools/
│   ├── search_tool.py      # Fetches/simulates platform listings
│   ├── deal_extractor.py   # Cleans and normalises raw data
│   ├── coupon_engine.py    # Generates all valid pricing scenarios
│   ├── pricing_engine.py   # Computes final prices for each scenario
│   └── decision_engine.py  # Selects best option + alternatives
├── utils/
│   └── logger.py           # Centralised logging
├── main.py                 # CLI entry point
└── requirements.txt
```

## Requirements

- Python 3.10+
- No external runtime dependencies (pure standard library)

## Installation

```bash
git clone https://github.com/Shrithu10/restaurant-deal-hunter.git
cd restaurant-deal-hunter
pip install -r requirements.txt   # installs dev/test tools only
```

## Usage

### Basic interactive mode

```bash
python main.py
```

You will be prompted for:
- Restaurant name
- City (optional)
- Delivery or dine-in preference
- Available credit/debit cards (e.g. `HDFC,SBI`)

### Debug mode (verbose logging)

```bash
python main.py --debug
```

### Multi-query loop

```bash
python main.py --multi
```

### Example output

```
========================================================
  Restaurant Deal Hunter — Results for: Truffles
========================================================

  BEST OPTION
--------------------------------------------------------
  Platform    : Zomato  (delivery)
  Original    : ₹550
  Final Price : ₹319
  You Save    : ₹231  (42.0%)
  Steps:
    - Platform offer applied: 25% OFF (Zomato Gold) (saves ₹125)
    - Apply coupon: FIRST200
    - Coupon savings: ₹125
    - Pay with HDFC card (15% off → saves ₹44)
    - Delivery fee: ₹30

--------------------------------------------------------
  ALTERNATIVE #1
  Platform    : Swiggy (delivery)
  Final Price : ₹365  (was ₹550, saves ₹185 / 33.6%)
  ...

--------------------------------------------------------
  VERDICT: Ordering via Zomato is cheaper by ₹46 compared to Swiggy.

========================================================
```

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

## Running Tests

```bash
pytest
```

## Architecture Notes

- **No LangChain / heavy frameworks** — pure Python orchestration.
- Coupon exclusivity groups prevent invalid stacking (e.g. two new-user codes).
- Discount order: platform offer → coupons → time slot → card (card always applied last on the discounted price).
- Scenario count is capped at 50 per platform to keep response time fast.
