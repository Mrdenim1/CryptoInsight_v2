"""Configuration file for P2P Trading Platform"""
import os
import json

# API URLs
BINANCE_P2P_URL = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
BINANCE_ADVERTISER_URL = "https://p2p.binance.com/en/advertiserDetail?advertiserNo="
BINANCE_MARKET_URL = "https://p2p.binance.com/en/trade"

# Supported symbols (prioritized: USDT and USDC)
SUPPORTED_SYMBOLS = ["USDT", "USDC", "BTC", "ETH", "BNB", "DAI"]
PRIMARY_SYMBOLS = ["USDT", "USDC"]  # Main symbols to monitor simultaneously
DEFAULT_SYMBOL = "USDT"
DEFAULT_FIAT = "PEN"

# Spread classification thresholds
SPREAD_LOW_THRESHOLD = 0.4      # < 0.4% = low spread (premium opportunities)
SPREAD_MEDIUM_THRESHOLD = 0.8   # 0.4% - 0.8% = medium spread
# > 0.8% = high spread (no opportunity)

# Default configuration
DEFAULT_CONFIG = {
    'spread_threshold': 1.0,
    'scan_interval': 20,  # Wait time after completing all scans
    'rows_per_page': 20,
    'max_pages': 10,      # Increased to get more offers
    'page_delay': 1.0,
    'monitoring_enabled': False,
    'multi_crypto_enabled': True,
    'telegram_alerts_enabled': False,
    'telegram_bot_token': '',
    'telegram_chat_id': '',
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