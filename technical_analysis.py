"""Technical analysis functions"""
import numpy as np
import pandas as pd
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class TechnicalAnalyzer:
    def __init__(self, rsi_period=14, ma_short=7, ma_long=25, volatility_period=20):
        self.rsi_period = rsi_period
        self.ma_short = ma_short
        self.ma_long = ma_long
        self.volatility_period = volatility_period

    def calculate_rsi(self, prices, period=None):
        """Calculate RSI"""
        if period is None:
            period = self.rsi_period
            
        if len(prices) < period + 1:
            return 50.0
            
        prices = np.array(prices)
        deltas = np.diff(prices)
        
        gains = deltas.copy()
        losses = deltas.copy()
        
        gains[gains < 0] = 0
        losses[losses > 0] = 0
        losses = np.abs(losses)
        
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100.0
            
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi

    def calculate_moving_average(self, prices, period):
        """Calculate moving average"""
        if len(prices) < period:
            return None
        return np.mean(prices[-period:])

    def calculate_volatility(self, prices, period=None):
        """Calculate volatility"""
        if period is None:
            period = self.volatility_period
            
        if len(prices) < period:
            return 0.0
            
        prices = np.array(prices)
        returns = np.diff(prices) / prices[:-1]
        return np.std(returns[-period:]) if len(returns) >= period else 0.0

    def generate_trading_signal(self, historical_data, current_data):
        """Generate trading signal based on technical indicators"""
        try:
            if historical_data.empty or len(historical_data) < self.ma_long:
                return {
                    'signal': 'HOLD',
                    'confidence': 50.0,
                    'rsi': 50.0,
                    'volatility': 0.0,
                    'summary': 'Insufficient data for analysis',
                    'individual_signals': [],
                    'patterns': []
                }

            prices = historical_data['best_buy_price'].tolist()
            
            # Calculate indicators
            rsi = self.calculate_rsi(prices)
            ma_short = self.calculate_moving_average(prices, self.ma_short)
            ma_long = self.calculate_moving_average(prices, self.ma_long)
            volatility = self.calculate_volatility(prices)
            
            # Generate signals
            signals = []
            
            # RSI signal
            if rsi > 70:
                signals.append(('RSI', 'SELL', 0.8))
            elif rsi < 30:
                signals.append(('RSI', 'BUY', 0.8))
            else:
                signals.append(('RSI', 'NEUTRAL', 0.3))
            
            # Moving average signal
            if ma_short and ma_long:
                if ma_short > ma_long * 1.01:
                    signals.append(('MA Cross', 'BUY', 0.6))
                elif ma_short < ma_long * 0.99:
                    signals.append(('MA Cross', 'SELL', 0.6))
                else:
                    signals.append(('MA Cross', 'NEUTRAL', 0.3))
            
            # Volatility signal
            if volatility > 0.05:
                signals.append(('Volatility', 'HIGH_RISK', 0.7))
            else:
                signals.append(('Volatility', 'LOW_RISK', 0.5))
            
            # Calculate overall signal
            buy_weight = sum(s[2] for s in signals if s[1] in ['BUY', 'LONG'])
            sell_weight = sum(s[2] for s in signals if s[1] in ['SELL', 'SHORT'])
            
            if buy_weight > sell_weight:
                final_signal = 'LONG'
                confidence = min(90, (buy_weight / len(signals)) * 100)
            elif sell_weight > buy_weight:
                final_signal = 'SHORT'
                confidence = min(90, (sell_weight / len(signals)) * 100)
            else:
                final_signal = 'HOLD'
                confidence = 50.0
            
            return {
                'signal': final_signal,
                'confidence': confidence,
                'rsi': rsi,
                'volatility': volatility,
                'summary': f'Technical analysis suggests {final_signal} with {confidence:.1f}% confidence',
                'individual_signals': signals,
                'patterns': self._detect_patterns(prices)
            }
            
        except Exception as e:
            logger.error(f"Error generating trading signal: {e}")
            return {
                'signal': 'HOLD',
                'confidence': 50.0,
                'rsi': 50.0,
                'volatility': 0.0,
                'summary': 'Analysis error occurred',
                'individual_signals': [],
                'patterns': []
            }

    def _detect_patterns(self, prices):
        """Detect basic candlestick patterns"""
        patterns = []
        
        if len(prices) < 5:
            return patterns
            
        # Simple trend detection
        recent_trend = np.polyfit(range(5), prices[-5:], 1)[0]
        
        if recent_trend > 0.01:
            patterns.append("Upward trend detected")
        elif recent_trend < -0.01:
            patterns.append("Downward trend detected")
        
        return patterns