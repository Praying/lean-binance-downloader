"""
Binance LEAN Data Downloader

A Python library for downloading Binance cryptocurrency data in QuantConnect LEAN format.
Supports both Spot and Futures markets with automatic Quote data generation.
"""

__version__ = "1.0.0"
__author__ = "Gui"
__license__ = "MIT"

from .downloader import BinanceLeanDownloader
from .quote_generator import QuoteDataGenerator
from .constants import Resolution, Market
from .config import get_config, Config

__all__ = [
    "BinanceLeanDownloader",
    "QuoteDataGenerator",
    "Resolution",
    "Market",
    "get_config",
    "Config",
]
