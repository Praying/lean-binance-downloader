"""
Binance Data Downloader for QuantConnect LEAN

Downloads cryptocurrency data from the Binance API and writes it in the exact
layout LEAN expects on disk. Supports Spot, USD-M Futures, and Coin-M Futures.
"""

import logging
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

from .config import get_config
from .constants import (
    BINANCE_ENDPOINTS,
    BINANCE_INTERVALS,
    MAX_KLINES_PER_REQUEST,
    Market,
    Resolution,
)
from .lean_data import (
    LeanDataFile,
    LeanSymbol,
    ensure_utc,
    format_trade_line,
    generate_data_file,
    resolve_lean_symbol,
    timestamp_milliseconds_to_utc,
    write_lean_archive,
)


logger = logging.getLogger(__name__)

UTC = timezone.utc


class BinanceLeanDownloader:
    """
    Download Binance cryptocurrency data in QuantConnect LEAN format.

    Output layout (mirrors LEAN's ``LeanData`` naming rules):

    * Hour/Daily: ``{asset_class}/binance/{resolution}/{ticker}_trade.zip``
    * Minute: ``{asset_class}/binance/minute/{ticker}/YYYYMMDD_trade.zip``
    * Crypto futures entries carry a contract tag: ``ticker_trade_perp.csv`` for
      perpetuals and ``ticker_trade_YYYYMM.csv`` for dated contracts

    ``asset_class`` is ``crypto`` for Spot and ``cryptofuture`` for Futures.
    Timestamps are UTC. Minute bars use milliseconds since UTC midnight; hour
    and daily bars use ``YYYYMMDD HH:MM``.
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
        Download and save symbol data in LEAN format.

        Args:
            symbol: Binance symbol, for example ``BTCUSDT`` or ``ADAUSD_PERP``
            resolution: Resolution enum (MINUTE, HOUR, DAILY)
            start_date: Start date for data. Naive values are treated as UTC.
            end_date: End date for data (default: now). Naive values are treated as UTC.

        Returns:
            True if at least one file was written, False otherwise
        """
        lean_symbol = resolve_lean_symbol(symbol, self.market)
        start_utc = ensure_utc(start_date)
        end_utc = ensure_utc(end_date) if end_date is not None else datetime.now(tz=UTC)

        if start_utc >= end_utc:
            logger.error(
                f"Start date {start_utc.isoformat()} must be before end date {end_utc.isoformat()}"
            )
            return False

        logger.info(f"Downloading {lean_symbol.binance_symbol} - {resolution.value} - {self.market.value}")
        logger.info(f"From: {start_utc:%Y-%m-%d %H:%M} UTC To: {end_utc:%Y-%m-%d %H:%M} UTC")

        klines = self._fetch_klines(lean_symbol.binance_symbol, resolution, start_utc, end_utc)
        if not klines:
            logger.error(f"No data retrieved for {lean_symbol.binance_symbol}")
            return False

        trade_files = self._build_trade_files(lean_symbol, resolution, klines)
        if not trade_files:
            logger.error(
                f"No closed {resolution.value} bars available for {lean_symbol.binance_symbol}"
            )
            return False

        total_bars = sum(len(lines) for _, lines in trade_files)
        logger.info(f"Downloaded {total_bars} bars across {len(trade_files)} archive(s)")

        for data_file, lines in trade_files:
            write_lean_archive(data_file, lines)
            size_mb = data_file.path.stat().st_size / (1024 * 1024)
            logger.info(
                f"Saved: {data_file.path} "
                f"(entry {data_file.entry_name}, {len(lines)} bars, {size_mb:.2f} MB)"
            )

        return True

    def _fetch_klines(
        self,
        symbol: str,
        resolution: Resolution,
        start_date: datetime,
        end_date: datetime,
    ) -> List[List]:
        """
        Fetch klines from the Binance API with pagination.

        Returns raw Binance klines sorted by open time. Duplicates and
        still-forming candles are removed later when the files are built.
        """
        interval = BINANCE_INTERVALS[resolution]
        start_time_milliseconds = int(ensure_utc(start_date).timestamp() * 1000)
        end_time_milliseconds = int(ensure_utc(end_date).timestamp() * 1000)
        all_klines: List[List] = []

        current_start_milliseconds = start_time_milliseconds
        batch_count = 0

        while current_start_milliseconds < end_time_milliseconds:
            batch_count += 1

            params = {
                "symbol": symbol,
                "interval": interval,
                "startTime": current_start_milliseconds,
                "endTime": end_time_milliseconds,
                "limit": MAX_KLINES_PER_REQUEST,
            }

            try:
                response = requests.get(self.api_url, params=params, timeout=30)
                response.raise_for_status()
                klines = response.json()
            except requests.exceptions.RequestException as error:
                logger.error(f"API Error: {error}")
                break
            except ValueError as error:
                logger.error(f"Invalid API response: {error}")
                break

            if not klines:
                break

            all_klines.extend(klines)

            last_open_time_milliseconds = int(klines[-1][0])
            current_start_milliseconds = last_open_time_milliseconds + 1

            logger.debug(
                f"Batch {batch_count}: {len(klines)} candles (Total: {len(all_klines)})"
            )

            if len(klines) < MAX_KLINES_PER_REQUEST:
                break

            time.sleep(self.rate_limit_delay)

        return all_klines

    def _build_trade_files(
        self,
        lean_symbol: LeanSymbol,
        resolution: Resolution,
        klines: List[List],
    ) -> List[Tuple[LeanDataFile, List[str]]]:
        """
        Group klines into the LEAN archives that will hold them.

        Minute data is grouped by UTC day because LEAN expects one archive per
        day. Hour and daily data produce a single archive per symbol.
        """
        completed_klines = self._select_completed_klines(klines)
        lines_by_day: Dict[Optional[date], List[str]] = {}

        for kline in completed_klines:
            bar_time = timestamp_milliseconds_to_utc(int(kline[0]))
            line = self._format_kline(kline, resolution)
            day_key = bar_time.date() if resolution is Resolution.MINUTE else None
            lines_by_day.setdefault(day_key, []).append(line)

        ordered_days = sorted(
            lines_by_day,
            key=lambda value: date.min if value is None else value,
        )

        trade_files: List[Tuple[LeanDataFile, List[str]]] = []
        for day in ordered_days:
            data_file = generate_data_file(
                data_dir=self.data_dir,
                market=self.market,
                resolution=resolution,
                lean_symbol=lean_symbol,
                day=day,
                tick_type="trade",
            )
            trade_files.append((data_file, lines_by_day[day]))

        return trade_files

    @staticmethod
    def _select_completed_klines(klines: List[List]) -> List[List]:
        """Drop duplicates and candles whose close time is still in the future."""
        now_milliseconds = int(datetime.now(tz=UTC).timestamp() * 1000)
        klines_by_open_time = {int(kline[0]): kline for kline in klines}

        return [
            klines_by_open_time[open_time]
            for open_time in sorted(klines_by_open_time)
            if int(klines_by_open_time[open_time][6]) <= now_milliseconds
        ]

    def _format_kline(self, kline: List, resolution: Resolution) -> str:
        """Convert one Binance kline into a LEAN TradeBar CSV line."""
        bar_time = timestamp_milliseconds_to_utc(int(kline[0]))
        return format_trade_line(
            bar_time=bar_time,
            resolution=resolution,
            open_price=kline[1],
            high_price=kline[2],
            low_price=kline[3],
            close_price=kline[4],
            volume=kline[5],
        )

    def _convert_to_lean_format(self, klines: List[List], resolution: Resolution) -> List[str]:
        """
        Convert Binance klines to LEAN CSV lines. Kept as a small, pure helper
        so the time and number formatting can be inspected without I/O.
        """
        return [self._format_kline(kline, resolution) for kline in klines]

    def download_multiple(
        self,
        symbols: List[tuple],
        resolution: Resolution,
        end_date: Optional[datetime] = None,
    ) -> dict:
        """
        Download multiple symbols with different start dates.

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
