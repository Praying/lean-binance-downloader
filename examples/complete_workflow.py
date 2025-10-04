#!/usr/bin/env python3
"""
Example: Complete Workflow

Complete workflow: Download trade data + Generate quote data for LEAN backtesting.
This is the recommended workflow for getting started.
"""

from binance_lean import (
    BinanceLeanDownloader,
    QuoteDataGenerator,
    Resolution,
    Market
)
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def main():
    print("\n" + "=" * 60)
    print("Binance LEAN Data - Complete Workflow")
    print("=" * 60)

    # Configuration
    data_dir = "./data"
    market = Market.SPOT
    resolution = Resolution.HOUR

    # Symbols to download
    symbols = [
        ("BTCUSDT", datetime(2020, 1, 1)),
        ("ETHUSDT", datetime(2020, 1, 1)),
        ("SOLUSDT", datetime(2020, 8, 11)),
    ]

    # Step 1: Download trade data
    print("\n[Step 1/2] Downloading trade data from Binance...")
    print("-" * 60)

    downloader = BinanceLeanDownloader(
        data_dir=data_dir,
        market=market
    )

    trade_results = downloader.download_multiple(
        symbols=symbols,
        resolution=resolution,
        end_date=datetime.now()
    )

    trade_success = sum(1 for s in trade_results.values() if s)

    if trade_success == 0:
        print("\n✗ Failed to download any trade data. Exiting.")
        return 1

    print(f"\n✓ Downloaded trade data for {trade_success}/{len(symbols)} symbols")

    # Step 2: Generate quote data
    print("\n[Step 2/2] Generating quote data...")
    print("-" * 60)

    generator = QuoteDataGenerator(
        data_dir=data_dir,
        market=market
    )

    symbol_names = [s[0].lower() for s in symbols if trade_results[s[0]]]

    quote_results = generator.generate_multiple(
        symbols=symbol_names,
        resolution=resolution
    )

    quote_success = sum(1 for s in quote_results.values() if s)
    print(f"\n✓ Generated quote data for {quote_success}/{len(symbol_names)} symbols")

    # Summary
    print("\n" + "=" * 60)
    print("Workflow Complete!")
    print("=" * 60)

    print(f"\n📊 Trade Data: {trade_success}/{len(symbols)} downloaded")
    print(f"📈 Quote Data: {quote_success}/{len(symbol_names)} generated")

    if trade_success == len(symbols) and quote_success == len(symbol_names):
        print("\n✓ All data ready for LEAN backtesting!")
        print(f"\nData location: {data_dir}/crypto/binance/{resolution.value}/")
        print("\nFiles created:")

        for symbol_name in symbol_names:
            print(f"  - {symbol_name}_trade.zip")
            print(f"  - {symbol_name}_quote.zip")

        print("\n🚀 Next steps:")
        print("1. Copy data to your LEAN data directory:")
        print(f"   cp -r {data_dir}/crypto /path/to/lean/data/")
        print("\n2. Run your LEAN backtest:")
        print("   lean backtest <your-algorithm>")
        print("\n3. Expected result: 0% failed data requests! ✨")

    else:
        print("\n⚠️  Some operations failed. Review errors above.")

    return 0 if (trade_success == len(symbols) and quote_success == len(symbol_names)) else 1

if __name__ == "__main__":
    exit(main())
