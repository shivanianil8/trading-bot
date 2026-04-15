# Binance Futures Testnet — Trading Bot

A clean, production-style Python CLI bot for placing orders on the **Binance USDT-M Futures Testnet**.

## Features

- Place **MARKET**, **LIMIT**, and **STOP_MARKET** (bonus) orders
- Supports **BUY** and **SELL** sides
- Full **input validation** with clear error messages
- **Structured logging** to a daily rotating log file (`logs/trading_bot_YYYYMMDD.log`)
- **Exception handling** for API errors, network failures, and bad input
- Clean separation of concerns: `client.py` → `orders.py` → `cli.py`

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (HMAC signing, retries, parsing)
│   ├── orders.py          # Order orchestration & result formatting
│   ├── validators.py      # Input validation (raises ValueError on bad input)
│   └── logging_config.py  # File + console logging setup
├── cli.py                 # argparse CLI entry point
├── logs/                  # Auto-created; holds daily log files
├── requirements.txt
└── README.md
```

---

## Setup

### 1 · Prerequisites

- Python 3.10 or newer
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account

### 2 · Clone and install dependencies

```bash
git clone https://github.com/<your-username>/trading_bot.git
cd trading_bot
pip install -r requirements.txt
```

### 3 · Generate testnet API credentials

1. Go to <https://testnet.binancefuture.com>
2. Log in (GitHub OAuth is supported)
3. Click **API Key** → **Generate**
4. Copy the key and secret

### 4 · Set credentials

**Option A — environment variables (recommended)**

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

On Windows (PowerShell):

```powershell
$env:BINANCE_API_KEY="your_api_key_here"
$env:BINANCE_API_SECRET="your_api_secret_here"
```

**Option B — CLI flags** (not recommended for production)

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET ...
```

---

## Usage

### General syntax

```
python cli.py --symbol SYMBOL --side SIDE --type TYPE --quantity QTY [--price PRICE] [--stop-price PRICE]
```

### Examples

**MARKET BUY — 0.003 BTC**

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.003
```

Expected output:

```
──────────────  Order Request  ──────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.003

──────────────  Order Response  ──────────────
  Order ID      : 4381291
  Client OID    : web_abc123
  Status        : FILLED
  Executed Qty  : 0.003
  Avg / Limit   : 57423.10
  Time in Force : GTC

  ✓  Order placed successfully!
───────────────────────────────────────────────
```

**LIMIT SELL — 0.001 BTC at $70,000**

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000
```

**STOP_MARKET SELL — stop-loss at $60,000 (bonus order type)**

```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000
```

**ETH MARKET SELL**

```bash
python cli.py --symbol ETHUSDT --side SELL --type MARKET --quantity 0.05
```

**Increase logging verbosity**

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
```

---

## All CLI flags

| Flag | Required | Description |
|---|---|---|
| `--symbol` | ✓ | Trading pair, e.g. `BTCUSDT` |
| `--side` | ✓ | `BUY` or `SELL` |
| `--type` | ✓ | `MARKET`, `LIMIT`, or `STOP_MARKET` |
| `--quantity` | ✓ | Order size, e.g. `0.001` |
| `--price` | LIMIT only | Limit price |
| `--stop-price` | STOP_MARKET only | Stop trigger price |
| `--api-key` | ✗ | Overrides `BINANCE_API_KEY` env var |
| `--api-secret` | ✗ | Overrides `BINANCE_API_SECRET` env var |
| `--log-level` | ✗ | `DEBUG` / `INFO` / `WARNING` / `ERROR` (default: `INFO`) |
| `--log-dir` | ✗ | Log file directory (default: `logs/`) |

---

## Logging

Logs are written to `logs/trading_bot_YYYYMMDD.log`.

- **Console**: INFO level and above
- **File**: DEBUG level and above (includes full request/response bodies, truncated at 500 chars)

Sample log output:

```
2025-07-10 14:02:01 | INFO     | trading_bot | Testnet connectivity OK
2025-07-10 14:02:01 | INFO     | trading_bot.orders | Placing order — symbol=BTCUSDT side=BUY type=MARKET qty=0.003 ...
2025-07-10 14:02:02 | INFO     | trading_bot.orders | Order accepted — orderId=4381291 status=FILLED executedQty=0.003 avgPrice=57423.10
```

---

## Error handling

| Scenario | Behaviour |
|---|---|
| Missing API key/secret | Exits with error before any network call |
| Invalid symbol / side / type | Validation error printed; nothing sent to API |
| Missing price for LIMIT | Validation error |
| Binance API error (e.g. -1121 invalid symbol) | Error printed with hint, exit code 1 |
| Network failure / timeout | Connection/timeout error logged and printed |
| Non-JSON response | RuntimeError with HTTP status code |

---

## Assumptions

- Only **USDT-M Futures** are supported (base URL: `https://testnet.binancefuture.com`).
- The bot does **not** manage positions, leverage, or margin mode — these should be configured in the testnet UI.
- `timeInForce` is hardcoded to `GTC` for LIMIT orders (easily changed in `client.py`).
- Quantity precision must match the symbol's trading rules. If you receive a `-1111` error, reduce the number of decimal places.

---

## Running tests (optional)

```bash
python -m pytest tests/ -v   # if you add a tests/ directory
```

---

## Dependencies

```
requests>=2.31.0
urllib3>=2.0.0
```

No third-party Binance SDK is used — all API interaction is via direct REST calls with `requests`.
