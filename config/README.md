# Configuration Examples

This directory contains example configuration files.

## User Configuration

Copy `example-user-config.json` to `~/.binance-lean-config`:

```bash
cp config/example-user-config.json ~/.binance-lean-config
```

Edit the file to set your preferences:

```json
{
    "data_dir": "/path/to/your/data",
    "rate_limit_delay": 0.1,
    "log_level": "INFO"
}
```

## LEAN Integration

If you have a QuantConnect LEAN project with `lean.json`, the library will automatically read the `data-folder` setting.

No additional configuration needed!

## See Also

- [Configuration Guide](../docs/CONFIGURATION.md) - Detailed configuration documentation
- [API Reference](../docs/API.md) - Complete API documentation
