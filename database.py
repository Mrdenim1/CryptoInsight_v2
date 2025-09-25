"""Database functions for P2P Trading Platform"""
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import logging
import hashlib
import json

logger = logging.getLogger(__name__)

def init_db():
    """Initialize database tables"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        # Create market data table (original)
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
        
        # Create minute-level market data table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS market_data_minute (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME NOT NULL,
                symbol TEXT NOT NULL,
                fiat TEXT NOT NULL,
                best_buy_price REAL,
                best_sell_price REAL,
                spread REAL,
                spread_percentage REAL,
                spread_category TEXT,  -- 'low', 'medium', 'high'
                total_buy_offers INTEGER,
                total_sell_offers INTEGER,
                total_buy_volume REAL,
                total_sell_volume REAL,
                scan_duration_seconds REAL,
                hour_of_day INTEGER,
                day_of_week INTEGER
            )
        ''')
        
        # Create offer tracking table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS offer_tracking (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                offer_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                fiat TEXT NOT NULL,
                side TEXT NOT NULL,  -- 'BUY' or 'SELL'
                price REAL NOT NULL,
                spread_percentage REAL,
                spread_category TEXT,
                volume REAL,
                merchant_name TEXT,
                merchant_reputation REAL,
                first_seen DATETIME NOT NULL,
                last_seen DATETIME NOT NULL,
                duration_minutes REAL,
                status TEXT DEFAULT 'active',  -- 'active', 'disappeared'
                UNIQUE(offer_id, symbol, fiat)
            )
        ''')
        
        # Create hourly trends table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hourly_trends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_hour DATETIME NOT NULL,
                symbol TEXT NOT NULL,
                fiat TEXT NOT NULL,
                avg_spread REAL,
                min_spread REAL,
                max_spread REAL,
                avg_volume REAL,
                opportunity_count INTEGER,
                low_spread_count INTEGER,  -- spreads < 0.4%
                avg_duration_minutes REAL,
                UNIQUE(date_hour, symbol, fiat)
            )
        ''')
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_market_minute_timestamp ON market_data_minute(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_market_minute_symbol ON market_data_minute(symbol)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_offer_tracking_first_seen ON offer_tracking(first_seen)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_offer_tracking_spread ON offer_tracking(spread_category)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_hourly_trends_date_hour ON hourly_trends(date_hour)')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully with expanded tables")
    except Exception as e:
        logger.error(f"Database initialization error: {e}")

def classify_spread(spread_percentage):
    """Classify spread into categories"""
    if spread_percentage < 0.4:
        return 'low'
    elif spread_percentage <= 0.8:
        return 'medium'
    else:
        return 'high'

def generate_offer_id(offer_data):
    """Generate unique offer ID based on offer data"""
    adv = offer_data.get('adv', offer_data)
    advertiser = offer_data.get('advertiser', {})
    
    # Create unique ID from price, merchant, and min amount
    unique_string = f"{adv.get('price', 0)}_{advertiser.get('nickName', 'unknown')}_{adv.get('minSingleTransAmount', 0)}"
    return hashlib.md5(unique_string.encode()).hexdigest()[:16]

def save_market_data(market_summary):
    """Save market data to database (original function)"""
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

def save_minute_market_data(market_summary, scan_duration):
    """Save minute-level market data with enhanced tracking"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        now = datetime.now()
        spread_category = classify_spread(market_summary['spread_percentage'])
        
        cursor.execute('''
            INSERT INTO market_data_minute 
            (timestamp, symbol, fiat, best_buy_price, best_sell_price, spread, spread_percentage,
             spread_category, total_buy_offers, total_sell_offers, total_buy_volume, total_sell_volume,
             scan_duration_seconds, hour_of_day, day_of_week)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            now,
            market_summary['symbol'],
            market_summary['fiat'],
            market_summary['best_buy_price'],
            market_summary['best_sell_price'],
            market_summary['spread'],
            market_summary['spread_percentage'],
            spread_category,
            market_summary['total_buy_offers'],
            market_summary['total_sell_offers'],
            market_summary.get('total_buy_volume', 0),
            market_summary.get('total_sell_volume', 0),
            scan_duration,
            now.hour,
            now.weekday()
        ))
        
        conn.commit()
        conn.close()
        logger.debug(f"Saved minute data for {market_summary['symbol']} - Spread: {spread_category} ({market_summary['spread_percentage']:.3f}%)")
    except Exception as e:
        logger.error(f"Error saving minute market data: {e}")

def track_offers(offers, symbol, fiat, side):
    """Track individual offers for duration analysis"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        current_time = datetime.now()
        current_offer_ids = set()
        
        for offer in offers:
            offer_id = generate_offer_id(offer)
            current_offer_ids.add(offer_id)
            
            adv = offer.get('adv', offer)
            advertiser = offer.get('advertiser', {})
            
            price = float(adv.get('price', 0))
            volume = float(adv.get('tradableQuantity', 0))
            merchant_name = advertiser.get('nickName', 'Unknown')
            merchant_reputation = float(advertiser.get('orderCompleteRate', 0))
            
            # Calculate spread percentage (simplified - you might want to use actual market spread)
            spread_percentage = 0.0  # Will be calculated properly in the monitoring system
            spread_category = classify_spread(spread_percentage)
            
            # Check if offer exists
            cursor.execute('''
                SELECT id, first_seen FROM offer_tracking 
                WHERE offer_id = ? AND symbol = ? AND fiat = ?
            ''', (offer_id, symbol, fiat))
            
            existing_offer = cursor.fetchone()
            
            if existing_offer:
                # Update existing offer
                cursor.execute('''
                    UPDATE offer_tracking 
                    SET last_seen = ?, status = 'active', price = ?, volume = ?, 
                        merchant_reputation = ?, spread_percentage = ?, spread_category = ?
                    WHERE offer_id = ? AND symbol = ? AND fiat = ?
                ''', (current_time, price, volume, merchant_reputation, 
                      spread_percentage, spread_category, offer_id, symbol, fiat))
            else:
                # Insert new offer
                cursor.execute('''
                    INSERT INTO offer_tracking 
                    (offer_id, symbol, fiat, side, price, spread_percentage, spread_category,
                     volume, merchant_name, merchant_reputation, first_seen, last_seen, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                ''', (offer_id, symbol, fiat, side, price, spread_percentage, spread_category,
                      volume, merchant_name, merchant_reputation, current_time, current_time))
        
        # Mark disappeared offers
        if current_offer_ids:
            placeholders = ','.join(['?' for _ in current_offer_ids])
            cursor.execute(f'''
                UPDATE offer_tracking 
                SET status = 'disappeared',
                    duration_minutes = (julianday(?) - julianday(first_seen)) * 24 * 60
                WHERE symbol = ? AND fiat = ? AND side = ? 
                AND offer_id NOT IN ({placeholders}) AND status = 'active'
            ''', [current_time, symbol, fiat, side] + list(current_offer_ids))
        
        conn.commit()
        conn.close()
        
        logger.debug(f"Tracked {len(offers)} {side} offers for {symbol}/{fiat}")
        
    except Exception as e:
        logger.error(f"Error tracking offers: {e}")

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

def get_minute_history(symbol, fiat, hours=24):
    """Get minute-level historical data"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        
        query = '''
            SELECT timestamp, best_buy_price, best_sell_price, spread_percentage, 
                   spread_category, total_buy_volume, total_sell_volume, scan_duration_seconds
            FROM market_data_minute 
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
        logger.error(f"Error getting minute history: {e}")
        return pd.DataFrame()

def get_hourly_trends(symbol, fiat, days=7):
    """Get hourly trends for analysis"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        
        query = '''
            SELECT 
                strftime('%H', timestamp) as hour,
                AVG(spread_percentage) as avg_spread,
                MIN(spread_percentage) as min_spread,
                MAX(spread_percentage) as max_spread,
                AVG(total_buy_volume + total_sell_volume) as avg_volume,
                COUNT(CASE WHEN spread_category = 'low' THEN 1 END) as low_spread_count,
                COUNT(*) as total_records
            FROM market_data_minute
            WHERE symbol = ? AND fiat = ?
            AND timestamp >= datetime('now', '-{} days')
            GROUP BY strftime('%H', timestamp)
            ORDER BY hour
        '''.format(days)
        
        df = pd.read_sql_query(query, conn, params=(symbol, fiat))
        conn.close()
        
        return df
    except Exception as e:
        logger.error(f"Error getting hourly trends: {e}")
        return pd.DataFrame()

def get_offer_duration_stats(symbol, fiat, spread_category='low', hours=24):
    """Get statistics about offer durations for specific spread categories"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        
        query = '''
            SELECT 
                AVG(duration_minutes) as avg_duration,
                MIN(duration_minutes) as min_duration,
                MAX(duration_minutes) as max_duration,
                COUNT(*) as total_offers
            FROM offer_tracking
            WHERE symbol = ? AND fiat = ? 
            AND spread_category = ?
            AND status = 'disappeared'
            AND first_seen >= datetime('now', '-{} hours')
        '''.format(hours)
        
        cursor = conn.cursor()
        cursor.execute(query, (symbol, fiat, spread_category))
        result = cursor.fetchone()
        conn.close()
        
        if result and result[0]:
            return {
                'avg_duration': float(result[0]),
                'min_duration': float(result[1]) if result[1] else 0,
                'max_duration': float(result[2]) if result[2] else 0,
                'total_offers': int(result[3])
            }
        else:
            return {
                'avg_duration': 0.0,
                'min_duration': 0.0,
                'max_duration': 0.0,
                'total_offers': 0
            }
    except Exception as e:
        logger.error(f"Error getting offer duration stats: {e}")
        return {
            'avg_duration': 0.0,
            'min_duration': 0.0,
            'max_duration': 0.0,
            'total_offers': 0
        }

def get_active_offers_count():
    """Get count of currently tracked active offers"""
    try:
        conn = sqlite3.connect('p2p_trading_platform.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT symbol, fiat, spread_category, COUNT(*) as count
            FROM offer_tracking
            WHERE status = 'active'
            AND last_seen >= datetime('now', '-5 minutes')
            GROUP BY symbol, fiat, spread_category
            ORDER BY symbol, spread_category
        ''')
        
        results = cursor.fetchall()
        conn.close()
        
        return results
    except Exception as e:
        logger.error(f"Error getting active offers count: {e}")
        return []