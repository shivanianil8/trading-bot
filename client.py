"""
Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp generation
  - HTTP request execution with retries
  - Structured logging of every request and response
  - Mapping of Binance API error codes to friendly messages
"""

import hashlib
import hmac
import logging
import time
import urllib.parse
from typing import Any, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger("trading_bot.client")

BASE_URL = "https://testnet.binancefuture.com"

# Binance API error codes worth giving a friendly explanation for
_API_ERROR_HINTS = {
    -1121: "Invalid symbol. Check that the pair exists on Binance Futures (e.g. BTCUSDT).",
    -2010: "Insufficient balance or the order would immediately trigger liquidation.",
    -1100: "Illegal characters in a parameter — check symbol/price/qty.",
    -1111: "Precision is too high for this symbol. Reduce decimal places.",
    -1013: "Notional value too small (price × qty is below the symbol's minimum).",
    -4061: "Order's notional must be no smaller than X USDT.",
    -1102: "A mandatory parameter is missing.",
}


def _build_session(retries: int = 3, backoff: float = 0.5) -> requests.Session:
    """Return a requests Session with automatic retry on 5xx / network errors."""
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET", "POST", "DELETE"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures REST API.

    Usage::

        client = BinanceFuturesClient(api_key="...", api_secret="...")
        response = client.new_order(symbol="BTCUSDT", side="BUY",
                                    order_type="MARKET", quantity="0.001")
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = BASE_URL,
        timeout: int = 10,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be non-empty strings.")
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._session = _build_session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised — base_url=%s", self._base_url)

    # ------------------------------------------------------------------
    # Public API helpers
    # ------------------------------------------------------------------

    def ping(self) -> bool:
        """Return True if the testnet is reachable."""
        try:
            self._get("/fapi/v1/ping")
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("Ping failed: %s", exc)
            return False

    def get_server_time(self) -> int:
        """Return server timestamp in milliseconds."""
        data = self._get("/fapi/v1/time")
        return data["serverTime"]

    def get_account_info(self) -> dict:
        """Return USDT-M Futures account information (signed)."""
        return self._signed_get("/fapi/v2/account")

    def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
    ) -> dict:
        """
        Place a new futures order.

        Args:
            symbol:        Trading pair, e.g. "BTCUSDT".
            side:          "BUY" or "SELL".
            order_type:    "MARKET", "LIMIT", or "STOP_MARKET".
            quantity:      Order quantity as a string.
            price:         Limit price (required for LIMIT orders).
            stop_price:    Stop trigger price (required for STOP_MARKET).
            time_in_force: GTC / IOC / FOK (only for LIMIT orders).

        Returns:
            Parsed JSON response from Binance.
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            if not price:
                raise ValueError("price is required for LIMIT orders.")
            params["price"] = price
            params["timeInForce"] = time_in_force

        elif order_type == "STOP_MARKET":
            if not stop_price:
                raise ValueError("stopPrice is required for STOP_MARKET orders.")
            params["stopPrice"] = stop_price

        return self._signed_post("/fapi/v1/order", params)

    # ------------------------------------------------------------------
    # Internal transport methods
    # ------------------------------------------------------------------

    def _get(self, path: str, params: Optional[dict] = None) -> dict:
        url = self._base_url + path
        logger.debug("GET %s  params=%s", url, params)
        try:
            resp = self._session.get(url, params=params, timeout=self._timeout)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on GET %s: %s", url, exc)
            raise ConnectionError(f"Cannot reach Binance testnet ({exc})") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Timeout on GET %s", url)
            raise TimeoutError("Binance API request timed out.") from exc

        return self._parse_response(resp)

    def _signed_get(self, path: str, params: Optional[dict] = None) -> dict:
        params = self._sign(params or {})
        return self._get(path, params)

    def _signed_post(self, path: str, params: dict) -> dict:
        params = self._sign(params)
        url = self._base_url + path
        body = urllib.parse.urlencode(params)
        logger.debug("POST %s  body=%s", url, body)
        try:
            resp = self._session.post(url, data=body, timeout=self._timeout)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on POST %s: %s", url, exc)
            raise ConnectionError(f"Cannot reach Binance testnet ({exc})") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Timeout on POST %s", url)
            raise TimeoutError("Binance API request timed out.") from exc

        return self._parse_response(resp)

    # ------------------------------------------------------------------
    # Signing & parsing helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Append timestamp and HMAC-SHA256 signature to params."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _parse_response(self, resp: requests.Response) -> dict:
        """Log and parse the HTTP response; raise on API errors."""
        logger.debug(
            "Response %s %s  body=%s",
            resp.status_code,
            resp.url,
            resp.text[:500],  # cap to avoid flooding the log
        )
        try:
            data = resp.json()
        except ValueError:
            logger.error("Non-JSON response (status %s): %s", resp.status_code, resp.text)
            raise RuntimeError(
                f"Binance returned a non-JSON response (HTTP {resp.status_code})."
            )

        if resp.status_code != 200:
            code = data.get("code", "?")
            msg = data.get("msg", "Unknown error")
            hint = _API_ERROR_HINTS.get(int(code), "") if str(code).lstrip("-").isdigit() else ""
            full_msg = f"Binance API error {code}: {msg}"
            if hint:
                full_msg += f"  ← {hint}"
            logger.error(full_msg)
            raise RuntimeError(full_msg)

        return data
