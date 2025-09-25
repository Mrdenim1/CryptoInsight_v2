"""Trading simulator for P2P Trading Platform"""
import uuid
import time
from datetime import datetime
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)

class TradingSimulator:
    def __init__(self, initial_balance=10000):
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.open_positions = []
        self.closed_positions = []
        
    def get_portfolio_summary(self):
        """Get portfolio summary"""
        open_positions_count = len(self.open_positions)
        margin_used = sum(pos['amount'] * pos['entry_price'] / pos.get('leverage', 1) 
                         for pos in self.open_positions)
        available_balance = self.current_balance - margin_used
        
        # Calculate unrealized P&L
        unrealized_pnl = sum(self.calculate_unrealized_pnl(pos, pos.get('current_price', pos['entry_price'])) 
                           for pos in self.open_positions)
        
        # Calculate total P&L
        realized_pnl = sum(pos.get('pnl', 0) for pos in self.closed_positions)
        total_pnl = realized_pnl + unrealized_pnl
        
        # Calculate win rate
        winning_trades = sum(1 for pos in self.closed_positions if pos.get('pnl', 0) > 0)
        total_trades = len(self.closed_positions)
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Calculate return percentage
        total_return_pct = ((self.current_balance + unrealized_pnl) / self.initial_balance - 1) * 100
        
        return {
            'current_balance': self.current_balance,
            'available_balance': available_balance,
            'margin_used': margin_used,
            'unrealized_pnl': unrealized_pnl,
            'total_pnl': total_pnl,
            'total_return_pct': total_return_pct,
            'open_positions': open_positions_count,
            'closed_positions': total_trades,
            'winning_trades': winning_trades,
            'win_rate': win_rate
        }
    
    def open_position(self, symbol, side, amount, entry_price, leverage=1):
        """Open a new position"""
        try:
            position_value = amount * entry_price
            required_margin = position_value / leverage
            
            if required_margin > self.current_balance:
                return False
                
            position = {
                'id': str(uuid.uuid4())[:8],
                'symbol': symbol,
                'side': side,
                'amount': amount,
                'entry_price': entry_price,
                'leverage': leverage,
                'timestamp': datetime.now(),
                'margin': required_margin
            }
            
            self.open_positions.append(position)
            self.current_balance -= required_margin
            
            logger.info(f"Opened {side} position: {amount} {symbol} @ {entry_price}")
            return True
            
        except Exception as e:
            logger.error(f"Error opening position: {e}")
            return False
    
    def close_position(self, position_id, exit_price):
        """Close a position"""
        try:
            position = None
            for i, pos in enumerate(self.open_positions):
                if pos['id'] == position_id:
                    position = self.open_positions.pop(i)
                    break
            
            if not position:
                return False
                
            # Calculate P&L
            pnl = self.calculate_realized_pnl(position, exit_price)
            
            # Return margin and add P&L
            self.current_balance += position['margin'] + pnl
            
            # Record closed position
            position.update({
                'exit_price': exit_price,
                'pnl': pnl,
                'exit_timestamp': datetime.now()
            })
            self.closed_positions.append(position)
            
            logger.info(f"Closed position {position_id}: P&L = ${pnl:.2f}")
            return True
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
            return False
    
    def calculate_unrealized_pnl(self, position, current_price):
        """Calculate unrealized P&L for a position"""
        try:
            entry_price = position['entry_price']
            amount = position['amount']
            leverage = position.get('leverage', 1)
            side = position['side']
            
            if side.upper() in ['LONG', 'BUY']:
                pnl = (current_price - entry_price) * amount * leverage
            else:  # SHORT/SELL
                pnl = (entry_price - current_price) * amount * leverage
                
            return pnl
        except Exception:
            return 0.0
    
    def calculate_realized_pnl(self, position, exit_price):
        """Calculate realized P&L for a closed position"""
        return self.calculate_unrealized_pnl(position, exit_price)
    
    def get_open_positions(self):
        """Get all open positions"""
        return self.open_positions.copy()
    
    def get_trade_history(self, limit=50):
        """Get trading history"""
        return sorted(self.closed_positions, key=lambda x: x.get('exit_timestamp', datetime.now()), reverse=True)[:limit]
    
    def close_all_positions(self, current_price):
        """Close all open positions"""
        closed_count = 0
        for position in self.open_positions.copy():
            if self.close_position(position['id'], current_price):
                closed_count += 1
        return closed_count