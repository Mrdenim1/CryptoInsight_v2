"""Configuration file for P2P Trading Platform"""
import os
import json

# API URLs
BINANCE_P2P_URL = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
BINANCE_ADVERTISER_URL = "https://p2p.binance.com/en/advertiserDetail?advertiserNo="
BINANCE_MARKET_URL = "https://p2p.binance.com/en/trade"

# Supported symbols
SUPPORTED_SYMBOLS = ["USDT", "BTC", "ETH", "BNB", "USDC", "DAI"]
DEFAULT_SYMBOL = "USDT"
DEFAULT_FIAT = "PEN"

# Default configuration
DEFAULT_CONFIG = {
    'spread_threshold': 1.0,
    'scan_interval': 30,
    'rows_per_page': 20,
    'max_pages': 5,
    'page_delay': 1.0,
    'technical_indicators': {
        'rsi_period': 14,
        'ma_short_period': 7,
        'ma_long_period': 25,
        'confidence_threshold': 70,
        'volatility_period': 20
    }
}

def get_config():
    """Get application configuration"""
    return DEFAULT_CONFIG.copy()

def save_config(config):
    """Save application configuration"""
    try:
        with open('config.json', 'w') as f:
            json.dump(config, f, indent=2)
        return True
    except Exception:
        return False