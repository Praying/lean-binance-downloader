"""
LEAN data-file layout for Binance market data.

This module is the single source of truth for how Bars are written to disk. It
mirrors QuantConnect LEAN's naming rules, which differ by resolution:

* ``minute`` files are one ZIP per UTC day inside a per-symbol directory, and
  the first CSV column is milliseconds since UTC midnight.
* ``hour`` and ``daily`` files are one ZIP per symbol directly inside the
  resolution directory, and the first CSV column is ``yyyyMMdd HH:mm``.

Crypto futures add a contract tag to each CSV entry (``perp`` for perpetual
contracts, ``YYYYMM`` for dated ones). See LEAN's ``LeanData`` class:
``GenerateRelativeZipFileDirectory``, ``GenerateZipFileName``,
``GenerateZipEntryName`` and ``GenerateLine``.
"""

import logging
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Optional, Sequence, Union

from .constants import LEAN_ASSET_CLASSES, Market, Resolution


logger = logging.getLogger(__name__)

UTC = timezone.utc

CONTRACT_EXPIRY_PATTERN = re.compile(r"^(?P<ticker>.+)_(?P<expiry>\d{6})$")
MINUTE_ARCHIVE_PATTERN = re.compile(r"^(?P<day>\d{8})_(?P<tick_type>trade|quote)\.zip$")
PERPETUAL_SUFFIX = "_PERP"


@dataclass(frozen=True)
class LeanSymbol:
    """A Binance symbol translated into the names LEAN uses on disk."""

    ticker: str
    expiration_tag: str
    binance_symbol: str


@dataclass(frozen=True)
class LeanDataFile:
    """A ZIP archive and the CSV entry name LEAN looks for inside it."""

    path: Path
    entry_name: str


def ensure_utc(value: datetime) -> datetime:
    """Return ``value`` in UTC, treating naive datetimes as already UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def timestamp_milliseconds_to_utc(timestamp_milliseconds: int) -> datetime:
    """Convert a Binance millisecond timestamp to an aware UTC datetime."""
    return datetime.fromtimestamp(timestamp_milliseconds / 1000, tz=UTC)


def resolve_lean_symbol(symbol: str, market: Market) -> LeanSymbol:
    """
    Translate a user-supplied symbol into its LEAN ticker, expiration tag, and
    the symbol expected by the Binance API.

    LEAN names coin-margined perpetual contracts without the ``_PERP`` suffix
    that Binance uses, for example ``ADAUSD_PERP`` on the API is ``ADAUSD`` in
    LEAN. USDT-margined perpetuals keep their Binance ticker.
    """
    normalized_symbol = symbol.strip().upper()
    if not normalized_symbol:
        raise ValueError("symbol must not be empty")

    if market is Market.SPOT:
        return LeanSymbol(
            ticker=normalized_symbol.lower(),
            expiration_tag="",
            binance_symbol=normalized_symbol,
        )

    ticker, expiration_tag = _split_contract_symbol(normalized_symbol)

    if market is Market.FUTURES_COIN and not normalized_symbol.endswith(PERPETUAL_SUFFIX) and expiration_tag == "perp":
        binance_symbol = f"{normalized_symbol}{PERPETUAL_SUFFIX}"
    else:
        binance_symbol = normalized_symbol

    return LeanSymbol(
        ticker=ticker.lower(),
        expiration_tag=expiration_tag,
        binance_symbol=binance_symbol,
    )


def _split_contract_symbol(symbol: str) -> tuple:
    """
    Split ``ADAUSD_PERP`` or ``BTCUSDT_240927`` into ticker and LEAN's contract
    tag. Binance suffixes dated contracts with the delivery date (``240927``);
    LEAN names the entry by contract month (``202409``).
    """
    if symbol.endswith(PERPETUAL_SUFFIX):
        return symbol[: -len(PERPETUAL_SUFFIX)], "perp"

    match = CONTRACT_EXPIRY_PATTERN.match(symbol)
    if match:
        delivery_date = datetime.strptime(match.group("expiry"), "%y%m%d")
        return match.group("ticker"), delivery_date.strftime("%Y%m")

    return symbol, "perp"


def generate_data_directory(
    data_dir: Union[str, Path],
    market: Market,
    resolution: Resolution,
    lean_symbol: LeanSymbol,
) -> Path:
    """Return the directory that holds a symbol's ZIP files for a resolution."""
    directory = Path(data_dir) / LEAN_ASSET_CLASSES[market] / "binance" / resolution.value
    if resolution is Resolution.MINUTE:
        return directory / lean_symbol.ticker
    return directory


def generate_data_file(
    data_dir: Union[str, Path],
    market: Market,
    resolution: Resolution,
    lean_symbol: LeanSymbol,
    day: Optional[date],
    tick_type: str,
) -> LeanDataFile:
    """
    Return the ZIP path and CSV entry name LEAN expects for one symbol.

    ``day`` is required for minute resolution because LEAN stores minute data
    in one archive per day. Hour and daily data ignore ``day``, since both live
    in a single per-symbol archive.
    """
    normalized_tick_type = tick_type.strip().lower()
    if normalized_tick_type not in ("trade", "quote"):
        raise ValueError(f"unsupported tick type: {tick_type!r}")

    directory = generate_data_directory(data_dir, market, resolution, lean_symbol)

    if resolution is Resolution.MINUTE:
        if day is None:
            raise ValueError("minute-resolution files require a day")
        formatted_day = day.strftime("%Y%m%d")
        archive_name = f"{formatted_day}_{normalized_tick_type}.zip"
        entry_name = f"{formatted_day}_{lean_symbol.ticker}_{resolution.value}_{normalized_tick_type}"
        if lean_symbol.expiration_tag:
            entry_name = f"{entry_name}_{lean_symbol.expiration_tag}"
        entry_name = f"{entry_name}.csv"
    else:
        archive_name = f"{lean_symbol.ticker}_{normalized_tick_type}.zip"
        if lean_symbol.expiration_tag:
            entry_name = f"{lean_symbol.ticker}_{normalized_tick_type}_{lean_symbol.expiration_tag}.csv"
        else:
            entry_name = f"{lean_symbol.ticker}.csv"

    return LeanDataFile(path=directory / archive_name, entry_name=entry_name)


def parse_minute_archive_day(archive_path: Union[str, Path]) -> Optional[date]:
    """Extract the UTC day from a ``YYYYMMDD_trade.zip`` or ``_quote.zip`` name."""
    match = MINUTE_ARCHIVE_PATTERN.match(Path(archive_path).name)
    if not match:
        return None
    return datetime.strptime(match.group("day"), "%Y%m%d").date()


def format_lean_number(value: Union[str, int, float, Decimal]) -> str:
    """
    Format a number with LEAN's invariant-culture expectation.

    ``str(float)`` switches to scientific notation for small prices such as
    ``1e-05``, which LEAN's ``decimal.Parse`` rejects. Formatting a
    :class:`~decimal.Decimal` with ``"f"`` always yields plain decimal digits.
    """
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except InvalidOperation as error:
        raise ValueError(f"invalid numeric value: {value!r}") from error
    return format(decimal_value, "f")


def format_time_column(bar_time: datetime, resolution: Resolution) -> str:
    """Format the first CSV column the way LEAN's reader expects."""
    utc_time = ensure_utc(bar_time)
    if resolution is Resolution.MINUTE:
        milliseconds_since_midnight = (
            (utc_time.hour * 3600 + utc_time.minute * 60 + utc_time.second) * 1000
            + utc_time.microsecond // 1000
        )
        return str(milliseconds_since_midnight)
    return utc_time.strftime("%Y%m%d %H:%M")


def format_trade_line(
    bar_time: datetime,
    resolution: Resolution,
    open_price: Union[str, int, float, Decimal],
    high_price: Union[str, int, float, Decimal],
    low_price: Union[str, int, float, Decimal],
    close_price: Union[str, int, float, Decimal],
    volume: Union[str, int, float, Decimal],
) -> str:
    """Build one TradeBar CSV line: ``Time,Open,High,Low,Close,Volume``."""
    return ",".join(
        (
            format_time_column(bar_time, resolution),
            format_lean_number(open_price),
            format_lean_number(high_price),
            format_lean_number(low_price),
            format_lean_number(close_price),
            format_lean_number(volume),
        )
    )


def format_quote_line(
    time_column: str,
    open_price: Union[str, int, float, Decimal],
    high_price: Union[str, int, float, Decimal],
    low_price: Union[str, int, float, Decimal],
    close_price: Union[str, int, float, Decimal],
) -> str:
    """
    Build one QuoteBar CSV line using trade prices for both sides of the book.

    LEAN crypto quote fields are:
    ``Time,BidOpen,BidHigh,BidLow,BidClose,LastBidSize,
    AskOpen,AskHigh,AskLow,AskClose,LastAskSize``.
    """
    formatted_open = format_lean_number(open_price)
    formatted_high = format_lean_number(high_price)
    formatted_low = format_lean_number(low_price)
    formatted_close = format_lean_number(close_price)
    return (
        f"{time_column},{formatted_open},{formatted_high},{formatted_low},{formatted_close},0,"
        f"{formatted_open},{formatted_high},{formatted_low},{formatted_close},0"
    )


def convert_trade_line_to_quote_line(trade_line: str) -> str:
    """Convert a six-column trade line into an eleven-column quote line."""
    columns = [column.strip() for column in trade_line.split(",")]
    if len(columns) != 6:
        raise ValueError(f"expected 6 trade columns, got {len(columns)}: {trade_line!r}")

    time_column, open_price, high_price, low_price, close_price, _volume = columns
    return format_quote_line(time_column, open_price, high_price, low_price, close_price)


def write_lean_archive(data_file: LeanDataFile, lines: Sequence[str]) -> None:
    """
    Write CSV lines into the ZIP entry LEAN expects.

    A crypto-futures ZIP can hold one entry per contract for the same ticker
    (for example ``btcusdt_trade_perp.csv`` and ``btcusdt_trade_202409.csv``).
    Existing entries other than the one being written are preserved so
    downloading a dated contract does not erase the perpetual history.
    """
    if not lines:
        raise ValueError(f"refusing to write an empty archive: {data_file.path}")

    preserved_entries = {}
    if data_file.path.exists():
        try:
            with zipfile.ZipFile(data_file.path, "r") as existing_archive:
                for entry_name in existing_archive.namelist():
                    if entry_name != data_file.entry_name:
                        preserved_entries[entry_name] = existing_archive.read(entry_name)
        except zipfile.BadZipFile:
            logger.warning(f"Replacing unreadable archive: {data_file.path}")

    data_file.path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(data_file.path, "w", zipfile.ZIP_DEFLATED) as archive:
        for entry_name, content in preserved_entries.items():
            archive.writestr(entry_name, content)
        archive.writestr(data_file.entry_name, "\n".join(lines))


def read_lean_archive_lines(archive_path: Union[str, Path], entry_name: str) -> List[str]:
    """
    Read non-empty CSV lines from a LEAN archive.

    Archives written by older versions of this project used a different entry
    name. When the expected entry is missing, fall back to a single CSV entry if
    there is exactly one, so quote generation still works on existing data.
    """
    with zipfile.ZipFile(archive_path, "r") as archive:
        available_entries = archive.namelist()
        resolved_entry = entry_name
        if resolved_entry not in available_entries:
            csv_entries = [name for name in available_entries if name.lower().endswith(".csv")]
            if len(csv_entries) != 1:
                raise ValueError(
                    f"archive {archive_path} has no {entry_name!r} entry and "
                    f"{len(csv_entries)} CSV entries to fall back to"
                )
            resolved_entry = csv_entries[0]
        content = archive.read(resolved_entry).decode("utf-8")

    return [line.strip() for line in content.splitlines() if line.strip()]
