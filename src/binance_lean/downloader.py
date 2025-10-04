"""
Binance Data Downloader for QuantConnect LEAN

Downloads cryptocurrency data from Binance API and saves in LEAN format.
Supports Spot and Futures markets.
"""

import requests
from datetime import datetime, timedelta
import zipfile
import time
from pathlib import Path
from typing import List, Optional
import logging

from .constants import (
    Resolution,
    Market,
    BINANCE_INTERVALS,
    BINANCE_ENDPOINTS,
    LEAN_ASSET_CLASSES,
    RATE_LIMIT_DELAY,
    MAX_KLINES_PER_REQUEST,
    DEFAULT_DATA_DIR,
)
from .config import get_config


logger = logging.getLogger(__name__)


class BinanceLeanDownloader:
    """
    Download Binance cryptocurrency data in QuantConnect LEAN format.

    Supports:
    - Spot markets (crypto/)
    - USD-M Futures (cryptofuture/)
    - Coin-M Futures (cryptofuture/)

    Data format: YYYYMMDD HH:MM,Open,High,Low,Close,Volume
    File structure: data/{asset_class}/binance/{resolution}/{symbol}_trade.zip
    """

    def __init__(
        self,
        data_dir: Optional[str] = None,
        market: Market = Market.SPOT,
        rate_limit_delay: Optional[float] = None,
    ):
        """
        Initialize downloader

        Configuration priority:
        1. Explicit parameters
        2. lean.json (if found)
        3. ~/.binance-lean-config
        4. Environment variables
        5. Default values

        Args:
            data_dir: Root data directory (None = use config system)
            market: Market type (SPOT, FUTURES_USD, or FUTURES_COIN)
            rate_limit_delay: Delay between API requests in seconds (None = use config)
        """
        config = get_config()

        # Use explicit values or fall back to configuration
        self.data_dir = Path(data_dir if data_dir is not None else config.get_data_dir())
        self.market = market
        self.rate_limit_delay = (
            rate_limit_delay if rate_limit_delay is not None else config.get_rate_limit_delay()
        )
        self.api_url = BINANCE_ENDPOINTS[market]

        logger.info(f"Initialized downloader: data_dir={self.data_dir}, market={market.value}")

    def download_symbol(
        self,
        symbol: str,
        resolution: Resolution,
        start_date: datetime,
        end_date: Optional[datetime] = None,
    ) -> bool:
        """
        Download and save symbol data in LEAN format

        Args:
            symbol: Trading pair (e.g., 'BTCUSDT' for spot, 'BTCUSDT' for futures)
            resolution: Resolution enum (MINUTE, HOUR, DAILY)
            start_date: Start date for data
            end_date: End date for data (default: now)

        Returns:
            True if successful, False otherwise
        """
        if end_date is None:
            end_date = datetime.now()

        logger.info(f"Downloading {symbol} - {resolution.value} - {self.market.value}")
        logger.info(f"From: {start_date.strftime('%Y-%m-%d')} To: {end_date.strftime('%Y-%m-%d')}")

        # Download data from Binance API
        klines = self._fetch_klines(symbol, resolution, start_date, end_date)

        if not klines:
            logger.error(f"No data retrieved for {symbol}")
            return False

        logger.info(f"Downloaded {len(klines)} candles")

        # Convert to LEAN CSV format
        lean_data = self._convert_to_lean_format(klines)

        # Save to ZIP file
        success = self._save_to_zip(symbol.lower(), resolution, lean_data)

        if success:
            logger.info(f"Successfully saved {symbol} {resolution.value} data")
        else:
            logger.error(f"Failed to save {symbol} {resolution.value} data")

        return success

    def _fetch_klines(
        self,
        symbol: str,
        resolution: Resolution,
        start_date: datetime,
        end_date: datetime,
    ) -> List[List]:
        """
        Fetch klines from Binance API with pagination

        Args:
            symbol: Trading pair
            resolution: Resolution enum
            start_date: Start datetime
            end_date: End datetime

        Returns:
            List of kline data (each kline is a list of values)
        """
        interval = BINANCE_INTERVALS[resolution]
        all_klines = []

        current_start = start_date
        batch_count = 0

        while current_start < end_date:
            batch_count += 1

            params = {
                "symbol": symbol,
                "interval": interval,
                "startTime": int(current_start.timestamp() * 1000),
                "endTime": int(end_date.timestamp() * 1000),
                "limit": MAX_KLINES_PER_REQUEST,
            }

            try:
                response = requests.get(self.api_url, params=params, timeout=30)
                response.raise_for_status()

                klines = response.json()

                if not klines:
                    break

                all_klines.extend(klines)

                # Update start time for next batch
                last_timestamp = klines[-1][0]
                current_start = datetime.fromtimestamp(
                    last_timestamp / 1000
                ) + timedelta(milliseconds=1)

                logger.debug(
                    f"Batch {batch_count}: {len(klines)} candles (Total: {len(all_klines)})"
                )

                # Rate limiting
                time.sleep(self.rate_limit_delay)

            except requests.exceptions.RequestException as e:
                logger.error(f"API Error: {e}")
                break

        return all_klines

    def _convert_to_lean_format(self, klines: List[List]) -> List[str]:
        """
        Convert Binance klines to LEAN CSV format

        Binance kline format:
        [
            Open time (ms),
            Open,
            High,
            Low,
            Close,
            Volume,
            Close time,
            Quote asset volume,
            Number of trades,
            Taker buy base volume,
            Taker buy quote volume,
            Ignore
        ]

        LEAN format: YYYYMMDD HH:MM,Open,High,Low,Close,Volume

        Args:
            klines: List of kline arrays from Binance

        Returns:
            List of LEAN-formatted CSV lines
        """
        lean_lines = []

        for kline in klines:
            timestamp_ms = kline[0]
            open_price = float(kline[1])
            high = float(kline[2])
            low = float(kline[3])
            close = float(kline[4])
            volume = float(kline[5])

            # Convert timestamp to datetime
            dt = datetime.fromtimestamp(timestamp_ms / 1000)

            # LEAN timestamp format
            lean_timestamp = dt.strftime("%Y%m%d %H:%M")

            # Create CSV line
            line = f"{lean_timestamp},{open_price},{high},{low},{close},{volume}"
            lean_lines.append(line)

        return lean_lines

    def _save_to_zip(
        self, symbol: str, resolution: Resolution, lean_data: List[str]
    ) -> bool:
        """
        Save data to ZIP file in LEAN directory structure

        Directory structure:
        - Spot: data/crypto/binance/{resolution}/{symbol}_trade.zip
        - Futures: data/cryptofuture/binance/{resolution}/{symbol}_trade.zip

        Inside ZIP: {symbol}.csv

        Args:
            symbol: Symbol name (lowercase)
            resolution: Resolution enum
            lean_data: List of LEAN-formatted CSV lines

        Returns:
            True if successful, False otherwise
        """
        # Determine asset class directory
        asset_class = LEAN_ASSET_CLASSES[self.market]

        # Create directory structure
        output_dir = self.data_dir / asset_class / "binance" / resolution.value
        output_dir.mkdir(parents=True, exist_ok=True)

        # Output file paths
        zip_filename = f"{symbol}_trade.zip"
        zip_path = output_dir / zip_filename
        csv_filename = f"{symbol}.csv"

        try:
            # Create ZIP file
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                csv_content = "\n".join(lean_data)
                zf.writestr(csv_filename, csv_content)

            # Verify file was created
            if zip_path.exists():
                size_mb = zip_path.stat().st_size / (1024 * 1024)
                logger.info(f"Saved: {zip_path} ({size_mb:.2f} MB)")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error saving ZIP: {e}")
            return False

    def download_multiple(
        self,
        symbols: List[tuple],
        resolution: Resolution,
        end_date: Optional[datetime] = None,
    ) -> dict:
        """
        Download multiple symbols with different start dates

        Args:
            symbols: List of (symbol, start_date) tuples
            resolution: Resolution enum
            end_date: End date for all symbols (default: now)

        Returns:
            Dictionary mapping symbol to success boolean
        """
        results = {}

        for symbol, start_date in symbols:
            success = self.download_symbol(symbol, resolution, start_date, end_date)
            results[symbol] = success

        return results
