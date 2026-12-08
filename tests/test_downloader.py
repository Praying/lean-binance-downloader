"""
Unit tests for BinanceLeanDownloader
"""

import os
import shutil
import tempfile
import time
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

from binance_lean.constants import Market, Resolution
from binance_lean.downloader import BinanceLeanDownloader


JANUARY_FIRST_2021_MILLISECONDS = 1609459200000
JANUARY_SECOND_2021_MILLISECONDS = 1609545600000
ONE_HOUR_MILLISECONDS = 3600000
FAR_FUTURE_CLOSE_MILLISECONDS = 4102444800000


def make_kline(
    open_time_milliseconds,
    open_price="29000.0",
    high_price="29500.0",
    low_price="28800.0",
    close_price="29200.0",
    volume="100.5",
    close_time_milliseconds=0,
):
    return [
        open_time_milliseconds,
        open_price,
        high_price,
        low_price,
        close_price,
        volume,
        close_time_milliseconds,
        "2920000.00",
        1000,
        "50.25",
        "1460000.00",
        "0",
    ]


def read_single_entry(zip_path):
    with zipfile.ZipFile(zip_path, "r") as archive:
        entry_names = archive.namelist()
        if len(entry_names) != 1:
            raise AssertionError(f"expected one entry in {zip_path}, got {entry_names}")
        return entry_names[0], archive.read(entry_names[0]).decode("utf-8").splitlines()


class TestBinanceLeanDownloader(unittest.TestCase):
    """Test cases for BinanceLeanDownloader class"""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.SPOT,
        )

    def tearDown(self):
        if Path(self.test_dir).exists():
            shutil.rmtree(self.test_dir)

    def test_initialization(self):
        self.assertEqual(self.downloader.data_dir, Path(self.test_dir))
        self.assertEqual(self.downloader.market, Market.SPOT)
        self.assertIsNotNone(self.downloader.api_url)

    def test_initialization_futures(self):
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD,
        )
        self.assertEqual(downloader.market, Market.FUTURES_USD)

    def test_convert_hour_kline_uses_lean_hourly_time_format(self):
        klines = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]

        result = self.downloader._convert_to_lean_format(klines, Resolution.HOUR)

        self.assertEqual(
            result,
            ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5"],
        )

    def test_convert_minute_kline_uses_milliseconds_since_midnight(self):
        klines = [
            make_kline(JANUARY_FIRST_2021_MILLISECONDS),
            make_kline(JANUARY_FIRST_2021_MILLISECONDS + ONE_HOUR_MILLISECONDS),
        ]

        result = self.downloader._convert_to_lean_format(klines, Resolution.MINUTE)

        self.assertEqual(result[0].split(",")[0], "0")
        self.assertEqual(result[1].split(",")[0], "3600000")

    def test_conversion_uses_utc_regardless_of_local_timezone(self):
        original_timezone = os.environ.get("TZ")
        try:
            os.environ["TZ"] = "Asia/Shanghai"
            time.tzset()
            result = self.downloader._convert_to_lean_format(
                [make_kline(JANUARY_FIRST_2021_MILLISECONDS)],
                Resolution.HOUR,
            )
        finally:
            if original_timezone is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = original_timezone
            time.tzset()

        self.assertEqual(result[0].split(",")[0], "20210101 00:00")

    def test_small_prices_are_not_written_in_scientific_notation(self):
        klines = [
            make_kline(
                JANUARY_FIRST_2021_MILLISECONDS,
                open_price="0.00000100",
                high_price="0.00000120",
                low_price="0.00000090",
                close_price="0.00000110",
                volume="123456.00000000",
            )
        ]

        result = self.downloader._convert_to_lean_format(klines, Resolution.HOUR)

        self.assertNotIn("e", result[0].lower())
        self.assertEqual(
            result[0],
            "20210101 00:00,0.00000100,0.00000120,0.00000090,0.00000110,123456.00000000",
        )

    @patch("binance_lean.downloader.requests.get")
    def test_fetch_klines_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.json.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.downloader._fetch_klines(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertEqual(len(result), 1)
        mock_get.assert_called_once()
        called_params = mock_get.call_args.kwargs["params"]
        self.assertEqual(called_params["startTime"], JANUARY_FIRST_2021_MILLISECONDS)
        self.assertEqual(called_params["endTime"], 1609459200000 + 86400000)

    @patch("binance_lean.downloader.requests.get")
    def test_fetch_klines_empty(self, mock_get):
        mock_response = MagicMock()
        mock_response.json.return_value = []
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.downloader._fetch_klines(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertEqual(len(result), 0)

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_hour_archive_layout(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertTrue(success)
        zip_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_trade.zip"
        entry_name, lines = read_single_entry(zip_path)
        self.assertEqual(entry_name, "btcusdt.csv")
        self.assertEqual(lines, ["20210101 00:00,29000.0,29500.0,28800.0,29200.0,100.5"])

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_daily_archive_layout(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.DAILY,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertTrue(success)
        zip_path = Path(self.test_dir) / "crypto" / "binance" / "daily" / "btcusdt_trade.zip"
        entry_name, _ = read_single_entry(zip_path)
        self.assertEqual(entry_name, "btcusdt.csv")

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_minute_archives_are_split_by_utc_day(self, mock_fetch):
        mock_fetch.return_value = [
            make_kline(JANUARY_FIRST_2021_MILLISECONDS),
            make_kline(JANUARY_FIRST_2021_MILLISECONDS + 60000),
            make_kline(JANUARY_SECOND_2021_MILLISECONDS),
        ]

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.MINUTE,
            datetime(2021, 1, 1),
            datetime(2021, 1, 3),
        )

        self.assertTrue(success)
        minute_dir = Path(self.test_dir) / "crypto" / "binance" / "minute" / "btcusdt"
        first_entry, first_lines = read_single_entry(minute_dir / "20210101_trade.zip")
        second_entry, second_lines = read_single_entry(minute_dir / "20210102_trade.zip")

        self.assertEqual(first_entry, "20210101_btcusdt_minute_trade.csv")
        self.assertEqual(second_entry, "20210102_btcusdt_minute_trade.csv")
        self.assertEqual([line.split(",")[0] for line in first_lines], ["0", "60000"])
        self.assertEqual([line.split(",")[0] for line in second_lines], ["0"])

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_usd_futures_entry_carries_perpetual_tag(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD,
        )

        success = downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertTrue(success)
        zip_path = Path(self.test_dir) / "cryptofuture" / "binance" / "hour" / "btcusdt_trade.zip"
        entry_name, _ = read_single_entry(zip_path)
        self.assertEqual(entry_name, "btcusdt_trade_perp.csv")

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_futures_contracts_share_one_archive_without_clobbering(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_USD,
        )

        downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )
        downloader.download_symbol(
            "BTCUSDT_240927",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        zip_path = Path(self.test_dir) / "cryptofuture" / "binance" / "hour" / "btcusdt_trade.zip"
        with zipfile.ZipFile(zip_path, "r") as archive:
            self.assertEqual(
                set(archive.namelist()),
                {"btcusdt_trade_perp.csv", "btcusdt_trade_202409.csv"},
            )

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_coin_futures_symbol_uses_lean_ticker(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_COIN,
        )

        success = downloader.download_symbol(
            "BTCUSD_PERP",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertTrue(success)
        mock_fetch.assert_called_once_with(
            "BTCUSD_PERP",
            Resolution.HOUR,
            unittest.mock.ANY,
            unittest.mock.ANY,
        )
        zip_path = Path(self.test_dir) / "cryptofuture" / "binance" / "hour" / "btcusd_trade.zip"
        entry_name, _ = read_single_entry(zip_path)
        self.assertEqual(entry_name, "btcusd_trade_perp.csv")

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_coin_futures_accepts_lean_ticker_and_calls_api_symbol(self, mock_fetch):
        mock_fetch.return_value = [make_kline(JANUARY_FIRST_2021_MILLISECONDS)]
        downloader = BinanceLeanDownloader(
            data_dir=self.test_dir,
            market=Market.FUTURES_COIN,
        )

        downloader.download_symbol(
            "BTCUSD",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertEqual(mock_fetch.call_args.args[0], "BTCUSD_PERP")

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_incomplete_candle_is_not_written(self, mock_fetch):
        mock_fetch.return_value = [
            make_kline(JANUARY_FIRST_2021_MILLISECONDS),
            make_kline(
                JANUARY_FIRST_2021_MILLISECONDS + ONE_HOUR_MILLISECONDS,
                close_time_milliseconds=FAR_FUTURE_CLOSE_MILLISECONDS,
            ),
        ]

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertTrue(success)
        zip_path = Path(self.test_dir) / "crypto" / "binance" / "hour" / "btcusdt_trade.zip"
        _, lines = read_single_entry(zip_path)
        self.assertEqual(len(lines), 1)

    @patch.object(BinanceLeanDownloader, "_fetch_klines")
    def test_download_symbol_no_data(self, mock_fetch):
        mock_fetch.return_value = []

        success = self.downloader.download_symbol(
            "BTCUSDT",
            Resolution.HOUR,
            datetime(2021, 1, 1),
            datetime(2021, 1, 2),
        )

        self.assertFalse(success)

    @patch.object(BinanceLeanDownloader, "download_symbol")
    def test_download_multiple(self, mock_download):
        mock_download.return_value = True

        symbols = [
            ("BTCUSDT", datetime(2021, 1, 1)),
            ("ETHUSDT", datetime(2021, 1, 1)),
        ]

        results = self.downloader.download_multiple(
            symbols=symbols,
            resolution=Resolution.HOUR,
        )

        self.assertEqual(len(results), 2)
        self.assertEqual(mock_download.call_count, 2)


if __name__ == "__main__":
    unittest.main()
