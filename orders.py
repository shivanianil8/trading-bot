"""
Order placement and result formatting.

This layer sits between the CLI and the raw API client.
It orchestrates validation → client call → result formatting.
"""

import logging
from typing import Optional

from bot.client import BinanceFuturesClient
from bot.validators import validate_all

logger = logging.getLogger("trading_bot.orders")


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
) -> dict:
    """
    Validate inputs, place the order, and return a structured result dict.

    Returns a dict with keys:
        success (bool), params (dict), response (dict|None), error (str|None)
    """
    # ── 1. Validate ────────────────────────────────────────────────────
    try:
        clean = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as exc:
        logger.warning("Validation failed: %s", exc)
        return {"success": False, "params": {}, "response": None, "error": str(exc)}

    # ── 2. Log the outbound request ────────────────────────────────────
    logger.info(
        "Placing order — symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s",
        clean["symbol"],
        clean["side"],
        clean["order_type"],
        clean["quantity"],
        clean.get("price") or "–",
        clean.get("stop_price") or "–",
    )

    # ── 3. Call the API ────────────────────────────────────────────────
    try:
        response = client.new_order(
            symbol=clean["symbol"],
            side=clean["side"],
            order_type=clean["order_type"],
            quantity=clean["quantity"],
            price=clean.get("price"),
            stop_price=clean.get("stop_price"),
        )
    except (RuntimeError, ConnectionError, TimeoutError) as exc:
        logger.error("Order failed: %s", exc)
        return {"success": False, "params": clean, "response": None, "error": str(exc)}

    # ── 4. Log the response ────────────────────────────────────────────
    logger.info(
        "Order accepted — orderId=%s status=%s executedQty=%s avgPrice=%s",
        response.get("orderId"),
        response.get("status"),
        response.get("executedQty"),
        response.get("avgPrice") or response.get("price"),
    )

    return {"success": True, "params": clean, "response": response, "error": None}


def format_result(result: dict) -> str:
    """
    Return a human-readable summary string for CLI output.
    """
    lines = []

    params = result.get("params", {})
    if params:
        lines.append("\n──────────────  Order Request  ──────────────")
        lines.append(f"  Symbol     : {params.get('symbol', '?')}")
        lines.append(f"  Side       : {params.get('side', '?')}")
        lines.append(f"  Type       : {params.get('order_type', '?')}")
        lines.append(f"  Quantity   : {params.get('quantity', '?')}")
        if params.get("price"):
            lines.append(f"  Price      : {params['price']}")
        if params.get("stop_price"):
            lines.append(f"  Stop Price : {params['stop_price']}")

    if not result["success"]:
        lines.append("\n──────────────  ✗  Failed  ──────────────")
        lines.append(f"  Error: {result['error']}")
        lines.append("─────────────────────────────────────────\n")
        return "\n".join(lines)

    resp = result["response"]
    lines.append("\n──────────────  Order Response  ──────────────")
    lines.append(f"  Order ID      : {resp.get('orderId')}")
    lines.append(f"  Client OID    : {resp.get('clientOrderId')}")
    lines.append(f"  Status        : {resp.get('status')}")
    lines.append(f"  Executed Qty  : {resp.get('executedQty')}")
    avg = resp.get("avgPrice") or resp.get("price") or "–"
    lines.append(f"  Avg / Limit   : {avg}")
    lines.append(f"  Time in Force : {resp.get('timeInForce', '–')}")
    lines.append("\n  ✓  Order placed successfully!")
    lines.append("───────────────────────────────────────────────\n")
    return "\n".join(lines)
