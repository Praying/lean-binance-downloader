"""
Unit tests for the LEAN file-layout helpers.
"""

import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from binance_lean.constants import Market, Resolution
from binance_lean.lean_data import (
    convert_trade_line_to_quote_line,
    format_lean_number,
    format_time_column,
    generate_data_file,
    parse_minute_archive_day,
    resolve_lean_symbol,
    timestamp_milliseconds_to_utc,
)


class TestResolveLeanSymbol(unittest.TestCase):
    def test_spot_symbol_keeps_binance_ticker(self):
        lean_symbol = resolve_lean_symbol("btcusdt", Market.SPOT)

        self.assertEqual(lean_symbol.ticker, "btcusdt")
        self.assertEqual(lean_symbol.expiration_tag, "")
        self.assertEqual(lean_symbol.binance_symbol, "BTCUSDT")

    def test_usd_futures_perpetual_keeps_binance_ticker(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT", Market.FUTURES_USD)

        self.assertEqual(lean_symbol.ticker, "btcusdt")
        self.assertEqual(lean_symbol.expiration_tag, "perp")
        self.assertEqual(lean_symbol.binance_symbol, "BTCUSDT")

    def test_usd_futures_dated_contract_uses_lean_contract_month(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT_240927", Market.FUTURES_USD)

        self.assertEqual(lean_symbol.ticker, "btcusdt")
        self.assertEqual(lean_symbol.expiration_tag, "202409")
        self.assertEqual(lean_symbol.binance_symbol, "BTCUSDT_240927")

    def test_coin_futures_binance_symbol_drops_perp_suffix_for_lean(self):
        lean_symbol = resolve_lean_symbol("ADAUSD_PERP", Market.FUTURES_COIN)

        self.assertEqual(lean_symbol.ticker, "adausd")
        self.assertEqual(lean_symbol.expiration_tag, "perp")
        self.assertEqual(lean_symbol.binance_symbol, "ADAUSD_PERP")

    def test_coin_futures_lean_ticker_adds_perp_suffix_for_api(self):
        lean_symbol = resolve_lean_symbol("ADAUSD", Market.FUTURES_COIN)

        self.assertEqual(lean_symbol.ticker, "adausd")
        self.assertEqual(lean_symbol.expiration_tag, "perp")
        self.assertEqual(lean_symbol.binance_symbol, "ADAUSD_PERP")


class TestGenerateDataFile(unittest.TestCase):
    def test_spot_hour_file(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT", Market.SPOT)

        data_file = generate_data_file(
            "/data",
            Market.SPOT,
            Resolution.HOUR,
            lean_symbol,
            day=None,
            tick_type="trade",
        )

        self.assertEqual(data_file.path, Path("/data/crypto/binance/hour/btcusdt_trade.zip"))
        self.assertEqual(data_file.entry_name, "btcusdt.csv")

    def test_spot_daily_file(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT", Market.SPOT)

        data_file = generate_data_file(
            "/data",
            Market.SPOT,
            Resolution.DAILY,
            lean_symbol,
            day=None,
            tick_type="quote",
        )

        self.assertEqual(data_file.path, Path("/data/crypto/binance/daily/btcusdt_quote.zip"))
        self.assertEqual(data_file.entry_name, "btcusdt.csv")

    def test_spot_minute_file(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT", Market.SPOT)

        data_file = generate_data_file(
            "/data",
            Market.SPOT,
            Resolution.MINUTE,
            lean_symbol,
            day=date(2021, 1, 1),
            tick_type="trade",
        )

        self.assertEqual(
            data_file.path,
            Path("/data/crypto/binance/minute/btcusdt/20210101_trade.zip"),
        )
        self.assertEqual(data_file.entry_name, "20210101_btcusdt_minute_trade.csv")

    def test_coin_futures_hour_file(self):
        lean_symbol = resolve_lean_symbol("ADAUSD_PERP", Market.FUTURES_COIN)

        data_file = generate_data_file(
            "/data",
            Market.FUTURES_COIN,
            Resolution.HOUR,
            lean_symbol,
            day=None,
            tick_type="quote",
        )

        self.assertEqual(data_file.path, Path("/data/cryptofuture/binance/hour/adausd_quote.zip"))
        self.assertEqual(data_file.entry_name, "adausd_quote_perp.csv")

    def test_coin_futures_minute_file(self):
        lean_symbol = resolve_lean_symbol("ADAUSD_PERP", Market.FUTURES_COIN)

        data_file = generate_data_file(
            "/data",
            Market.FUTURES_COIN,
            Resolution.MINUTE,
            lean_symbol,
            day=date(2022, 12, 13),
            tick_type="trade",
        )

        self.assertEqual(
            data_file.path,
            Path("/data/cryptofuture/binance/minute/adausd/20221213_trade.zip"),
        )
        self.assertEqual(
            data_file.entry_name,
            "20221213_adausd_minute_trade_perp.csv",
        )

    def test_dated_futures_entry_carries_contract_month(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT_240927", Market.FUTURES_USD)

        data_file = generate_data_file(
            "/data",
            Market.FUTURES_USD,
            Resolution.HOUR,
            lean_symbol,
            day=None,
            tick_type="trade",
        )

        self.assertEqual(data_file.path, Path("/data/cryptofuture/binance/hour/btcusdt_trade.zip"))
        self.assertEqual(data_file.entry_name, "btcusdt_trade_202409.csv")

    def test_minute_file_requires_day(self):
        lean_symbol = resolve_lean_symbol("BTCUSDT", Market.SPOT)

        with self.assertRaises(ValueError):
            generate_data_file(
                "/data",
                Market.SPOT,
                Resolution.MINUTE,
                lean_symbol,
                day=None,
                tick_type="trade",
            )


class TestTimeAndNumberFormatting(unittest.TestCase):
    def test_timestamp_milliseconds_are_converted_as_utc(self):
        converted = timestamp_milliseconds_to_utc(1609459200000)

        self.assertEqual(converted, datetime(2021, 1, 1, tzinfo=timezone.utc))

    def test_minute_time_is_milliseconds_since_utc_midnight(self):
        bar_time = datetime(2021, 1, 1, 1, 30, tzinfo=timezone.utc)

        self.assertEqual(format_time_column(bar_time, Resolution.MINUTE), "5400000")

    def test_hour_time_uses_twelve_character_format(self):
        bar_time = datetime(2021, 1, 1, 1, 30, tzinfo=timezone.utc)

        self.assertEqual(format_time_column(bar_time, Resolution.HOUR), "20210101 01:30")

    def test_naive_time_is_treated_as_utc(self):
        bar_time = datetime(2021, 1, 1, 1, 30)

        self.assertEqual(format_time_column(bar_time, Resolution.DAILY), "20210101 01:30")

    def test_small_decimal_is_not_written_in_scientific_notation(self):
        self.assertEqual(format_lean_number("0.00000100"), "0.00000100")
        self.assertEqual(format_lean_number(1e-05), "0.00001")

    def test_large_volume_is_written_plainly(self):
        self.assertEqual(format_lean_number("488692362.00000000"), "488692362.00000000")

    def test_trade_line_converts_to_quote_line(self):
        quote_line = convert_trade_line_to_quote_line(
            "20210101 00:00,0.00000100,0.00000120,0.00000090,0.00000110,100"
        )

        self.assertEqual(
            quote_line,
            "20210101 00:00,0.00000100,0.00000120,0.00000090,0.00000110,0,"
            "0.00000100,0.00000120,0.00000090,0.00000110,0",
        )

    def test_parse_minute_archive_day(self):
        self.assertEqual(
            parse_minute_archive_day("/data/crypto/binance/minute/btcusdt/20210101_trade.zip"),
            date(2021, 1, 1),
        )
        self.assertIsNone(parse_minute_archive_day("btcusdt_trade.zip"))


if __name__ == "__main__":
    unittest.main()
