"""
Quote Data Generator for QuantConnect LEAN

Generates Quote files from Trade files so LEAN's crypto subscriptions find both
tick types. Historical Binance data only provides OHLCV trade bars, so bid and
ask use the same prices and sizes are zero.

Quote and trade files share the same layout rules because they come from
:mod:`binance_lean.lean_data`.
"""

import logging
import zipfile
from datetime import date
from pathlib import Path
from typing import List, Optional

from .config import get_config
from .constants import Market, Resolution
from .lean_data import (
    LeanSymbol,
    convert_trade_line_to_quote_line,
    generate_data_directory,
    generate_data_file,
    parse_minute_archive_day,
    read_lean_archive_lines,
    resolve_lean_symbol,
    write_lean_archive,
)


logger = logging.getLogger(__name__)


class QuoteDataGenerator:
    """
    Generate Quote data from Trade data for QuantConnect LEAN.

    LEAN requests both Trade and Quote data for crypto symbols. This generator
    reads existing trade archives and writes the matching quote archives.

    Quote format:
    ``Time,BidOpen,BidHigh,BidLow,BidClose,LastBidSize,
    AskOpen,AskHigh,AskLow,AskClose,LastAskSize``
    """

    def __init__(
        self,
        data_dir: Optional[str] = None,
        market: Market = Market.SPOT,
    ):
        """
        Initialize quote generator

        Args:
            data_dir: Root data directory (None = use config system)
            market: Market type (SPOT, FUTURES_USD, or FUTURES_COIN)
        """
        config = get_config()

        self.data_dir = Path(data_dir if data_dir is not None else config.get_data_dir())
        self.market = market

        logger.info(f"Initialized quote generator: data_dir={self.data_dir}, market={market.value}")

    def generate_quote_from_trade(
        self,
        symbol: str,
        resolution: Resolution,
    ) -> bool:
        """
        Generate quote data from existing trade data.

        Args:
            symbol: Binance symbol, case-insensitive (for example ``btcusdt``
                or ``ADAUSD_PERP``)
            resolution: Resolution enum (MINUTE, HOUR, DAILY)

        Returns:
            True if every quote archive was written, False otherwise
        """
        lean_symbol = resolve_lean_symbol(symbol, self.market)

        if resolution is Resolution.MINUTE:
            return self._generate_minute_quotes(lean_symbol)

        return self._generate_single_quote_file(lean_symbol, resolution)

    def _generate_single_quote_file(
        self,
        lean_symbol: LeanSymbol,
        resolution: Resolution,
    ) -> bool:
        """Generate the single quote archive used by hour and daily data."""
        trade_file = generate_data_file(
            data_dir=self.data_dir,
            market=self.market,
            resolution=resolution,
            lean_symbol=lean_symbol,
            day=None,
            tick_type="trade",
        )

        if not trade_file.path.exists():
            logger.error(f"Trade file not found: {trade_file.path}")
            return False

        logger.info(f"Generating quote data for {lean_symbol.ticker} ({resolution.value})")

        try:
            trade_lines = read_lean_archive_lines(trade_file.path, trade_file.entry_name)
            quote_lines = self._convert_trade_lines(trade_lines)
            if not quote_lines:
                logger.error(f"No usable trade lines in {trade_file.path}")
                return False

            quote_file = generate_data_file(
                data_dir=self.data_dir,
                market=self.market,
                resolution=resolution,
                lean_symbol=lean_symbol,
                day=None,
                tick_type="quote",
            )
            write_lean_archive(quote_file, quote_lines)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            logger.error(f"Error generating quote data: {error}")
            return False

        size_mb = quote_file.path.stat().st_size / (1024 * 1024)
        logger.info(
            f"Created: {quote_file.path} "
            f"(entry {quote_file.entry_name}, {len(quote_lines)} bars, {size_mb:.2f} MB)"
        )
        return True

    def _generate_minute_quotes(self, lean_symbol: LeanSymbol) -> bool:
        """Generate one quote archive per UTC day of minute trade data."""
        trade_directory = generate_data_directory(
            data_dir=self.data_dir,
            market=self.market,
            resolution=Resolution.MINUTE,
            lean_symbol=lean_symbol,
        )

        if not trade_directory.exists():
            logger.error(f"Trade directory not found: {trade_directory}")
            return False

        trade_archives_by_day = {}
        for trade_archive in sorted(trade_directory.glob("*_trade.zip")):
            day = parse_minute_archive_day(trade_archive)
            if day is None:
                logger.debug(f"Ignoring archive with an unexpected name: {trade_archive}")
                continue
            trade_archives_by_day[day] = trade_archive

        if not trade_archives_by_day:
            logger.error(f"No minute trade archives found in {trade_directory}")
            return False

        logger.info(
            f"Generating minute quote data for {lean_symbol.ticker} "
            f"from {len(trade_archives_by_day)} archive(s)"
        )

        generated_all = True
        for day in sorted(trade_archives_by_day):
            trade_archive = trade_archives_by_day[day]
            if not self._generate_minute_quote_file(lean_symbol, day, trade_archive):
                generated_all = False

        return generated_all

    def _generate_minute_quote_file(
        self,
        lean_symbol: LeanSymbol,
        day: date,
        trade_archive: Path,
    ) -> bool:
        """Generate one day of minute quote data."""
        trade_file = generate_data_file(
            data_dir=self.data_dir,
            market=self.market,
            resolution=Resolution.MINUTE,
            lean_symbol=lean_symbol,
            day=day,
            tick_type="trade",
        )

        try:
            trade_lines = read_lean_archive_lines(trade_archive, trade_file.entry_name)
            quote_lines = self._convert_trade_lines(trade_lines)
            if not quote_lines:
                logger.error(f"No usable trade lines in {trade_archive}")
                return False

            quote_file = generate_data_file(
                data_dir=self.data_dir,
                market=self.market,
                resolution=Resolution.MINUTE,
                lean_symbol=lean_symbol,
                day=day,
                tick_type="quote",
            )
            write_lean_archive(quote_file, quote_lines)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            logger.error(f"Error generating quote data for {trade_archive}: {error}")
            return False

        logger.info(
            f"Created: {quote_file.path} "
            f"(entry {quote_file.entry_name}, {len(quote_lines)} bars)"
        )
        return True

    @staticmethod
    def _convert_trade_lines(trade_lines: List[str]) -> List[str]:
        """Convert trade CSV lines into quote CSV lines, skipping malformed ones."""
        quote_lines = []
        for trade_line in trade_lines:
            try:
                quote_lines.append(convert_trade_line_to_quote_line(trade_line))
            except ValueError as error:
                logger.warning(f"Skipping malformed trade line: {error}")
        return quote_lines

    def generate_multiple(
        self,
        symbols: list,
        resolution: Resolution,
    ) -> dict:
        """
        Generate quote data for multiple symbols.

        Args:
            symbols: List of symbol names (for example ``["btcusdt", "ethusdt"]``)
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
        Generate quote data for a symbol across multiple resolutions.

        Args:
            symbol: Binance symbol, case-insensitive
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
