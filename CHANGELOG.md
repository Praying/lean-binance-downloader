# Changelog

All notable changes to this project will be documented in this file.

## [1.1.0] - 2026-12-07

### Fixed
- Minute data now uses LEAN's real layout: one ZIP per UTC day under a
  per-symbol directory, `YYYYMMDD_<ticker>_minute_<type>.csv` entries, and
  milliseconds-since-UTC-midnight timestamps
- Hour and daily timestamps are converted to UTC instead of the machine's local
  time zone, so file times match Binance's UTC bars
- Crypto futures entries now carry LEAN's contract tag (`_perp` or `_YYYYMM`)
  under `cryptofuture/binance/`
- Coin-M symbols such as `BTCUSD_PERP` are written with LEAN's ticker
  (`btcusd`), while downloads still call Binance with the API symbol
- Small prices are written as plain decimals instead of scientific notation,
  which LEAN's `decimal.Parse` rejects

### Changed
- All path, entry-name, timestamp, and number rules now live in
  `binance_lean.lean_data`, shared by the downloader and quote generator
- Quote generation follows the same per-resolution layout as trade data

## [1.0.0] - 2025-10-04

### Added
- Initial release
- Download Binance spot and futures market data in LEAN format
- Support for Minute, Hour, and Daily resolutions
- Quote data generation from trade data
- Multi-source configuration system with lean.json integration
- Command-line interface (CLI)
- Python API
- Comprehensive unit tests
- Full documentation (API, Configuration Guide)
- Example scripts for common workflows

### Features
- **Multi-Market Support**: Spot, USD-M Futures, Coin-M Futures
- **Intelligent Configuration**: Auto-detects lean.json from LEAN projects
- **Zero Data Failures**: Quote generation eliminates LEAN data request failures
- **Production Ready**: Error handling, logging, rate limiting
- **Well Tested**: Full unit test coverage

### Configuration
- Explicit parameters (highest priority)
- lean.json auto-detection
- User config file (~/.binance-lean-config)
- Environment variables
- Default values (fallback)
