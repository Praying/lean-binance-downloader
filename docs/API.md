# API Reference

Complete API documentation for Binance LEAN Data Downloader.

## Table of Contents

- [BinanceLeanDownloader](#binanceleandownloader)
- [QuoteDataGenerator](#quotedatagenerator)
- [Configuration](#configuration)
- [Constants](#constants)

---

## BinanceLeanDownloader

Downloads cryptocurrency data from Binance API in QuantConnect LEAN format.

### Constructor

```python
BinanceLeanDownloader(
    data_dir: Optional[str] = None,
    market: Market = Market.SPOT,
    rate_limit_delay: Optional[float] = None
)
```

**Parameters:**
- `data_dir` (str, optional): Root data directory. If None, uses configuration system.
- `market` (Market): Market type - `Market.SPOT`, `Market.FUTURES_USD`, or `Market.FUTURES_COIN`
- `rate_limit_delay` (float, optional): Delay between API requests in seconds. If None, uses configuration.

**Returns:** BinanceLeanDownloader instance

**Example:**
```python
from binance_lean import BinanceLeanDownloader, Market

# Use default configuration (reads from lean.json if available)
downloader = BinanceLeanDownloader()

# Explicit configuration
downloader = BinanceLeanDownloader(
    data_dir="./data",
    market=Market.SPOT,
    rate_limit_delay=0.1
)
```

### download_symbol()

Download and save a single symbol's data.

```python
download_symbol(
    symbol: str,
    resolution: Resolution,
    start_date: datetime,
    end_date: Optional[datetime] = None
) -> bool
```

**Parameters:**
- `symbol` (str): Binance symbol (e.g., "BTCUSDT"). Coin-M futures accept either the Binance API symbol (`BTCUSD_PERP`) or the LEAN ticker (`BTCUSD`).
- `resolution` (Resolution): `Resolution.MINUTE`, `Resolution.HOUR`, or `Resolution.DAILY`. Minute data is written as one ZIP per UTC day; hour and daily data use one ZIP per symbol.
- `start_date` (datetime): Start date for data. Naive datetimes are treated as UTC.
- `end_date` (datetime, optional): End date. Naive datetimes are treated as UTC. Defaults to current time.

**Returns:** `bool` - True if successful, False otherwise

**Example:**
```python
from binance_lean import BinanceLeanDownloader, Resolution
from datetime import datetime

downloader = BinanceLeanDownloader()

success = downloader.download_symbol(
    symbol="BTCUSDT",
    resolution=Resolution.HOUR,
    start_date=datetime(2020, 1, 1),
    end_date=datetime(2024, 12, 31)
)

if success:
    print("Download successful!")
```

### download_multiple()

Download multiple symbols with different start dates.

```python
download_multiple(
    symbols: List[Tuple[str, datetime]],
    resolution: Resolution,
    end_date: Optional[datetime] = None
) -> Dict[str, bool]
```

**Parameters:**
- `symbols` (List[Tuple[str, datetime]]): List of (symbol, start_date) tuples
- `resolution` (Resolution): Data resolution
- `end_date` (datetime, optional): End date for all symbols

**Returns:** `Dict[str, bool]` - Dictionary mapping symbol names to success status

**Example:**
```python
from datetime import datetime

symbols = [
    ("BTCUSDT", datetime(2018, 5, 1)),
    ("ETHUSDT", datetime(2018, 5, 1)),
    ("SOLUSDT", datetime(2020, 8, 11)),
]

results = downloader.download_multiple(
    symbols=symbols,
    resolution=Resolution.HOUR
)

for symbol, success in results.items():
    print(f"{symbol}: {'✓' if success else '✗'}")
```

---

## QuoteDataGenerator

Generates quote data from trade data to satisfy LEAN's data requirements.

### Constructor

```python
QuoteDataGenerator(
    data_dir: Optional[str] = None,
    market: Market = Market.SPOT
)
```

**Parameters:**
- `data_dir` (str, optional): Root data directory. If None, uses configuration system.
- `market` (Market): Market type

**Returns:** QuoteDataGenerator instance

**Example:**
```python
from binance_lean import QuoteDataGenerator, Market

# Use default configuration
generator = QuoteDataGenerator()

# Explicit configuration
generator = QuoteDataGenerator(
    data_dir="./data",
    market=Market.SPOT
)
```

### generate_quote_from_trade()

Generate quote data for a single symbol.

```python
generate_quote_from_trade(
    symbol: str,
    resolution: Resolution
) -> bool
```

**Parameters:**
- `symbol` (str): Binance symbol, case-insensitive (e.g., "btcusdt" or "BTCUSD_PERP")
- `resolution` (Resolution): Data resolution

Quote files use the same LEAN layout as trade files, including per-day
minute archives and crypto-futures expiration tags.

**Returns:** `bool` - True if successful, False otherwise

**Example:**
```python
from binance_lean import QuoteDataGenerator, Resolution

generator = QuoteDataGenerator()

success = generator.generate_quote_from_trade(
    symbol="btcusdt",
    resolution=Resolution.HOUR
)
```

### generate_multiple()

Generate quote data for multiple symbols.

```python
generate_multiple(
    symbols: List[str],
    resolution: Resolution
) -> Dict[str, bool]
```

**Parameters:**
- `symbols` (List[str]): List of symbol names (case-insensitive)
- `resolution` (Resolution): Data resolution

**Returns:** `Dict[str, bool]` - Dictionary mapping symbols to success status

**Example:**
```python
symbols = ["btcusdt", "ethusdt", "solusdt"]

results = generator.generate_multiple(
    symbols=symbols,
    resolution=Resolution.HOUR
)
```

### generate_all_resolutions()

Generate quote data for a symbol across multiple resolutions.

```python
generate_all_resolutions(
    symbol: str,
    resolutions: Optional[List[Resolution]] = None
) -> Dict[Resolution, bool]
```

**Parameters:**
- `symbol` (str): Binance symbol, case-insensitive
- `resolutions` (List[Resolution], optional): List of resolutions. Defaults to all resolutions.

**Returns:** `Dict[Resolution, bool]` - Dictionary mapping resolutions to success status

**Example:**
```python
from binance_lean import Resolution

results = generator.generate_all_resolutions(
    symbol="btcusdt",
    resolutions=[Resolution.HOUR, Resolution.DAILY]
)
```

---

## Configuration

### get_config()

Get the global configuration instance.

```python
get_config() -> Config
```

**Returns:** Singleton `Config` instance

**Example:**
```python
from binance_lean import get_config

config = get_config()
print(f"Data dir: {config.get_data_dir()}")
print(f"Rate limit: {config.get_rate_limit_delay()}")
```

### Config Class

Configuration manager with multi-source fallback.

#### Methods:

**get_data_dir() -> str**

Get configured data directory.

**get_rate_limit_delay() -> float**

Get configured rate limit delay in seconds.

**get(key: str, default: Any = None) -> Any**

Get arbitrary configuration value.

---

## Constants

### Resolution

Data resolution enumeration.

```python
class Resolution(Enum):
    MINUTE = "minute"
    HOUR = "hour"
    DAILY = "daily"
```

**Usage:**
```python
from binance_lean import Resolution

resolution = Resolution.HOUR
print(resolution.value)  # "hour"
```

### Market

Market type enumeration.

```python
class Market(Enum):
    SPOT = "spot"
    FUTURES_USD = "futures-usd"    # USDT-margined futures
    FUTURES_COIN = "futures-coin"   # Coin-margined futures
```

**Usage:**
```python
from binance_lean import Market

market = Market.SPOT
print(market.value)  # "spot"
```

---

## Error Handling

All methods use logging for error reporting. Enable logging to see detailed error messages:

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
```

**Common errors:**

1. **No data retrieved**: Symbol doesn't exist or start date is before listing
2. **API errors**: Network issues or rate limiting
3. **File errors**: Permissions issues or disk full

---

## Type Hints

The library uses Python type hints throughout:

```python
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from binance_lean import BinanceLeanDownloader, Resolution, Market

def download_crypto_data(
    symbols: List[Tuple[str, datetime]],
    resolution: Resolution,
    data_dir: Optional[str] = None
) -> Dict[str, bool]:
    downloader = BinanceLeanDownloader(data_dir=data_dir)
    return downloader.download_multiple(symbols, resolution)
```

---

## CLI Reference

See `binance-lean --help` for command-line interface documentation.

**Download data:**
```bash
binance-lean download BTCUSDT ETHUSDT \
    --resolution hour \
    --start-date 2020-01-01 \
    --data-dir ./data
```

**Generate quotes:**
```bash
binance-lean generate-quotes btcusdt ethusdt \
    --resolution hour \
    --data-dir ./data
```
