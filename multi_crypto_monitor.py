"""
Advanced Multi-Cryptocurrency P2P Monitor
Monitors USDT and USDC simultaneously with enhanced tracking
"""
import threading
import time
import logging
from datetime import datetime
from typing import Dict, List
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Local imports
import binance_api
import database
from config import PRIMARY_SYMBOLS, DEFAULT_FIAT, SPREAD_LOW_THRESHOLD, SPREAD_MEDIUM_THRESHOLD

logger = logging.getLogger(__name__)

class MultiCryptoMonitor:
    def __init__(self, config):
        self.config = config
        self.running = False
        self.scan_results = {}
        self.scan_times = {}
        self.cycle_count = 0
        
        # Threading
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=len(PRIMARY_SYMBOLS))
        
        # Statistics
        self.stats = {
            'total_cycles': 0,
            'total_scan_time': 0.0,
            'offers_tracked': 0,
            'alerts_triggered': 0
        }
        
    def start_monitoring(self):
        """Start the multi-crypto monitoring system"""
        if self.running:
            logger.warning("Monitor already running")
            return False
            
        self.running = True
        logger.info("🚀 Starting Multi-Crypto Monitor for USDT and USDC")
        
        # Start monitoring in separate thread
        monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        monitor_thread.start()
        
        return True
    
    def stop_monitoring(self):
        """Stop the monitoring system"""
        logger.info("⏹️ Stopping Multi-Crypto Monitor")
        self.running = False
        
    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.running:
            try:
                cycle_start_time = time.time()
                
                logger.info(f"🔄 Starting monitoring cycle #{self.cycle_count + 1}")
                
                # Scan all primary symbols simultaneously
                self._scan_all_symbols()
                
                # Process results and save data
                self._process_scan_results()
                
                # Update statistics
                cycle_duration = time.time() - cycle_start_time
                self._update_stats(cycle_duration)
                
                # Log cycle completion
                self._log_cycle_completion(cycle_duration)
                
                # Wait for next cycle (20 seconds as specified)
                if self.running:
                    logger.info(f"⏳ Waiting {self.config['scan_interval']} seconds for next cycle...")
                    time.sleep(self.config['scan_interval'])
                    
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(5)  # Brief pause before retry
                
    def _scan_all_symbols(self):
        """Scan all symbols simultaneously using threading"""
        futures = []
        self.scan_results = {}
        self.scan_times = {}
        
        # Submit scanning tasks for each symbol
        for symbol in PRIMARY_SYMBOLS:
            future = self.executor.submit(self._scan_single_symbol, symbol)
            futures.append((symbol, future))
        
        # Collect results
        for symbol, future in futures:
            try:
                result = future.result(timeout=60)  # 60 second timeout per symbol
                with self.lock:
                    self.scan_results[symbol] = result
                    
            except Exception as e:
                logger.error(f"Error scanning {symbol}: {e}")
                with self.lock:
                    self.scan_results[symbol] = None
                    
    def _scan_single_symbol(self, symbol):
        """Scan a single cryptocurrency symbol"""
        try:
            start_time = time.time()
            
            logger.info(f"📊 Scanning {symbol}/PEN...")
            
            # Get market data
            market_summary = binance_api.get_market_summary(
                symbol=symbol,
                fiat=DEFAULT_FIAT,
                rows_per_page=self.config['rows_per_page'],
                max_pages=self.config['max_pages'],
                page_delay=self.config['page_delay']
            )
            
            scan_duration = time.time() - start_time
            
            if market_summary:
                # Track individual offers
                if market_summary.get('all_buy_offers'):
                    database.track_offers(market_summary['all_buy_offers'], symbol, DEFAULT_FIAT, 'BUY')
                    
                if market_summary.get('all_sell_offers'):
                    database.track_offers(market_summary['all_sell_offers'], symbol, DEFAULT_FIAT, 'SELL')
                
                # Calculate proper spread percentages for offer tracking
                self._update_offer_spreads(market_summary)
                
                # Save minute-level data
                database.save_minute_market_data(market_summary, scan_duration)
                
                # Check for alerts
                self._check_alerts(market_summary)
                
                logger.info(f"✅ {symbol} scan complete: {market_summary['spread_percentage']:.3f}% spread, "
                          f"{market_summary['total_buy_offers'] + market_summary['total_sell_offers']} offers, "
                          f"{scan_duration:.1f}s")
                
                return {
                    'symbol': symbol,
                    'data': market_summary,
                    'scan_duration': scan_duration,
                    'success': True
                }
            else:
                logger.warning(f"❌ Failed to get data for {symbol}")
                return {
                    'symbol': symbol,
                    'data': None,
                    'scan_duration': scan_duration,
                    'success': False
                }
                
        except Exception as e:
            logger.error(f"Error scanning {symbol}: {e}")
            return {
                'symbol': symbol,
                'data': None,
                'scan_duration': time.time() - start_time,
                'success': False,
                'error': str(e)
            }
    
    def _update_offer_spreads(self, market_summary):
        """Update spread percentages for individual offers"""
        try:
            best_buy_price = market_summary['best_buy_price']
            best_sell_price = market_summary['best_sell_price']
            
            # Update buy offers with spread calculations
            for offer in market_summary.get('all_buy_offers', []):
                offer_id = database.generate_offer_id(offer)
                adv = offer.get('adv', offer)
                offer_price = float(adv.get('price', 0))
                
                # Calculate spread for this specific offer vs best sell price
                if best_sell_price > 0:
                    spread_pct = ((best_sell_price - offer_price) / offer_price) * 100
                    
                    # Update in database
                    self._update_offer_spread_in_db(offer_id, spread_pct)
            
            # Update sell offers with spread calculations  
            for offer in market_summary.get('all_sell_offers', []):
                offer_id = database.generate_offer_id(offer)
                adv = offer.get('adv', offer)
                offer_price = float(adv.get('price', 0))
                
                # Calculate spread for this specific offer vs best buy price
                if best_buy_price > 0:
                    spread_pct = ((offer_price - best_buy_price) / best_buy_price) * 100
                    
                    # Update in database
                    self._update_offer_spread_in_db(offer_id, spread_pct)
                    
        except Exception as e:
            logger.error(f"Error updating offer spreads: {e}")
    
    def _update_offer_spread_in_db(self, offer_id, spread_percentage):
        """Update spread percentage for a specific offer in database"""
        try:
            import sqlite3
            conn = sqlite3.connect('p2p_trading_platform.db')
            cursor = conn.cursor()
            
            spread_category = database.classify_spread(spread_percentage)
            
            cursor.execute('''
                UPDATE offer_tracking 
                SET spread_percentage = ?, spread_category = ?
                WHERE offer_id = ?
            ''', (spread_percentage, spread_category, offer_id))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error updating offer spread in DB: {e}")
    
    def _check_alerts(self, market_summary):
        """Check for alert conditions and trigger notifications"""
        try:
            spread_pct = market_summary['spread_percentage']
            symbol = market_summary['symbol']
            
            # Low spread alert (< 0.4%)
            if spread_pct < SPREAD_LOW_THRESHOLD:
                self.stats['alerts_triggered'] += 1
                
                # Get duration statistics for context
                duration_stats = database.get_offer_duration_stats(symbol, DEFAULT_FIAT, 'low')
                avg_duration = duration_stats.get('avg_duration', 2.0)
                
                alert_message = (
                    f"🚨 LOW SPREAD ALERT!\n"
                    f"Symbol: {symbol}/PEN\n"
                    f"Spread: {spread_pct:.3f}%\n"
                    f"Buy: {market_summary['best_buy_price']:.3f} PEN\n"
                    f"Sell: {market_summary['best_sell_price']:.3f} PEN\n"
                    f"Expected Duration: {avg_duration:.1f} minutes\n"
                    f"Volume: ${market_summary.get('total_buy_volume', 0):,.0f}"
                )
                
                logger.warning(alert_message)
                
                # TODO: Send Telegram alert here when implemented
                # self._send_telegram_alert(alert_message)
                
            # Medium spread info
            elif spread_pct <= SPREAD_MEDIUM_THRESHOLD:
                logger.info(f"📊 Medium spread for {symbol}: {spread_pct:.3f}%")
                
        except Exception as e:
            logger.error(f"Error checking alerts: {e}")
    
    def _process_scan_results(self):
        """Process and analyze scan results"""
        successful_scans = 0
        total_offers = 0
        
        for symbol, result in self.scan_results.items():
            if result and result['success']:
                successful_scans += 1
                if result['data']:
                    total_offers += result['data']['total_buy_offers'] + result['data']['total_sell_offers']
        
        self.stats['offers_tracked'] += total_offers
        
        logger.info(f"📈 Cycle summary: {successful_scans}/{len(PRIMARY_SYMBOLS)} successful scans, "
                   f"{total_offers} total offers processed")
    
    def _update_stats(self, cycle_duration):
        """Update monitoring statistics"""
        self.cycle_count += 1
        self.stats['total_cycles'] = self.cycle_count
        self.stats['total_scan_time'] += cycle_duration
        
    def _log_cycle_completion(self, cycle_duration):
        """Log cycle completion with performance metrics"""
        avg_cycle_time = self.stats['total_scan_time'] / self.stats['total_cycles']
        
        logger.info(
            f"✅ Cycle #{self.cycle_count} completed in {cycle_duration:.1f}s "
            f"(avg: {avg_cycle_time:.1f}s) | "
            f"Alerts: {self.stats['alerts_triggered']} | "
            f"Offers tracked: {self.stats['offers_tracked']}"
        )
    
    def get_monitoring_stats(self):
        """Get current monitoring statistics"""
        if self.stats['total_cycles'] > 0:
            avg_cycle_time = self.stats['total_scan_time'] / self.stats['total_cycles']
            avg_offers_per_cycle = self.stats['offers_tracked'] / self.stats['total_cycles']
        else:
            avg_cycle_time = 0
            avg_offers_per_cycle = 0
            
        return {
            'running': self.running,
            'total_cycles': self.stats['total_cycles'],
            'avg_cycle_time': avg_cycle_time,
            'total_offers_tracked': self.stats['offers_tracked'],
            'avg_offers_per_cycle': avg_offers_per_cycle,
            'alerts_triggered': self.stats['alerts_triggered'],
            'uptime_minutes': (time.time() - self.start_time) / 60 if hasattr(self, 'start_time') else 0
        }
    
    def get_active_offers_summary(self):
        """Get summary of currently active offers"""
        return database.get_active_offers_count()
    
    def get_recent_alerts(self, limit=10):
        """Get recent alert information"""
        # This would integrate with the alert system
        # For now, return placeholder data
        return []

# Global monitor instance
_monitor_instance = None

def get_monitor_instance(config):
    """Get or create monitor instance"""
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = MultiCryptoMonitor(config)
        _monitor_instance.start_time = time.time()
    return _monitor_instance

def start_monitoring(config):
    """Start the multi-crypto monitoring system"""
    monitor = get_monitor_instance(config)
    return monitor.start_monitoring()

def stop_monitoring():
    """Stop the monitoring system"""
    global _monitor_instance
    if _monitor_instance:
        _monitor_instance.stop_monitoring()
        
def get_monitoring_stats():
    """Get monitoring statistics"""
    global _monitor_instance
    if _monitor_instance:
        return _monitor_instance.get_monitoring_stats()
    return None

def is_monitoring_active():
    """Check if monitoring is currently active"""
    global _monitor_instance
    return _monitor_instance and _monitor_instance.running