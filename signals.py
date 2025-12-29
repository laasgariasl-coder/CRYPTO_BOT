"""
Signal Generator Module
"""

import logging
from typing import Dict, Any
from datetime import datetime

class SignalGenerator:
    """Generate trading signals"""
    
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
    
    def generate(self, symbol: str, analysis: Dict, indicators: Dict) -> Dict[str, Any]:
        """Generate trading signal"""
        try:
            # Default values
            action = 'HOLD'
            confidence = 0.3
            reasons = []
            
            # Get indicator values
            rsi = indicators.get('rsi', 50)
            current_price = analysis.get('current_price', 0)
            price_change = analysis.get('price_change_24h', 0)
            
            # Simple signal logic
            if rsi < 30 and price_change > -5:  # Oversold but not crashing
                action = 'BUY'
                confidence = 0.7
                reasons.append(f'RSI oversold ({rsi:.1f})')
            elif rsi > 70 and price_change < 5:  # Overbought but not spiking
                action = 'SELL'
                confidence = 0.7
                reasons.append(f'RSI overbought ({rsi:.1f})')
            elif 40 <= rsi <= 60 and abs(price_change) < 2:  # Neutral range
                action = 'HOLD'
                confidence = 0.5
                reasons.append('Market in neutral range')
            
            return {
                'symbol': symbol,
                'action': action,
                'confidence': confidence,
                'price': current_price,
                'reasons': reasons,
                'timestamp': datetime.now().isoformat(),
                'indicators': {
                    'rsi': rsi,
                    'price_change': price_change
                }
            }
            
        except Exception as e:
            self.logger.error(f"Signal error for {symbol}: {e}")
            return {
                'symbol': symbol,
                'action': 'HOLD',
                'confidence': 0.0,
                'price': 0,
                'reasons': ['Error in signal generation'],
                'timestamp': datetime.now().isoformat()
            }