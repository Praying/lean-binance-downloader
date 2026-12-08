"""
Unit tests for QuoteDataGenerator
"""

import shutil
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

from binance_lean.constants import Market, Resolution
from binance_lean.lean_data import (
    generate_data_file,
    resolve_lean_symbol,
    write_lean_archive,
)
from binance_lean.quote_generator import QuoteDataGenerator


def write_trade_archive(data_dir, market, resolution, symbol, day, lines):
    lean_symbol = resolve_lean_symbol(symbol, market)
    trade_file = generate_data_file(
        data_dir,
        market,
        resolution,
        lean_symbol,
        day,
        "trade",
    )
    write_lean_archive(trade_file, lines)
    return trade_file


def read_single_entry(zip_path):
    with zipfile.ZipFile(zip_path, "r") as archive:
        entry_names = archive.namelist()
        if len(entry_names) != 1:
            raise AssertionError(f"expected one entry in {zip_path}, got {entry_names}")
        return entry_names[0], archive.read(entry_names[0]).decode("utf-8").splitlines()


class TestQuoteDataGenerator(unittest.TestCase):
    """Test cases for QuoteDataGenerator class"""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.SPOT,
        )

    def tearDown(self):
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_initialization(self):
        self.assertEqual(self.generator.data_dir, Path(self.test_dir))
        self.assertEqual(self.generator.market, Market.SPOT)

    def test_hour_quote_archive_layout(self):
        write_trade_archive(
            self.test_dir,
            Market.SPOT,
            Resolution.HOUR,
            "btcusdt",
            None,
            [
                "20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5",
                "20210101 01:00,29200.0,29800.0,29100.0,29500.0,150.0",
            ],
        )

        success = self.generator.generate_quote_from_trade("btcusdt", Resolution.HOUR)

        self.assertTrue(success)
        quote_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_quote.zip"
        entry_name, lines = read_single_entry(quote_path)
        self.assertEqual(entry_name, "btcusdt.csv")
        self.assertEqual(len(lines), 2)

        columns = lines[0].split(",")
        self.assertEqual(len(columns), 11)
        self.assertEqual(columns[1], columns[6])
        self.assertEqual(columns[2], columns[7])
        self.assertEqual(columns[3], columns[8])
        self.assertEqual(columns[4], columns[9])
        self.assertEqual(columns[5], "0")
        self.assertEqual(columns[10], "0")

    def test_minute_quote_archives_follow_day_layout(self):
        write_trade_archive(
            self.test_dir,
            Market.SPOT,
            Resolution.MINUTE,
            "btcusdt",
            date(2021, 1, 1),
            [
                "0,29000.0,29500.0,28800.0,29200.0,100.5",
                "60000,29200.0,29800.0,29100.0,29500.0,150.0",
            ],
        )
        write_trade_archive(
            self.test_dir,
            Market.SPOT,
            Resolution.MINUTE,
            "btcusdt",
            date(2021, 1, 2),
            ["0,29500.0,30000.0,29400.0,29800.0,200.0"],
        )

        success = self.generator.generate_quote_from_trade("btcusdt", Resolution.MINUTE)

        self.assertTrue(success)
        minute_dir = Path(self.test_dir) / "crypto" / "binance" / "minute" / "btcusdt"
        first_entry, first_lines = read_single_entry(minute_dir / "20210101_quote.zip")
        second_entry, second_lines = read_single_entry(minute_dir / "20210102_quote.zip")

        self.assertEqual(first_entry, "20210101_btcusdt_minute_quote.csv")
        self.assertEqual(second_entry, "20210102_btcusdt_minute_quote.csv")
        self.assertEqual([line.split(",")[0] for line in first_lines], ["0", "60000"])
        self.assertEqual([line.split(",")[0] for line in second_lines], ["0"])

    def test_usd_futures_quote_entry_carries_perpetual_tag(self):
        generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD,
        )
        write_trade_archive(
            self.test_dir,
            Market.FUTURES_USD,
            Resolution.HOUR,
            "btcusdt",
            None,
            ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5"],
        )

        success = generator.generate_quote_from_trade("btcusdt", Resolution.HOUR)

        self.assertTrue(success)
        quote_path = Path(self.test_dir) / "cryptofuture" / "binance" / "hour" / "btcusdt_quote.zip"
        entry_name, _ = read_single_entry(quote_path)
        self.assertEqual(entry_name, "btcusdt_quote_perp.csv")

    def test_futures_quote_generation_preserves_other_contract_entries(self):
        generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD,
        )
        write_trade_archive(
            self.test_dir,
            Market.FUTURES_USD,
            Resolution.HOUR,
            "btcusdt",
            None,
            ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5"],
        )
        write_trade_archive(
            self.test_dir,
            Market.FUTURES_USD,
            Resolution.HOUR,
            "btcusdt_240927",
            None,
            ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5"],
        )

        self.assertTrue(generator.generate_quote_from_trade("btcusdt", Resolution.HOUR))
        self.assertTrue(generator.generate_quote_from_trade("btcusdt_240927", Resolution.HOUR))

        quote_path = Path(self.test_dir) / "cryptofuture" / "binance" / "hour" / "btcusdt_quote.zip"
        with zipfile.ZipFile(quote_path, "r") as archive:
            self.assertEqual(
                set(archive.namelist()),
                {"btcusdt_quote_perp.csv", "btcusdt_quote_202409.csv"},
            )

    def test_coin_futures_quote_uses_lean_ticker(self):
        generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.FUTURES_COIN,
        )
        write_trade_archive(
            self.test_dir,
            Market.FUTURES_COIN,
            Resolution.DAILY,
            "ADAUSD_PERP",
            None,
            ["20210101 00:00,0.2900,0.2950,0.2880,0.2920,100.5"],
        )

        success = generator.generate_quote_from_trade("ADAUSD_PERP", Resolution.DAILY)

        self.assertTrue(success)
        quote_path = Path(self.test_dir) / "cryptofuture" / "binance" / "daily" / "adausd_quote.zip"
        entry_name, _ = read_single_entry(quote_path)
        self.assertEqual(entry_name, "adausd_quote_perp.csv")

    def test_quote_generation_missing_trade_file(self):
        success = self.generator.generate_quote_from_trade("ethusdt", Resolution.HOUR)

        self.assertFalse(success)

    def test_quote_generation_handles_legacy_entry_name(self):
        trade_path = (
            Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_trade.zip"
        )
        trade_path.parent.mkdir(parents=True)
        with zipfile.ZipFile(trade_path, "w") as archive:
            archive.writestr(
                "btcusdt.csv",
                "20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5",
            )

        success = self.generator.generate_quote_from_trade("btcusdt", Resolution.HOUR)

        self.assertTrue(success)
        quote_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_quote.zip"
        entry_name, _ = read_single_entry(quote_path)
        self.assertEqual(entry_name, "btcusdt.csv")

    def test_quote_prices_avoid_scientific_notation(self):
        write_trade_archive(
            self.test_dir,
            Market.SPOT,
            Resolution.HOUR,
            "shibusdt",
            None,
            ["20210101 00:00,0.00000100,0.00000120,0.00000090,0.00000110,100"],
        )

        success = self.generator.generate_quote_from_trade("shibusdt", Resolution.HOUR)

        self.assertTrue(success)
        quote_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "shibusdt_quote.zip"
        _, lines = read_single_entry(quote_path)
        self.assertNotIn("e", lines[0].lower())

    def test_generate_multiple(self):
        for symbol in ("btcusdt", "ethusdt"):
            write_trade_archive(
                self.test_dir,
                Market.SPOT,
                Resolution.HOUR,
                symbol,
                None,
                [f"20210101 00:00,2000.0,2100.0,1900.0,2050.0,50.0"],
            )

        results = self.generator.generate_multiple(
            symbols=["btcusdt", "ethusdt"],
            resolution=Resolution.HOUR,
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(results["btcusdt"])
        self.assertTrue(results["ethusdt"])

    def test_generate_all_resolutions(self):
        write_trade_archive(
            self.test_dir,
            Market.SPOT,
            Resolution.MINUTE,
            "btcusdt",
            date(2021, 1, 1),
            ["0,29000.0,29500.0,28800.0,29200.0,100.0"],
        )
        for resolution in (Resolution.HOUR, Resolution.DAILY):
            write_trade_archive(
                self.test_dir,
                Market.SPOT,
                resolution,
                "btcusdt",
                None,
                ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.0"],
            )

        results = self.generator.generate_all_resolutions(
            symbol="btcusdt",
            resolutions=[Resolution.MINUTE, Resolution.HOUR, Resolution.DAILY],
        )

        self.assertEqual(len(results), 3)
        self.assertTrue(results[Resolution.MINUTE])
        self.assertTrue(results[Resolution.HOUR])
        self.assertTrue(results[Resolution.DAILY])


if __name__ == "__main__":
    unittest.main()
