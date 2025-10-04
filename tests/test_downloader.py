"""
Unit tests for BinanceLeanDownloader
"""

import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime
from pathlib import Path
import tempfile
import shutil

from binance_lean.downloader import BinanceLeanDownloader
from binance_lean.constants import Resolution, Market


class TestBinanceLeanDownloader(unittest.TestCase):
    """Test cases for BinanceLeanDownloader class"""

    def setUp(self):
        """Set up test fixtures"""
        self.test_dir = tempfile.mkdtemp()
        self.downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.SPOT
        )

    def tearDown(self):
        """Clean up test fixtures"""
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_initialization(self):
        """Test downloader initialization"""
        self.assertEqual(self.downloader.data_dir, Path(self.test_dir))
        self.assertEqual(self.downloader.market, Market.SPOT)
        self.assertIsNotNone(self.downloader.api_url)

    def test_initialization_futures(self):
        """Test downloader initialization with futures market"""
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD
        )
        self.assertEqual(downloader.market, Market.FUTURES_USD)

    def test_convert_to_lean_format(self):
        """Test kline to LEAN format conversion"""
        # Mock kline data from Binance
        klines = [
            [
                1609459200000,  # 2021-01-01 00:00:00
                "29000.00",     # Open
                "29500.00",     # High
                "28800.00",     # Low
                "29200.00",     # Close
                "100.5",        # Volume
                1609462799999,
                "2920000.00",
                1000,
                "50.25",
                "1460000.00",
                "0"
            ]
        ]

        result = self.downloader._convert_to_lean_format(klines)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], "20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5")

    def test_convert_multiple_klines(self):
        """Test conversion of multiple klines"""
        klines = [
            [1609459200000, "29000", "29500", "28800", "29200", "100", 0, 0, 0, 0, 0, 0],
            [1609462800000, "29200", "29800", "29100", "29500", "150", 0, 0, 0, 0, 0, 0],
        ]

        result = self.downloader._convert_to_lean_format(klines)

        self.assertEqual(len(result), 2)
        self.assertIn("20210101 00:00", result[0])
        self.assertIn("20210101 01:00", result[1])

    @patch('binance_lean.downloader.requests.get')
    def test_fetch_klines_success(self, mock_get):
        """Test successful kline fetching"""
        # Mock API response
        mock_response = MagicMock()
        mock_response.json.return_value = [
            [1609459200000, "29000", "29500", "28800", "29200", "100", 0, 0, 0, 0, 0, 0]
        ]
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        start_date = datetime(2021, 1, 1)
        end_date = datetime(2021, 1, 2)

        result = self.downloader._fetch_klines(
            "BTCUSDT",
            Resolution.HOUR,
            start_date,
            end_date
        )

        self.assertEqual(len(result), 1)
        mock_get.assert_called_once()

    @patch('binance_lean.downloader.requests.get')
    def test_fetch_klines_empty(self, mock_get):
        """Test fetching with no data"""
        mock_response = MagicMock()
        mock_response.json.return_value = []
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.downloader._fetch_klines(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2)
        )

        self.assertEqual(len(result), 0)

    def test_save_to_zip(self):
        """Test saving data to ZIP file"""
        lean_data = [
            "20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5",
            "20210101 01:00,29200.0,29800.0,29100.0,29500.0,150.0",
        ]

        success = self.downloader._save_to_zip(
            "btcusdt",
            Resolution.HOUR,
            lean_data
        )

        self.assertTrue(success)

        # Verify file exists
        zip_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_trade.zip"
        self.assertTrue(zip_path.exists())

    def test_save_to_zip_creates_directories(self):
        """Test that save_to_zip creates necessary directories"""
        lean_data = ["20210101 00:00,29000,29500,28800,29200,100"]

        success = self.downloader._save_to_zip(
            "btcusdt",
            Resolution.DAILY,
            lean_data
        )

        self.assertTrue(success)

        # Verify directory structure was created
        expected_dir = Path(self.test_dir) / "crypto" / "binance" / "daily"
        self.assertTrue(expected_dir.exists())

    @patch.object(BinanceLeanDownloader, '_fetch_klines')
    @patch.object(BinanceLeanDownloader, '_save_to_zip')
    def test_download_symbol(self, mock_save, mock_fetch):
        """Test complete download_symbol workflow"""
        # Mock fetch to return data
        mock_fetch.return_value = [
            [1609459200000, "29000", "29500", "28800", "29200", "100", 0, 0, 0, 0, 0, 0]
        ]
        # Mock save to succeed
        mock_save.return_value = True

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2)
        )

        self.assertTrue(success)
        mock_fetch.assert_called_once()
        mock_save.assert_called_once()

    @patch.object(BinanceLeanDownloader, '_fetch_klines')
    def test_download_symbol_no_data(self, mock_fetch):
        """Test download_symbol with no data returned"""
        mock_fetch.return_value = []

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2)
        )

        self.assertFalse(success)

    @patch.object(BinanceLeanDownloader, 'download_symbol')
    def test_download_multiple(self, mock_download):
        """Test downloading multiple symbols"""
        mock_download.return_value = True

        symbols = [
            ("BTCUSDT", datetime(2021, 1, 1)),
            ("ETHUSDT", datetime(2021, 1, 1)),
        ]

        results = self.downloader.download_multiple(
            symbols=symbols,
            resolution=Resolution.HOUR
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(mock_download.call_count, 2)


if __name__ == "__main__":
    unittest.main()
