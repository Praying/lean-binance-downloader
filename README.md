# Binance LEAN Data Downloader

A Python library and CLI tool for downloading Binance cryptocurrency data in [QuantConnect LEAN](https://www.quantconnect.com/) format.

## Features

- 📊 **Multi-Market Support**: Spot, USD-M Futures, and Coin-M Futures
- ⏱️ **Multiple Resolutions**: Minute, Hour, and Daily data
- 📦 **LEAN-Compatible Format**: Direct integration with QuantConnect LEAN engine
- 🔄 **Quote Data Generation**: Automatically generate quote data from trade data
- 🚀 **High Performance**: Efficient pagination and rate limiting
- 🛡️ **Production Ready**: Comprehensive error handling and logging
- 🧪 **Well Tested**: Full unit test coverage

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/binance-lean-data-downloader.git
cd binance-lean-data-downloader

# Install dependencies
pip install -r requirements.txt

# Install package
pip install -e .
```

## Quick Start

### Command Line Interface

#### Download Trade Data

```bash
# Download BTC and ETH hourly data for spot market
binance-lean download BTCUSDT ETHUSDT \
    --resolution hour \
    --market spot \
    --start-date 2020-01-01 \
    --data-dir ./data

# Download futures data
binance-lean download BTCUSDT \
    --resolution hour \
    --market futures-usd \
    --start-date 2020-01-01 \
    --end-date 2024-12-31 \
    --data-dir ./data
```

#### Generate Quote Data

```bash
# Generate quote data from existing trade data
binance-lean generate-quotes btcusdt ethusdt \
    --resolution hour \
    --market spot \
    --data-dir ./data
```

### Python API

#### Download Trade Data

```python
from binance_lean import BinanceLeanDownloader, Resolution, Market
from datetime import datetime

# Initialize downloader for spot market
downloader = BinanceLeanDownloader(
    data_dir="./data",
    market=Market.SPOT
)

# Download single symbol
downloader.download_symbol(
    symbol="BTCUSDT",
    resolution=Resolution.HOUR,
    start_date=datetime(2020, 1, 1),
    end_date=datetime(2024, 12, 31)
)

# Download multiple symbols
symbols = [
    ("BTCUSDT", datetime(2018, 5, 1)),
    ("ETHUSDT", datetime(2018, 5, 1)),
    ("SOLUSDT", datetime(2020, 8, 11)),
]

results = downloader.download_multiple(
    symbols=symbols,
    resolution=Resolution.HOUR
)
```

#### Generate Quote Data

```python
from binance_lean import QuoteDataGenerator, Resolution, Market

# Initialize generator
generator = QuoteDataGenerator(
    data_dir="./data",
    market=Market.SPOT
)

# Generate quote data for single symbol
generator.generate_quote_from_trade(
    symbol="btcusdt",
    resolution=Resolution.HOUR
)

# Generate for multiple symbols
symbols = ["btcusdt", "ethusdt", "solusdt"]
results = generator.generate_multiple(symbols, Resolution.HOUR)

# Generate for all resolutions
generator.generate_all_resolutions(
    symbol="btcusdt",
    resolutions=[Resolution.MINUTE, Resolution.HOUR, Resolution.DAILY]
)
```

### Futures Markets

```python
from binance_lean import BinanceLeanDownloader, Market, Resolution
from datetime import datetime

# USD-M Futures (USDT-margined)
futures_downloader = BinanceLeanDownloader(
    data_dir="./data",
    market=Market.FUTURES_USD
)

futures_downloader.download_symbol(
    symbol="BTCUSDT",  # Perpetual contract
    resolution=Resolution.HOUR,
    start_date=datetime(2020, 1, 1)
)

# Coin-M Futures (Coin-margined)
coin_futures_downloader = BinanceLeanDownloader(
    data_dir="./data",
    market=Market.FUTURES_COIN
)

coin_futures_downloader.download_symbol(
    symbol="BTCUSD_PERP",
    resolution=Resolution.HOUR,
    start_date=datetime(2020, 1, 1)
)
```

## Data Format

Files follow QuantConnect LEAN's `LeanData` layout, so a LEAN backtest can read
them without conversion. Timestamps are UTC and CSV files have no header.

### Directory Structure

```
data/
├── crypto/                       # Spot market
│   └── binance/
│       ├── minute/
│       │   └── btcusdt/
│       │       ├── 20240101_trade.zip
│       │       └── 20240101_quote.zip
│       ├── hour/
│       │   ├── btcusdt_trade.zip
│       │   └── btcusdt_quote.zip
│       └── daily/
│           ├── btcusdt_trade.zip
│           └── btcusdt_quote.zip
└── cryptofuture/                 # USD-M and Coin-M futures
    └── binance/
        ├── minute/
        │   └── btcusdt/
        │       └── 20240101_trade.zip
        └── hour/
            ├── btcusdt_trade.zip
            └── btcusdt_quote.zip
```

Resolution-specific rules:

| Resolution | ZIP location | ZIP name | CSV entry |
|---|---|---|---|
| `minute` | `.../minute/<ticker>/` | `YYYYMMDD_trade.zip` (one per UTC day) | `YYYYMMDD_<ticker>_minute_trade.csv` |
| `hour` | `.../hour/` | `<ticker>_trade.zip` | `<ticker>.csv` (spot) |
| `daily` | `.../daily/` | `<ticker>_trade.zip` | `<ticker>.csv` (spot) |

### Trade Data Format

Hour and daily rows use `YYYYMMDD HH:MM`; minute rows use milliseconds since
UTC midnight, which is what LEAN's minute reader expects:

```csv
# hour / daily
20180501 00:00,9009.11,9019.71,8904.99,8938.01,1707.447469
20180501 01:00,8938.5,9014.99,8938.01,8975.02,1265.039689

# minute (1,800,000 ms = 00:30 UTC)
1800000,9009.11,9019.71,8904.99,8938.01,1707.447469
```

**Columns**: `Time, Open, High, Low, Close, Volume`

### Quote Data Format

```csv
20180501 00:00,9009.11,9019.71,8904.99,8938.01,0,9009.11,9019.71,8904.99,8938.01,0
```

**Columns**: `Time, Bid_Open, Bid_High, Bid_Low, Bid_Close, Last_Bid_Size, Ask_Open, Ask_High, Ask_Low, Ask_Close, Last_Ask_Size`

Quote rows use the same time column as trade rows for their resolution
(`YYYYMMDD HH:MM` for hour/daily, milliseconds since UTC midnight for minute).
Bid and ask prices use the trade OHLC because Binance does not publish
historical bid/ask bars for these markets. Sizes are written as `0`.

### Crypto Futures Entry Names

LEAN separates contract series by a contract tag in the CSV entry name:
`perp` for perpetual contracts and `YYYYMM` for dated contracts.

| Binance API symbol | LEAN ticker | Hour/daily entry |
|---|---|---|
| `BTCUSDT` | `btcusdt` | `btcusdt_trade_perp.csv` |
| `BTCUSDT_240927` (delivery 2024-09-27) | `btcusdt` | `btcusdt_trade_202409.csv` |
| `BTCUSD_PERP` (Coin-M) | `btcusd` | `btcusd_trade_perp.csv` |

For minute futures data the same tag goes at the end of the per-day entry, for
example `20240101_btcusdt_minute_trade_perp.csv`.

Pass either the Binance API symbol (`BTCUSD_PERP`) or the LEAN ticker
(`BTCUSD`) for Coin-M futures; the downloader maps it to the right API symbol
and the right LEAN file name.

## Why Generate Quote Data?

QuantConnect LEAN engine automatically requests both trade and quote data for crypto symbols. While backtests work with trade data alone, generating quote data eliminates warning messages and ensures 0% data request failures in LEAN logs.

**Before Quote Generation**:
```
DATA USAGE:: Failed data requests 6
DATA USAGE:: Failed data requests percentage 60%
```

**After Quote Generation**:
```
DATA USAGE:: Failed data requests 0
DATA USAGE:: Failed data requests percentage 0%
```

## Examples

See the [`examples/`](examples/) directory for complete usage examples:

- [`download_spot.py`](examples/download_spot.py) - Download spot market data
- [`download_futures.py`](examples/download_futures.py) - Download futures market data
- [`generate_quotes.py`](examples/generate_quotes.py) - Generate quote data
- [`complete_workflow.py`](examples/complete_workflow.py) - Full download + quote generation workflow

## Configuration

The library supports multiple configuration sources with intelligent fallback:

1. **Explicit parameters** (highest priority)
2. **lean.json** (QuantConnect LEAN config - auto-detected)
3. **~/.binance-lean-config** (user config file)
4. **Environment variables**
5. **Default values** (lowest priority)

### Automatic LEAN Integration

If you have a LEAN project with `lean.json`, the library automatically uses the `data-folder` setting:

```bash
cd /path/to/lean-project  # Contains lean.json
binance-lean download BTCUSDT --resolution hour --start-date 2020-01-01
# Data saved to the data-folder specified in lean.json!
```

### User Configuration File

Create `~/.binance-lean-config` for global settings:

```json
{
    "data_dir": "/home/user/lean-data",
    "rate_limit_delay": 0.1,
    "log_level": "INFO"
}
```

### Environment Variables

```bash
# Override data directory
export BINANCE_LEAN_DATA_DIR=/path/to/data

# Adjust rate limiting (seconds between requests)
export BINANCE_LEAN_RATE_LIMIT=0.1

# Set logging level
export BINANCE_LEAN_LOG_LEVEL=DEBUG
```

See [Configuration Guide](docs/CONFIGURATION.md) for complete details.

### Symbol Start Dates

Common Binance spot market symbol start dates:

| Symbol | Start Date | Notes |
|--------|------------|-------|
| BTCUSDT | 2018-05-01 | Bitcoin |
| ETHUSDT | 2018-05-01 | Ethereum |
| BNBUSDT | 2018-05-01 | Binance Coin |
| SOLUSDT | 2020-08-11 | Solana |
| ADAUSDT | 2018-04-17 | Cardano |

For futures markets, perpetual contracts typically start later. Check Binance's historical data availability.

## API Rate Limits

The downloader respects Binance API rate limits:

- **Spot**: 1200 requests per minute
- **Futures**: 2400 requests per minute
- **Default delay**: 100ms between requests (conservative)

Adjust with:

```python
downloader = BinanceLeanDownloader(
    data_dir="./data",
    market=Market.SPOT,
    rate_limit_delay=0.05  # 50ms delay
)
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=binance_lean --cov-report=html

# Run specific test file
pytest tests/test_downloader.py -v
```

## Troubleshooting

### No data retrieved

```
ERROR - No data retrieved for BTCUSDT
```

**Solution**: Verify symbol is correct and start date is after symbol's listing date.

### API errors

```
ERROR - API Error: 429 Client Error: Too Many Requests
```

**Solution**: Increase `rate_limit_delay` parameter.

### Missing dependencies

```
ModuleNotFoundError: No module named 'requests'
```

**Solution**: Install requirements: `pip install -r requirements.txt`

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

Please ensure:
- All tests pass (`pytest`)
- Code follows PEP 8 style guide
- New features include tests
- Documentation is updated

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Acknowledgments

- [QuantConnect LEAN](https://github.com/QuantConnect/Lean) - Algorithmic trading engine
- [Binance API](https://binance-docs.github.io/apidocs/) - Cryptocurrency market data

## Support

- 🐛 **Issues**: [GitHub Issues](https://github.com/yourusername/binance-lean-data-downloader/issues)
- 💬 **Discussions**: [GitHub Discussions](https://github.com/yourusername/binance-lean-data-downloader/discussions)
