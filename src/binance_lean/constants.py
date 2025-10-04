"""
Constants for Binance LEAN Data Downloader
"""

from enum import Enum
from typing import Dict


class Resolution(Enum):
    """Data resolution types"""
    MINUTE = "minute"
    HOUR = "hour"
    DAILY = "daily"


class Market(Enum):
    """Market types"""
    SPOT = "spot"
    FUTURES_USD = "futures-usd"  # USDT-margined futures
    FUTURES_COIN = "futures-coin"  # Coin-margined futures


# Binance API intervals mapping
BINANCE_INTERVALS: Dict[Resolution, str] = {
    Resolution.MINUTE: "1m",
    Resolution.HOUR: "1h",
    Resolution.DAILY: "1d",
}

# Binance API endpoints
BINANCE_ENDPOINTS: Dict[Market, str] = {
    Market.SPOT: "https://api.binance.com/api/v3/klines",
    Market.FUTURES_USD: "https://fapi.binance.com/fapi/v1/klines",
    Market.FUTURES_COIN: "https://dapi.binance.com/dapi/v1/klines",
}

# LEAN directory structure mapping
LEAN_ASSET_CLASSES: Dict[Market, str] = {
    Market.SPOT: "crypto",
    Market.FUTURES_USD: "cryptofuture",
    Market.FUTURES_COIN: "cryptofuture",
}

# Rate limiting (requests per minute)
RATE_LIMIT_DELAY = 0.1  # 100ms between requests (conservative)

# Binance API limits
MAX_KLINES_PER_REQUEST = 1000

# Default data directory
DEFAULT_DATA_DIR = "./data"
