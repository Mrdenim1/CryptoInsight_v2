"""Alert system for P2P Trading Platform"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class AlertSystem:
    def __init__(self, confidence_threshold=70):
        self.confidence_threshold = confidence_threshold
        self.alerts = []
        
    def add_alert(self, alert_type, message, data=None):
        """Add a new alert"""
        alert = {
            'id': len(self.alerts) + 1,
            'type': alert_type,
            'message': message,
            'data': data or {},
            'timestamp': datetime.now(),
            'acknowledged': False
        }
        self.alerts.append(alert)
        logger.info(f"Alert added: {alert_type} - {message}")
    
    def get_alerts(self, limit=10):
        """Get recent alerts"""
        return sorted(self.alerts, key=lambda x: x['timestamp'], reverse=True)[:limit]
    
    def acknowledge_alert(self, alert_id):
        """Mark alert as acknowledged"""
        for alert in self.alerts:
            if alert['id'] == alert_id:
                alert['acknowledged'] = True
                return True
        return False
    
    def check_spread_alert(self, market_data, threshold):
        """Check if spread is below threshold"""
        if market_data and market_data.get('spread_percentage', 0) < threshold:
            self.add_alert(
                'SPREAD_OPPORTUNITY',
                f"Low spread detected: {market_data['spread_percentage']:.2f}%",
                market_data
            )
    
    def check_technical_alert(self, signal_data):
        """Check technical analysis alerts"""
        if signal_data['confidence'] >= self.confidence_threshold:
            self.add_alert(
                'TECHNICAL_SIGNAL',
                f"Strong {signal_data['signal']} signal with {signal_data['confidence']:.1f}% confidence",
                signal_data
            )
    
    def check_volume_alert(self, market_data):
        """Check volume-based alerts"""
        if market_data:
            total_volume = market_data.get('total_buy_volume', 0) + market_data.get('total_sell_volume', 0)
            if total_volume > 1000000:  # Large volume threshold
                self.add_alert(
                    'HIGH_VOLUME',
                    f"High trading volume detected: ${total_volume:,.0f}",
                    market_data
                )
    
    def get_alert_summary(self):
        """Get alert summary"""
        unacknowledged = sum(1 for alert in self.alerts if not alert['acknowledged'])
        recent_alerts = len([a for a in self.alerts if a['timestamp'] > datetime.now() - timedelta(hours=24)])
        
        return {
            'total_alerts': len(self.alerts),
            'unacknowledged': unacknowledged,
            'recent_alerts': recent_alerts
        }