#!/usr/bin/env python3
"""
Example: Generate Quote Data

Generates quote data from existing trade data to eliminate LEAN data request failures.
"""

from binance_lean import QuoteDataGenerator, Resolution, Market
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def main():
    # Initialize generator for spot market
    generator = QuoteDataGenerator(
        data_dir="./data",
        market=Market.SPOT
    )

    # Symbols to generate quotes for (lowercase)
    symbols = [
        "btcusdt",
        "ethusdt",
        "bnbusdt",
        "solusdt",
        "adausdt",
    ]

    # Generate quote data for hourly resolution
    print("\nGenerating quote data from trade data...")
    print("=" * 60)

    results = generator.generate_multiple(
        symbols=symbols,
        resolution=Resolution.HOUR
    )

    # Summary
    successful = sum(1 for s in results.values() if s)
    print(f"\n{'=' * 60}")
    print(f"Quote Generation Complete: {successful}/{len(results)} symbols successful")
    print(f"{'=' * 60}\n")

    for symbol, success in results.items():
        status = "✓" if success else "✗"
        print(f"{status} {symbol}")

    if successful == len(results):
        print("\n✓ All quote data generated successfully!")
        print("\nBenefits:")
        print("- Eliminates LEAN quote data request failures")
        print("- Achieves 0% failed data requests in backtests")
        print("- Cleaner backtest logs")
        print("\nQuote files saved to: ./data/crypto/binance/hour/")
        print("\nYou can now run backtests with 0% data failures!")
    else:
        print("\n⚠️  Some quote generation failed.")
        print("Make sure trade data exists for all symbols first.")
        print("Run: python examples/download_spot.py")

if __name__ == "__main__":
    main()
