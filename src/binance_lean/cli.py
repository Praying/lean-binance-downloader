"""
Command-line interface for Binance LEAN Data Downloader
"""

import argparse
import sys
import logging
from datetime import datetime
from pathlib import Path

from .downloader import BinanceLeanDownloader
from .quote_generator import QuoteDataGenerator
from .constants import Resolution, Market


def setup_logging(verbose: bool = False):
    """Configure logging"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def download_command(args):
    """Execute download command"""
    setup_logging(args.verbose)

    # Parse resolution
    try:
        resolution = Resolution(args.resolution)
    except ValueError:
        print(f"Error: Invalid resolution '{args.resolution}'")
        print(f"Valid options: {', '.join([r.value for r in Resolution])}")
        return 1

    # Parse market
    try:
        market = Market(args.market)
    except ValueError:
        print(f"Error: Invalid market '{args.market}'")
        print(f"Valid options: {', '.join([m.value for m in Market])}")
        return 1

    # Parse dates
    try:
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
        end_date = (
            datetime.strptime(args.end_date, "%Y-%m-%d")
            if args.end_date
            else datetime.now()
        )
    except ValueError as e:
        print(f"Error parsing date: {e}")
        print("Date format should be YYYY-MM-DD")
        return 1

    # Initialize downloader
    downloader = BinanceLeanDownloader(
        data_dir=args.data_dir,
        market=market,
    )

    # Download
    symbols = args.symbols if isinstance(args.symbols, list) else [args.symbols]

    results = {}
    for symbol in symbols:
        success = downloader.download_symbol(
            symbol=symbol.upper(),
            resolution=resolution,
            start_date=start_date,
            end_date=end_date,
        )
        results[symbol] = success

    # Summary
    successful = sum(1 for s in results.values() if s)
    print(f"\n{'='*60}")
    print(f"Downloaded {successful}/{len(results)} symbols successfully")
    print(f"{'='*60}\n")

    return 0 if all(results.values()) else 1


def generate_quotes_command(args):
    """Execute quote generation command"""
    setup_logging(args.verbose)

    # Parse resolution
    try:
        resolution = Resolution(args.resolution)
    except ValueError:
        print(f"Error: Invalid resolution '{args.resolution}'")
        print(f"Valid options: {', '.join([r.value for r in Resolution])}")
        return 1

    # Parse market
    try:
        market = Market(args.market)
    except ValueError:
        print(f"Error: Invalid market '{args.market}'")
        print(f"Valid options: {', '.join([m.value for m in Market])}")
        return 1

    # Initialize generator
    generator = QuoteDataGenerator(
        data_dir=args.data_dir,
        market=market,
    )

    # Generate
    symbols = args.symbols if isinstance(args.symbols, list) else [args.symbols]
    results = generator.generate_multiple(symbols, resolution)

    # Summary
    successful = sum(1 for s in results.values() if s)
    print(f"\n{'='*60}")
    print(f"Generated quotes for {successful}/{len(results)} symbols successfully")
    print(f"{'='*60}\n")

    return 0 if all(results.values()) else 1


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Binance LEAN Data Downloader",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Download command
    download_parser = subparsers.add_parser(
        "download",
        help="Download trade data from Binance",
    )
    download_parser.add_argument(
        "symbols",
        nargs="+",
        help="Symbol(s) to download (e.g., BTCUSDT ETHUSDT)",
    )
    download_parser.add_argument(
        "-r", "--resolution",
        default="hour",
        help="Data resolution (minute, hour, daily) [default: hour]",
    )
    download_parser.add_argument(
        "-m", "--market",
        default="spot",
        help="Market type (spot, futures-usd, futures-coin) [default: spot]",
    )
    download_parser.add_argument(
        "-s", "--start-date",
        required=True,
        help="Start date (YYYY-MM-DD)",
    )
    download_parser.add_argument(
        "-e", "--end-date",
        help="End date (YYYY-MM-DD) [default: today]",
    )
    download_parser.add_argument(
        "-d", "--data-dir",
        default="./data",
        help="Data directory [default: ./data]",
    )

    # Generate quotes command
    quotes_parser = subparsers.add_parser(
        "generate-quotes",
        help="Generate quote data from trade data",
    )
    quotes_parser.add_argument(
        "symbols",
        nargs="+",
        help="Symbol(s) to generate quotes for (e.g., btcusdt ethusdt)",
    )
    quotes_parser.add_argument(
        "-r", "--resolution",
        default="hour",
        help="Data resolution (minute, hour, daily) [default: hour]",
    )
    quotes_parser.add_argument(
        "-m", "--market",
        default="spot",
        help="Market type (spot, futures-usd, futures-coin) [default: spot]",
    )
    quotes_parser.add_argument(
        "-d", "--data-dir",
        default="./data",
        help="Data directory [default: ./data]",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    if args.command == "download":
        return download_command(args)
    elif args.command == "generate-quotes":
        return generate_quotes_command(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
