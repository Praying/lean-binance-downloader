"""
Configuration management for Binance LEAN Data Downloader

Reads configuration from multiple sources with fallback:
1. lean.json (in current directory or LEAN project root)
2. .binance-lean-config (in user's home directory)
3. Environment variables
4. Default values
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class Config:
    """Configuration manager with multiple source fallback"""

    def __init__(self):
        """Initialize configuration from available sources"""
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """
        Load configuration from available sources

        Priority order:
        1. lean.json (current directory)
        2. lean.json (walk up directory tree to find LEAN project root)
        3. ~/.binance-lean-config
        4. Environment variables
        5. Default values

        Returns:
            Dictionary of configuration values
        """
        config = self._get_defaults()

        # Try to load from user config file
        user_config = self._load_user_config()
        if user_config:
            config.update(user_config)

        # Try to load from lean.json
        lean_config = self._load_lean_json()
        if lean_config:
            config.update(lean_config)

        # Override with environment variables
        env_config = self._load_from_env()
        config.update(env_config)

        logger.debug(f"Loaded configuration: data_dir={config['data_dir']}")

        return config

    def _get_defaults(self) -> Dict[str, Any]:
        """Get default configuration values"""
        return {
            "data_dir": "./data",
            "rate_limit_delay": 0.1,
            "log_level": "INFO",
        }

    def _load_lean_json(self) -> Optional[Dict[str, Any]]:
        """
        Load configuration from lean.json

        Searches for lean.json in:
        1. Current directory
        2. Parent directories (up to 5 levels)

        Returns:
            Dictionary with data_dir if found, None otherwise
        """
        # Check current directory
        lean_path = Path.cwd() / "lean.json"

        if not lean_path.exists():
            # Walk up directory tree to find lean.json
            current = Path.cwd()
            for _ in range(5):  # Max 5 levels up
                parent = current.parent
                if parent == current:  # Reached root
                    break
                lean_path = parent / "lean.json"
                if lean_path.exists():
                    break
                current = parent

        if not lean_path.exists():
            logger.debug("No lean.json found")
            return None

        try:
            with open(lean_path, "r") as f:
                lean_config = json.load(f)

            config = {}

            # Extract data-folder configuration
            if "data-folder" in lean_config:
                data_folder = lean_config["data-folder"]

                # IMPORTANT: Relative paths in lean.json are relative to the lean.json location
                # For example, if lean.json contains "data-folder": "data"
                # and lean.json is at /home/gui/qc/lean.json
                # then the data folder is /home/gui/qc/data
                if not os.path.isabs(data_folder):
                    # Resolve relative to lean.json location
                    data_folder = str((lean_path.parent / data_folder).resolve())

                config["data_dir"] = data_folder
                logger.info(f"Loaded data directory from lean.json: {data_folder}")
                logger.debug(f"lean.json location: {lean_path.parent}")
                logger.debug(f"Resolved data path: {data_folder}")

            return config if config else None

        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to read lean.json: {e}")
            return None

    def _load_user_config(self) -> Optional[Dict[str, Any]]:
        """
        Load configuration from user config file

        Looks for ~/.binance-lean-config

        Returns:
            Dictionary of configuration values if found
        """
        config_path = Path.home() / ".binance-lean-config"

        if not config_path.exists():
            return None

        try:
            with open(config_path, "r") as f:
                config = json.load(f)

            logger.info(f"Loaded configuration from {config_path}")
            return config

        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to read user config: {e}")
            return None

    def _load_from_env(self) -> Dict[str, Any]:
        """
        Load configuration from environment variables

        Supported variables:
        - BINANCE_LEAN_DATA_DIR: Data directory path
        - BINANCE_LEAN_RATE_LIMIT: Rate limit delay in seconds
        - BINANCE_LEAN_LOG_LEVEL: Logging level

        Returns:
            Dictionary of configuration values from environment
        """
        config = {}

        if "BINANCE_LEAN_DATA_DIR" in os.environ:
            config["data_dir"] = os.environ["BINANCE_LEAN_DATA_DIR"]
            logger.debug(f"Using data dir from env: {config['data_dir']}")

        if "BINANCE_LEAN_RATE_LIMIT" in os.environ:
            try:
                config["rate_limit_delay"] = float(os.environ["BINANCE_LEAN_RATE_LIMIT"])
            except ValueError:
                logger.warning("Invalid BINANCE_LEAN_RATE_LIMIT value, using default")

        if "BINANCE_LEAN_LOG_LEVEL" in os.environ:
            config["log_level"] = os.environ["BINANCE_LEAN_LOG_LEVEL"]

        return config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value

        Args:
            key: Configuration key
            default: Default value if key not found

        Returns:
            Configuration value or default
        """
        return self.config.get(key, default)

    def get_data_dir(self) -> str:
        """Get configured data directory"""
        return self.config.get("data_dir", "./data")

    def get_rate_limit_delay(self) -> float:
        """Get configured rate limit delay"""
        return self.config.get("rate_limit_delay", 0.1)


# Global configuration instance
_config_instance: Optional[Config] = None


def get_config() -> Config:
    """
    Get global configuration instance

    Returns:
        Singleton Config instance
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance


def reset_config():
    """Reset global configuration (mainly for testing)"""
    global _config_instance
    _config_instance = None
