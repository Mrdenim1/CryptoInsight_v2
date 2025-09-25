"""Database functions for P2P Trading Platform"""
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

def init_db():
    """Initialize database tables"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        # Create market data table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS market_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                symbol TEXT NOT NULL,
                fiat TEXT NOT NULL,
                best_buy_price REAL,
                best_sell_price REAL,
                spread REAL,
                spread_percentage REAL,
                total_buy_offers INTEGER,
                total_sell_offers INTEGER
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization error: {e}")

def save_market_data(market_summary):
    """Save market data to database"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO market_data 
            (symbol, fiat, best_buy_price, best_sell_price, spread, spread_percentage, total_buy_offers, total_sell_offers)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            market_summary['symbol'],
            market_summary['fiat'],
            market_summary['best_buy_price'],
            market_summary['best_sell_price'],
            market_summary['spread'],
            market_summary['spread_percentage'],
            market_summary['total_buy_offers'],
            market_summary['total_sell_offers']
        ))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error saving market data: {e}")

def get_market_history(symbol, fiat, hours):
    """Get historical market data"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        
        query = '''
            SELECT timestamp, best_buy_price, best_sell_price, spread_percentage
            FROM market_data 
            WHERE symbol = ? AND fiat = ? 
            AND timestamp >= datetime('now', '-{} hours')
            ORDER BY timestamp
        '''.format(hours)
        
        df = pd.read_sql_query(query, conn, params=(symbol, fiat))
        conn.close()
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        return df
    except Exception as e:
        logger.error(f"Error getting market history: {e}")
        return pd.DataFrame()