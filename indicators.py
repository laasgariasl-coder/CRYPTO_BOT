"""
Indicator Calculator Module
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any
import logging

class IndicatorCalculator:
    """Calculate technical indicators"""
    
    def __init__(self, config=None, logger=None):
        self.config = config or {}
        self.logger = logger or logging.getLogger(__name__)
    
    def calculate_rsi(self, closes: List[float], period: int = 14) -> float:
        """Calculate RSI"""
        if len(closes) < period:
            return 50.0
        
        try:
            series = pd.Series(closes)
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
            
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            return float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else 50.0
        except Exception as e:
            self.logger.error(f"RSI calculation error: {e}")
            return 50.0
    
    def calculate_macd(self, closes: List[float]) -> Dict[str, float]:
        """Calculate MACD"""
        if len(closes) < 26:
            return {'macd': 0.0, 'signal': 0.0, 'histogram': 0.0}
        
        try:
            series = pd.Series(closes)
            exp1 = series.ewm(span=12, adjust=False).mean()
            exp2 = series.ewm(span=26, adjust=False).mean()
            macd_line = exp1 - exp2
            signal_line = macd_line.ewm(span=9, adjust=False).mean()
            histogram = macd_line - signal_line
            
            return {
                'macd': float(macd_line.iloc[-1]) if not pd.isna(macd_line.iloc[-1]) else 0.0,
                'signal': float(signal_line.iloc[-1]) if not pd.isna(signal_line.iloc[-1]) else 0.0,
                'histogram': float(histogram.iloc[-1]) if not pd.isna(histogram.iloc[-1]) else 0.0
            }
        except Exception as e:
            self.logger.error(f"MACD calculation error: {e}")
            return {'macd': 0.0, 'signal': 0.0, 'histogram': 0.0}
    
    def calculate_sma(self, closes: List[float], period: int) -> float:
        """Calculate Simple Moving Average"""
        if len(closes) < period:
            return closes[-1] if closes else 0.0
        
        try:
            return float(np.mean(closes[-period:]))
        except:
            return 0.0
    
    def calculate_ema(self, closes: List[float], period: int) -> float:
        """Calculate Exponential Moving Average"""
        if len(closes) < period:
            return closes[-1] if closes else 0.0
        
        try:
            series = pd.Series(closes)
            ema = series.ewm(span=period, adjust=False).mean()
            return float(ema.iloc[-1]) if not pd.isna(ema.iloc[-1]) else 0.0
        except:
            return 0.0