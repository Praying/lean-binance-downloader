#!/usr/bin/env python3
"""
Example: Download Futures Market Data

Downloads hourly cryptocurrency data for USD-M perpetual futures.
"""

from binance_lean import BinanceLeanDownloader, Resolution, Market
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def main():
    # Initialize downloader for USD-M futures
    downloader = BinanceLeanDownloader(
        data_dir="./data",
        market=Market.FUTURES_USD
    )

    # Define perpetual futures symbols with their start dates
    symbols = [
        ("BTCUSDT", datetime(2019, 9, 13)),  # BTC/USDT Perpetual
        ("ETHUSDT", datetime(2020, 2, 12)),  # ETH/USDT Perpetual
        ("BNBUSDT", datetime(2020, 7, 16)),  # BNB/USDT Perpetual
        ("SOLUSDT", datetime(2021, 8, 5)),   # SOL/USDT Perpetual
    ]

    # Download hourly data for all symbols
    print("\nDownloading USD-M futures hourly data...")
    print("=" * 60)

    results = downloader.download_multiple(
        symbols=symbols,
        resolution=Resolution.HOUR,
        end_date=datetime.now()
    )

    # Summary
    successful = sum(1 for s in results.values() if s)
    print(f"\n{'=' * 60}")
    print(f"Download Complete: {successful}/{len(results)} symbols successful")
    print(f"{'=' * 60}\n")

    for symbol, success in results.items():
        status = "✓" if success else "✗"
        print(f"{status} {symbol}")

    if successful == len(results):
        print("\n✓ All downloads completed successfully!")
        print("\nData saved to: ./data/cryptofuture/binance/hour/")
        print("\nNext steps:")
        print("1. Generate quote data: binance-lean generate-quotes btcusdt ethusdt --market futures-usd")
        print("2. Use with LEAN for futures backtesting")
    else:
        print("\n⚠️  Some downloads failed. Check errors above.")

if __name__ == "__main__":
    main()
