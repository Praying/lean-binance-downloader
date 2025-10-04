"""
Quote Data Generator for QuantConnect LEAN

Generates Quote data files from Trade data to satisfy LEAN's data requirements.
For crypto markets without separate bid/ask historical data, uses trade prices
for both bid and ask.
"""

import zipfile
from pathlib import Path
from typing import Optional
import logging

from .constants import Resolution, Market, LEAN_ASSET_CLASSES, DEFAULT_DATA_DIR
from .config import get_config


logger = logging.getLogger(__name__)


class QuoteDataGenerator:
    """
    Generate Quote data from Trade data for QuantConnect LEAN.

    LEAN attempts to load both Trade and Quote data for crypto symbols.
    Since historical crypto spot/futures data typically only includes trade data (OHLCV),
    we generate synthetic quote data using trade prices for both bid and ask.

    Quote format: Time, Bid_Open, Bid_High, Bid_Low, Bid_Close, Last_Bid_Size,
                  Ask_Open, Ask_High, Ask_Low, Ask_Close, Last_Ask_Size
    """

    def __init__(
        self,
        data_dir: Optional[str] = None,
        market: Market = Market.SPOT,
    ):
        """
        Initialize quote generator

        Configuration priority:
        1. Explicit parameters
        2. lean.json (if found)
        3. ~/.binance-lean-config
        4. Environment variables
        5. Default values

        Args:
            data_dir: Root data directory (None = use config system)
            market: Market type (SPOT, FUTURES_USD, or FUTURES_COIN)
        """
        config = get_config()

        # Use explicit value or fall back to configuration
        self.data_dir = Path(data_dir if data_dir is not None else config.get_data_dir())
        self.market = market

        logger.info(f"Initialized quote generator: data_dir={self.data_dir}, market={market.value}")

    def generate_quote_from_trade(
        self,
        symbol: str,
        resolution: Resolution,
    ) -> bool:
        """
        Generate quote data file from existing trade data file

        Args:
            symbol: Trading pair (lowercase, e.g., 'btcusdt')
            resolution: Resolution enum (MINUTE, HOUR, DAILY)

        Returns:
            True if successful, False otherwise
        """
        symbol = symbol.lower()
        asset_class = LEAN_ASSET_CLASSES[self.market]

        # Paths
        data_path = self.data_dir / asset_class / "binance" / resolution.value
        trade_zip_path = data_path / f"{symbol}_trade.zip"
        quote_zip_path = data_path / f"{symbol}_quote.zip"

        if not trade_zip_path.exists():
            logger.error(f"Trade file not found: {trade_zip_path}")
            return False

        logger.info(f"Generating quote data for {symbol} ({resolution.value})")

        try:
            # Read trade data
            with zipfile.ZipFile(trade_zip_path, "r") as trade_zip:
                csv_files = [f for f in trade_zip.namelist() if f.endswith(".csv")]
                if not csv_files:
                    logger.error(f"No CSV file found in {trade_zip_path}")
                    return False

                csv_filename = csv_files[0]

                with trade_zip.open(csv_filename) as trade_csv:
                    trade_lines = trade_csv.read().decode("utf-8").strip().split("\n")

            # Convert trade data to quote data
            quote_lines = []
            for line in trade_lines:
                parts = line.split(",")
                if len(parts) != 6:
                    logger.warning(f"Unexpected line format: {line}")
                    continue

                time_str = parts[0]
                open_price = parts[1]
                high_price = parts[2]
                low_price = parts[3]
                close_price = parts[4]
                # volume = parts[5]  # Not used in quote data

                # Quote format: Time, Bid_Open, Bid_High, Bid_Low, Bid_Close, Last_Bid_Size,
                #               Ask_Open, Ask_High, Ask_Low, Ask_Close, Last_Ask_Size
                # Use trade prices for both bid and ask (no spread)
                quote_line = (
                    f"{time_str},{open_price},{high_price},{low_price},{close_price},0,"
                    f"{open_price},{high_price},{low_price},{close_price},0"
                )
                quote_lines.append(quote_line)

            # Create quote ZIP file
            with zipfile.ZipFile(quote_zip_path, "w", zipfile.ZIP_DEFLATED) as quote_zip:
                quote_csv_content = "\n".join(quote_lines)
                quote_zip.writestr(csv_filename, quote_csv_content)

            # Verify file was created
            if quote_zip_path.exists():
                size_mb = quote_zip_path.stat().st_size / (1024 * 1024)
                logger.info(
                    f"Created: {quote_zip_path} ({size_mb:.2f} MB, {len(quote_lines)} bars)"
                )
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error generating quote data: {e}")
            return False

    def generate_multiple(
        self,
        symbols: list,
        resolution: Resolution,
    ) -> dict:
        """
        Generate quote data for multiple symbols

        Args:
            symbols: List of symbol names (e.g., ['btcusdt', 'ethusdt'])
            resolution: Resolution enum

        Returns:
            Dictionary mapping symbol to success boolean
        """
        results = {}

        for symbol in symbols:
            success = self.generate_quote_from_trade(symbol, resolution)
            results[symbol] = success

        return results

    def generate_all_resolutions(
        self,
        symbol: str,
        resolutions: Optional[list] = None,
    ) -> dict:
        """
        Generate quote data for a symbol across multiple resolutions

        Args:
            symbol: Trading pair (lowercase, e.g., 'btcusdt')
            resolutions: List of Resolution enums (default: all resolutions)

        Returns:
            Dictionary mapping resolution to success boolean
        """
        if resolutions is None:
            resolutions = [Resolution.MINUTE, Resolution.HOUR, Resolution.DAILY]

        results = {}

        for resolution in resolutions:
            success = self.generate_quote_from_trade(symbol, resolution)
            results[resolution] = success

        return results
