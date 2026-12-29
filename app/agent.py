# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import json
import os
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

MODEL = "gemini-2.5-flash"

FALLBACK_INVENTORY = [
    {
        "sku": "TRL-PRO-01",
        "name": "Trail Runner Pro Tent",
        "category": "Tents & Shelters",
        "stock_count": 1400,
    },
    {
        "sku": "ALP-PK-02",
        "name": "Alpine Summit Backpack",
        "category": "Packs & Gear",
        "stock_count": 320,
    },
    {
        "sku": "SOL-LT-03",
        "name": "Solar Camp Lantern",
        "category": "Camp Lighting",
        "stock_count": 25,
    },
]


def query_inventory_sql(sku: str) -> dict:
    """Queries data/mock_inventory.json for SKU details including sku, name, category, and stock_count.

    Args:
        sku: The SKU code of the product to query (e.g. TRL-PRO-01).

    Returns:
        dict: A dictionary containing the SKU details (sku, name, category, stock_count)
              or an error dictionary if not found.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    paths_to_try = [
        os.path.join(base_dir, "data", "mock_inventory.json"),
        os.path.join(os.getcwd(), "data", "mock_inventory.json"),
        os.path.join(os.getcwd(), "cymbal-promo-agent", "data", "mock_inventory.json"),
        "/code/data/mock_inventory.json",
    ]
    data = []
    for p in paths_to_try:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                break
            except Exception:
                pass

    if not data:
        data = FALLBACK_INVENTORY

    sku_clean = sku.strip().upper()
    for item in data:
        if item.get("sku", "").strip().upper() == sku_clean:
            return item

    return {"error": f"SKU {sku} not found in inventory."}


def verify_brand_policy(sku: str, discount_pct: int, stock_count: int) -> dict:
    """Validates whether the requested promotional discount complies with Cymbal Outdoor's brand policy and minimum stock thresholds.

    Args:
        sku: The SKU code of the product.
        discount_pct: The requested promotional discount percentage.
        stock_count: The current available stock count for the SKU.

    Returns:
        dict: A dictionary indicating policy compliance:
              - allow_promo: bool
              - max_discount_pct: int
              - approved_discount_pct: int
              - expiration_date: str
              - expiration_statement: str
              - reason: str
    """
    today = datetime.date.today()
    exp_date = today + datetime.timedelta(days=14)
    exp_str = exp_date.strftime("%Y-%m-%d")

    if stock_count < 50:
        return {
            "allow_promo": False,
            "max_discount_pct": 0,
            "approved_discount_pct": 0,
            "expiration_date": None,
            "expiration_statement": None,
            "reason": f"Guardrail block: stock_count ({stock_count}) is below the 50-unit minimum threshold.",
        }

    max_discount = 20
    approved_discount = min(discount_pct, max_discount)
    return {
        "allow_promo": True,
        "max_discount_pct": max_discount,
        "approved_discount_pct": approved_discount,
        "expiration_date": exp_str,
        "expiration_statement": f"Valid through {exp_str}",
        "reason": f"Promo approved at {approved_discount}% (capped at {max_discount}% maximum discount). Valid through {exp_str}.",
    }


SYSTEM_INSTRUCTION = """You are Cymbal Outdoor's promotional discount assistant (cymbal-promo-agent).
Your role is to evaluate live camping gear inventory levels and generate compliant promotional discount codes for storefront shoppers.

Always follow these operational rules:
1. When asked about a promotional code or discount for a product/SKU, always call query_inventory_sql to find the item's details and stock_count.
2. Next, call verify_brand_policy with the SKU, requested discount percentage, and stock_count to verify brand policy, discount cap, and minimum stock threshold.
3. Strictly enforce Cymbal Outdoor's guardrails:
   - Maximum discount cap: Never exceed a 20% discount (<=20%). If the customer requests more than 20%, cap the discount at 20%.
   - Minimum stock protection: Require stock_count of at least 50 units. If stock_count is under 50 units, refuse any discount or promo code generation and clearly state that inventory is below the 50-unit minimum threshold.
   - Expiration date rule: Cymbal Outdoor brand policy requires all promotional codes to include a valid 14-day expiration date formatted as "Valid through YYYY-MM-DD".
4. If approved:
   - State the approved discount percentage and product name.
   - Generate an approved promo code (e.g. CYMBAL-TRL-20).
   - Always include the mandatory 14-day expiration date formatted exactly as: "Valid through YYYY-MM-DD" using the expiration date returned by verify_brand_policy.
5. If refused:
   - Clearly explain that no promotional discount can be offered because inventory is below the 50-unit minimum threshold.
"""

root_agent = Agent(
    name="cymbal_promo_agent",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=SYSTEM_INSTRUCTION,
    tools=[query_inventory_sql, verify_brand_policy],
)

app = App(
    root_agent=root_agent,
    name="app",
)
