#!/usr/bin/env python3
"""
Binance Futures Testnet — Trading Bot CLI
==========================================

Usage examples
--------------

Place a MARKET BUY for 0.003 BTC:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.003

Place a LIMIT SELL for 0.001 BTC at $70,000:
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

Place a STOP_MARKET SELL (stop-loss) triggered at $60,000:
    python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000

Credentials are read from env vars BINANCE_API_KEY and BINANCE_API_SECRET,
or can be passed explicitly with --api-key / --api-secret.
"""

import argparse
import os
import sys

from bot.client import BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import format_result, place_order


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place orders on Binance Futures Testnet (USDT-M)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # ── Order parameters ──────────────────────────────────────────────
    order_group = parser.add_argument_group("Order parameters")
    order_group.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    order_group.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        metavar="SIDE",
        help="BUY or SELL",
    )
    order_group.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        metavar="TYPE",
        help="MARKET, LIMIT, or STOP_MARKET",
    )
    order_group.add_argument(
        "--quantity",
        required=True,
        metavar="QTY",
        help="Order quantity (e.g. 0.001)",
    )
    order_group.add_argument(
        "--price",
        default=None,
        metavar="PRICE",
        help="Limit price — required for LIMIT orders",
    )
    order_group.add_argument(
        "--stop-price",
        dest="stop_price",
        default=None,
        metavar="STOP_PRICE",
        help="Stop trigger price — required for STOP_MARKET orders",
    )

    # ── Auth ──────────────────────────────────────────────────────────
    auth_group = parser.add_argument_group("API credentials (optional — defaults to env vars)")
    auth_group.add_argument(
        "--api-key",
        default=None,
        help="Binance API key (or set BINANCE_API_KEY env var)",
    )
    auth_group.add_argument(
        "--api-secret",
        default=None,
        help="Binance API secret (or set BINANCE_API_SECRET env var)",
    )

    # ── Misc ──────────────────────────────────────────────────────────
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )
    parser.add_argument(
        "--log-dir",
        default="logs",
        metavar="DIR",
        help="Directory for log files (default: logs/)",
    )

    return parser


def resolve_credentials(args: argparse.Namespace) -> tuple[str, str]:
    """Return (api_key, api_secret), preferring CLI args over env vars."""
    api_key = args.api_key or os.getenv("BINANCE_API_KEY", "")
    api_secret = args.api_secret or os.getenv("BINANCE_API_SECRET", "")

    if not api_key:
        print(
            "ERROR: No API key provided. "
            "Set BINANCE_API_KEY env var or use --api-key.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not api_secret:
        print(
            "ERROR: No API secret provided. "
            "Set BINANCE_API_SECRET env var or use --api-secret.",
            file=sys.stderr,
        )
        sys.exit(1)

    return api_key, api_secret


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # ── Logging ───────────────────────────────────────────────────────
    logger = setup_logging(log_dir=args.log_dir, log_level=args.log_level)
    logger.debug("CLI args: %s", vars(args))

    # ── Credentials ───────────────────────────────────────────────────
    api_key, api_secret = resolve_credentials(args)

    # ── Client ────────────────────────────────────────────────────────
    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    # ── Connectivity check ────────────────────────────────────────────
    if not client.ping():
        print(
            "ERROR: Could not reach Binance Futures Testnet. "
            "Check your internet connection.",
            file=sys.stderr,
        )
        sys.exit(1)

    logger.info("Testnet connectivity OK")

    # ── Place order ───────────────────────────────────────────────────
    result = place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.order_type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )

    # ── Output ────────────────────────────────────────────────────────
    print(format_result(result))

    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
