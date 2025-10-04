"""
Setup configuration for Binance LEAN Data Downloader
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read README
readme_file = Path(__file__).parent / "README.md"
long_description = readme_file.read_text(encoding="utf-8") if readme_file.exists() else ""

setup(
    name="binance-lean-data-downloader",
    version="1.0.0",
    author="Gui",
    author_email="",
    description="Download Binance cryptocurrency data in QuantConnect LEAN format",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/binance-lean-data-downloader",
    project_urls={
        "Bug Tracker": "https://github.com/yourusername/binance-lean-data-downloader/issues",
        "Documentation": "https://github.com/yourusername/binance-lean-data-downloader#readme",
        "Source Code": "https://github.com/yourusername/binance-lean-data-downloader",
    },
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "Intended Audience :: Financial and Insurance Industry",
        "Topic :: Office/Business :: Financial :: Investment",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
    install_requires=[
        "requests>=2.31.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "binance-lean=binance_lean.cli:main",
        ],
    },
    keywords="binance cryptocurrency trading quantconnect lean backtesting data downloader",
)
