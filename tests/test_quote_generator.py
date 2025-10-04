"""
Unit tests for QuoteDataGenerator
"""

import unittest
import tempfile
import shutil
import zipfile
from pathlib import Path

from binance_lean.quote_generator import QuoteDataGenerator
from binance_lean.constants import Resolution, Market


class TestQuoteDataGenerator(unittest.TestCase):
    """Test cases for QuoteDataGenerator class"""

    def setUp(self):
        """Set up test fixtures"""
        self.test_dir = tempfile.mkdtemp()
        self.generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.SPOT
        )

        # Create mock trade data
        self._create_mock_trade_data()

    def tearDown(self):
        """Clean up test fixtures"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def _create_mock_trade_data(self):
        """Create mock trade data ZIP file for testing"""
        # Create directory structure
        data_dir = Path(self.test_dir) / "crypto" / "binance" / "hour"
        data_dir.mkdir(parents=True, exist_ok=True)

        # Create mock trade CSV data
        trade_data = [
            "20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5",
            "20210101 01:00,29200.0,29800.0,29100.0,29500.0,150.0",
            "20210101 02:00,29500.0,30000.0,29400.0,29800.0,200.0",
        ]

        # Save to ZIP
        zip_path = data_dir / "btcusdt_trade.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("btcusdt.csv", "\n".join(trade_data))

    def test_initialization(self):
        """Test generator initialization"""
        self.assertEqual(self.generator.data_dir, Path(self.test_dir))
        self.assertEqual(self.generator.market, Market.SPOT)

    def test_generate_quote_from_trade(self):
        """Test quote generation from trade data"""
        success = self.generator.generate_quote_from_trade(
            "btcusdt",
            Resolution.HOUR
        )

        self.assertTrue(success)

        # Verify quote file was created
        quote_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_quote.zip"
        self.assertTrue(quote_path.exists())

    def test_quote_data_format(self):
        """Test that generated quote data has correct format"""
        self.generator.generate_quote_from_trade("btcusdt", Resolution.HOUR)

        # Read generated quote data
        quote_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_quote.zip"

        with zipfile.ZipFile(quote_path, "r") as zf:
            with zf.open("btcusdt.csv") as f:
                quote_lines = f.read().decode("utf-8").strip().split("\n")

        # Verify format
        self.assertEqual(len(quote_lines), 3)

        # Check first line format
        # Expected: Time,Bid_O,Bid_H,Bid_L,Bid_C,Bid_Size,Ask_O,Ask_H,Ask_L,Ask_C,Ask_Size
        parts = quote_lines[0].split(",")
        self.assertEqual(len(parts), 11)

        # Verify bid and ask prices are identical (from trade data)
        self.assertEqual(parts[1], parts[6])  # Open
        self.assertEqual(parts[2], parts[7])  # High
        self.assertEqual(parts[3], parts[8])  # Low
        self.assertEqual(parts[4], parts[9])  # Close

        # Verify sizes are 0
        self.assertEqual(parts[5], "0")
        self.assertEqual(parts[10], "0")

    def test_quote_generation_missing_trade_file(self):
        """Test quote generation when trade file doesn't exist"""
        success = self.generator.generate_quote_from_trade(
            "ethusdt",  # This symbol doesn't have trade data
            Resolution.HOUR
        )

        self.assertFalse(success)

    def test_generate_multiple(self):
        """Test generating quotes for multiple symbols"""
        # Create another trade file
        data_dir = Path(self.test_dir) / "crypto" / "binance" / "hour"
        trade_data = ["20210101 00:00,2000.0,2100.0,1900.0,2050.0,50.0"]

        with zipfile.ZipFile(data_dir / "ethusdt_trade.zip", "w") as zf:
            zf.writestr("ethusdt.csv", "\n".join(trade_data))

        # Generate quotes for multiple symbols
        results = self.generator.generate_multiple(
            symbols=["btcusdt", "ethusdt"],
            resolution=Resolution.HOUR
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(results["btcusdt"])
        self.assertTrue(results["ethusdt"])

    def test_generate_all_resolutions(self):
        """Test generating quotes across multiple resolutions"""
        # Create trade data for minute and daily resolutions
        for resolution in ["minute", "daily"]:
            data_dir = Path(self.test_dir) / "crypto" / "binance" / resolution
            data_dir.mkdir(parents=True, exist_ok=True)

            trade_data = ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.0"]

            with zipfile.ZipFile(data_dir / "btcusdt_trade.zip", "w") as zf:
                zf.writestr("btcusdt.csv", "\n".join(trade_data))

        # Generate quotes for all resolutions
        results = self.generator.generate_all_resolutions(
            symbol="btcusdt",
            resolutions=[Resolution.MINUTE, Resolution.HOUR, Resolution.DAILY]
        )

        self.assertEqual(len(results), 3)
        self.assertTrue(results[Resolution.MINUTE])
        self.assertTrue(results[Resolution.HOUR])
        self.assertTrue(results[Resolution.DAILY])

    def test_futures_market(self):
        """Test quote generation for futures market"""
        # Create generator for futures
        futures_generator = QuoteDataGenerator(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD
        )

        # Create futures trade data
        data_dir = Path(self.test_dir) / "cryptofuture" / "binance" / "hour"
        data_dir.mkdir(parents=True, exist_ok=True)

        trade_data = ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.0"]

        with zipfile.ZipFile(data_dir / "btcusdt_trade.zip", "w") as zf:
            zf.writestr("btcusdt.csv", "\n".join(trade_data))

        # Generate quote
        success = futures_generator.generate_quote_from_trade(
            "btcusdt",
            Resolution.HOUR
        )

        self.assertTrue(success)

        # Verify in correct directory
        quote_path = data_dir / "btcusdt_quote.zip"
        self.assertTrue(quote_path.exists())


if __name__ == "__main__":
    unittest.main()
