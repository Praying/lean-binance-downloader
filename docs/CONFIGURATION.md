# Configuration Guide

The Binance LEAN Data Downloader supports multiple configuration sources with a well-defined priority order.

## Configuration Priority

The library checks for configuration in the following order (highest to lowest priority):

1. **Explicit Parameters** - Values passed directly to class constructors
2. **lean.json** - QuantConnect LEAN configuration file
3. **User Config** - `~/.binance-lean-config`
4. **Environment Variables** - System environment variables
5. **Default Values** - Built-in defaults

## Configuration Sources

### 1. Explicit Parameters (Highest Priority)

Pass values directly when instantiating classes:

```python
from binance_lean import BinanceLeanDownloader, Market

# Explicit data directory
downloader = BinanceLeanDownloader(
    data_dir="/custom/path/to/data",
    market=Market.SPOT,
    rate_limit_delay=0.05
)
```

### 2. lean.json (LEAN Project Configuration)

The library automatically reads the `data-folder` setting from `lean.json` if found.

**How it works:**
- Searches for `lean.json` in current directory
- Walks up parent directories (up to 5 levels) to find LEAN project root
- Reads `data-folder` configuration

**Example lean.json:**

```json
{
    "data-folder": "data",
    "log-handler": "QuantConnect.Logging.CompositeLogHandler",
    "...": "..."
}
```

**IMPORTANT - Relative Paths:**

Relative paths in `lean.json` are **always relative to the `lean.json` file location**, not the current working directory.

**Example:**
- `lean.json` is located at: `/home/gui/qc/lean.json`
- `lean.json` contains: `"data-folder": "data"`
- Resolved data directory: `/home/gui/qc/data`

This matches LEAN's behavior exactly.

**Usage Example:**

```bash
# Your LEAN project structure:
# /home/gui/qc/
#   ├── lean.json          (contains "data-folder": "data")
#   ├── data/              (will be created here)
#   └── v2-opt/
#       └── main.py

# Run from anywhere within the project:
cd /home/gui/qc/v2-opt
binance-lean download BTCUSDT --resolution hour --start-date 2020-01-01

# Data will be saved to: /home/gui/qc/data/crypto/binance/hour/
# (Not /home/gui/qc/v2-opt/data/)
```

**Verification:**

```bash
# Check what data directory will be used
python3 -c "
from binance_lean import get_config
import logging
logging.basicConfig(level=logging.INFO)
config = get_config()
print(f'Data directory: {config.get_data_dir()}')
"
```

### 3. User Configuration File

Create a configuration file at `~/.binance-lean-config` for global settings.

**Format (JSON):**

```json
{
    "data_dir": "/home/user/lean-data",
    "rate_limit_delay": 0.1,
    "log_level": "INFO"
}
```

**Supported settings:**
- `data_dir` - Path to data directory
- `rate_limit_delay` - Seconds between API requests (default: 0.1)
- `log_level` - Logging level (DEBUG, INFO, WARNING, ERROR)

**Create user config:**

```bash
cat > ~/.binance-lean-config <<EOF
{
    "data_dir": "/home/gui/lean-data",
    "rate_limit_delay": 0.15,
    "log_level": "DEBUG"
}
EOF
```

### 4. Environment Variables

Override configuration with environment variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `BINANCE_LEAN_DATA_DIR` | Data directory path | `/data/lean` |
| `BINANCE_LEAN_RATE_LIMIT` | Rate limit delay (seconds) | `0.05` |
| `BINANCE_LEAN_LOG_LEVEL` | Logging level | `DEBUG` |

**Usage:**

```bash
# Set for current session
export BINANCE_LEAN_DATA_DIR=/custom/data
export BINANCE_LEAN_RATE_LIMIT=0.05

# Run downloader (will use env vars)
binance-lean download BTCUSDT --resolution hour --start-date 2020-01-01

# Or in Python
python3 <<EOF
from binance_lean import BinanceLeanDownloader
downloader = BinanceLeanDownloader()
print(f"Data dir: {downloader.data_dir}")
EOF
```

### 5. Default Values (Lowest Priority)

If no configuration is found, these defaults are used:

- `data_dir`: `"./data"`
- `rate_limit_delay`: `0.1` (seconds)
- `log_level`: `"INFO"`

## Configuration Examples

### Example 1: LEAN Project Integration

```bash
# Working in a LEAN project
cd /path/to/my-lean-project

# lean.json contains:
# {
#   "data-folder": "data",
#   ...
# }

# Download data (will use data/ folder from lean.json)
binance-lean download BTCUSDT --resolution hour --start-date 2020-01-01

# Generate quotes (will also use data/ from lean.json)
binance-lean generate-quotes btcusdt --resolution hour
```

### Example 2: Override Data Directory

```bash
# Even if lean.json exists, override with explicit path
binance-lean download BTCUSDT \
    --resolution hour \
    --start-date 2020-01-01 \
    --data-dir /tmp/crypto-data
```

### Example 3: Python API with Configuration

```python
from binance_lean import BinanceLeanDownloader, get_config
from datetime import datetime

# Check current configuration
config = get_config()
print(f"Data directory: {config.get_data_dir()}")
print(f"Rate limit: {config.get_rate_limit_delay()}")

# Use default configuration (reads from lean.json if available)
downloader = BinanceLeanDownloader()

# Or override specific settings
downloader = BinanceLeanDownloader(
    data_dir="/custom/path",
    rate_limit_delay=0.05
)

downloader.download_symbol("BTCUSDT", Resolution.HOUR, datetime(2020, 1, 1))
```

### Example 4: Multiple Projects

```bash
# Project 1 - Use lean.json
cd /home/user/project1
binance-lean download BTCUSDT --resolution hour --start-date 2020-01-01

# Project 2 - Different data directory
cd /home/user/project2
export BINANCE_LEAN_DATA_DIR=/mnt/data/project2
binance-lean download ETHUSDT --resolution hour --start-date 2020-01-01

# Project 3 - Explicit override
cd /home/user/project3
binance-lean download SOLUSDT \
    --resolution hour \
    --start-date 2020-08-11 \
    --data-dir ./custom-data
```

## Verification

To verify which configuration is being used:

```python
from binance_lean import get_config
import logging

logging.basicConfig(level=logging.DEBUG)

config = get_config()
print(f"Data directory: {config.get_data_dir()}")
print(f"Rate limit delay: {config.get_rate_limit_delay()}")
```

Or with CLI:

```bash
# Enable verbose logging to see configuration sources
binance-lean -v download BTCUSDT --resolution hour --start-date 2020-01-01
```

## Best Practices

1. **LEAN Projects**: Let the library auto-detect `lean.json` - no configuration needed
2. **Multiple Projects**: Use `lean.json` per project for isolated data directories
3. **Global Settings**: Use `~/.binance-lean-config` for system-wide defaults
4. **CI/CD**: Use environment variables for automated deployments
5. **Development**: Use explicit parameters for testing and experimentation

## Troubleshooting

### Data not being saved to expected location

Check configuration priority:

```bash
# Enable debug logging
export BINANCE_LEAN_LOG_LEVEL=DEBUG

# Run and observe where data is saved
binance-lean -v download BTCUSDT --resolution hour --start-date 2020-01-01
```

### lean.json not being detected

Ensure you're running from within a LEAN project directory or a subdirectory of it. The library searches up to 5 parent directories.

```bash
# Check current directory
pwd

# Look for lean.json
find . -name "lean.json" -o -name "lean.json" | head -1
```

### Override not working

Remember the priority order. Explicit parameters always win:

```python
# This will use /custom/data regardless of lean.json
downloader = BinanceLeanDownloader(data_dir="/custom/data")
```
