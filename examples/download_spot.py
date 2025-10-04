#!/usr/bin/env python3
"""
Example: Download Spot Market Data

Downloads hourly cryptocurrency data for spot trading pairs.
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
    # Initialize downloader for spot market
    downloader = BinanceLeanDownloader(
        data_dir="./data",
        market=Market.SPOT
    )

    # Define symbols with their start dates
    # Start dates based on when pairs were listed on Binance
    symbols = [
        ("BTCUSDT", datetime(2018, 5, 1)),   # Bitcoin
        ("ETHUSDT", datetime(2018, 5, 1)),   # Ethereum
        ("BNBUSDT", datetime(2018, 5, 1)),   # Binance Coin
        ("SOLUSDT", datetime(2020, 8, 11)),  # Solana
        ("ADAUSDT", datetime(2018, 4, 17)),  # Cardano
    ]

    # Download hourly data for all symbols
    print("\nDownloading spot market hourly data...")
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
        print("\nData saved to: ./data/crypto/binance/hour/")
        print("\nNext steps:")
        print("1. Generate quote data: python examples/generate_quotes.py")
        print("2. Use with LEAN: lean backtest <your-algorithm>")
    else:
        print("\n⚠️ Some downloads failed. Check errors above.")

if __name__ == "__main__":
    main()
