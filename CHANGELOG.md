# Changelog

All notable changes to this project will be documented in this file.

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
