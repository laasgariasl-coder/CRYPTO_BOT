"""
تحلیل تکنیکال - نسخه اصلاح شده
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

class TechnicalAnalyzer:
    """تحلیل تکنیکال"""
    
    def __init__(self, config: Dict):
        self.config = config
        logger.info("TechnicalAnalyzer initialized")
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """محاسبه اندیکاتورهای اصلی"""
        if df.empty:
            return df
        
        df = df.copy()
        
        # میانگین‌های متحرک ساده
        ma_periods = self.config['analysis']['indicators'].get('moving_averages', [5, 10, 20, 50, 100, 200])
        for period in ma_periods:
            if period < len(df):
                df[f'SMA_{period}'] = df['close'].rolling(window=period).mean()
        
        # RSI
        df['RSI'] = self._calculate_rsi(df['close'])
        
        # MACD
        df['MACD'], df['MACD_signal'] = self._calculate_macd(df['close'])
        
        # باندهای بولینگر
        df['BB_upper'], df['BB_middle'], df['BB_lower'] = self._calculate_bollinger_bands(df['close'])
        
        # Stochastic
        df['STOCH_K'], df['STOCH_D'] = self._calculate_stochastic(df)
        
        # ATR
        df['ATR'] = self._calculate_atr(df)
        
        # ADX (ساده‌شده)
        if len(df) > 14:
            df['ADX'] = self._calculate_adx_simple(df)
        
        logger.info(f"Calculated {len([c for c in df.columns if c not in ['open', 'high', 'low', 'close', 'volume']])} indicators")
        
        return df
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """محاسبه RSI"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def _calculate_macd(self, prices: pd.Series) -> Tuple[pd.Series, pd.Series]:
        """محاسبه MACD"""
        ema_12 = prices.ewm(span=12, adjust=False).mean()
        ema_26 = prices.ewm(span=26, adjust=False).mean()
        
        macd = ema_12 - ema_26
        signal = macd.ewm(span=9, adjust=False).mean()
        
        return macd, signal
    
    def _calculate_bollinger_bands(self, prices: pd.Series, period: int = 20, std: float = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """محاسبه باندهای بولینگر"""
        sma = prices.rolling(window=period).mean()
        std_dev = prices.rolling(window=period).std()
        
        upper_band = sma + (std_dev * std)
        lower_band = sma - (std_dev * std)
        
        return upper_band, sma, lower_band
    
    def _calculate_stochastic(self, df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> Tuple[pd.Series, pd.Series]:
        """محاسبه Stochastic"""
        low_min = df['low'].rolling(window=k_period).min()
        high_max = df['high'].rolling(window=k_period).max()
        
        stoch_k = 100 * ((df['close'] - low_min) / (high_max - low_min))
        stoch_d = stoch_k.rolling(window=d_period).mean()
        
        return stoch_k, stoch_d
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """محاسبه Average True Range"""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()
        
        return atr
    
    def _calculate_adx_simple(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """محاسبه ADX ساده‌شده"""
        # روش ساده برای ADX
        up_move = df['high'].diff()
        down_move = -df['low'].diff()
        
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
        
        plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(window=period).mean() / self._calculate_atr(df, period)
        minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(window=period).mean() / self._calculate_atr(df, period)
        
        dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(window=period).mean()
        
        return adx
    
    def analyze_trend(self, df: pd.DataFrame) -> Dict:
        """تحلیل روند - این متد گم شده بود!"""
        if df.empty:
            return {'direction': 'neutral', 'strength': 0, 'score': 0}
        
        latest = df.iloc[-1]
        
        # تحلیل بر اساس میانگین‌های متحرک
        trend_score = 0
        ma_periods = [20, 50, 200]
        
        for period in ma_periods:
            col = f'SMA_{period}'
            if col in df.columns and len(df) > period:
                if latest['close'] > latest[col]:
                    trend_score += 1
                else:
                    trend_score -= 1
        
        # تحلیل ADX اگر موجود باشد
        if 'ADX' in df.columns:
            adx = latest['ADX']
            if adx > 25:
                trend_score += 1
            if adx > 40:
                trend_score += 1
        
        # تعیین جهت روند
        if trend_score >= 2:
            direction = 'bullish'
        elif trend_score <= -2:
            direction = 'bearish'
        else:
            direction = 'neutral'
        
        # محاسبه قدرت روند
        max_score = len(ma_periods) + 2  # 3 میانگین + 2 امتیاز ADX
        strength = abs(trend_score) / max_score if max_score > 0 else 0
        
        return {
            'direction': direction,
            'strength': min(strength, 1.0),
            'score': trend_score,
            'adx': latest.get('ADX', 0) if 'ADX' in df.columns else 0
        }
    
    def analyze_momentum(self, df: pd.DataFrame) -> Dict:
        """تحلیل مومنتوم"""
        if df.empty:
            return {'direction': 'neutral', 'strength': 0, 'score': 0}
        
        latest = df.iloc[-1]
        
        momentum_score = 0
        indicators = []
        
        # تحلیل RSI
        if 'RSI' in df.columns:
            rsi = latest['RSI']
            if pd.notna(rsi):
                if rsi < 30:
                    momentum_score += 1  # اشباع فروش - مومنتوم صعودی
                elif rsi > 70:
                    momentum_score -= 1  # اشباع خرید - مومنتوم نزولی
                indicators.append(f'RSI: {rsi:.1f}')
        
        # تحلیل MACD
        if 'MACD' in df.columns and 'MACD_signal' in df.columns:
            macd = latest['MACD']
            signal = latest['MACD_signal']
            
            if pd.notna(macd) and pd.notna(signal):
                if macd > signal:
                    momentum_score += 1
                else:
                    momentum_score -= 1
                indicators.append(f'MACD: {macd:.4f}')
        
        # تحلیل Stochastic
        if 'STOCH_K' in df.columns and 'STOCH_D' in df.columns:
            stoch_k = latest['STOCH_K']
            stoch_d = latest['STOCH_D']
            
            if pd.notna(stoch_k) and pd.notna(stoch_d):
                if stoch_k > 80 and stoch_d > 80:
                    momentum_score -= 1  # اشباع خرید
                elif stoch_k < 20 and stoch_d < 20:
                    momentum_score += 1  # اشباع فروش
                indicators.append(f'Stoch: K={stoch_k:.1f}, D={stoch_d:.1f}')
        
        # تعیین جهت مومنتوم
        if momentum_score > 0:
            direction = 'bullish'
        elif momentum_score < 0:
            direction = 'bearish'
        else:
            direction = 'neutral'
        
        # محاسبه قدرت مومنتوم
        max_score = 3  # RSI + MACD + Stochastic
        strength = abs(momentum_score) / max_score if max_score > 0 else 0
        
        return {
            'direction': direction,
            'strength': min(strength, 1.0),
            'score': momentum_score,
            'indicators': indicators
        }
    
    def calculate_support_resistance(self, df: pd.DataFrame, window: int = 20) -> Dict:
        """محاسبه سطوح حمایت و مقاومت"""
        if len(df) < window:
            return {'support': [], 'resistance': []}
        
        levels = {
            'support': [],
            'resistance': [],
            'pivot_points': {}
        }
        
        # پیدا کردن سقف‌ها و کف‌های محلی
        highs = df['high'].rolling(window=window, center=True).max()
        lows = df['low'].rolling(window=window, center=True).min()
        
        resistance_levels = []
        support_levels = []
        
        for i in range(window, len(df) - window):
            if df['high'].iloc[i] == highs.iloc[i]:
                resistance_levels.append(df['high'].iloc[i])
            
            if df['low'].iloc[i] == lows.iloc[i]:
                support_levels.append(df['low'].iloc[i])
        
        # خوشه‌بندی سطوح نزدیک به هم
        levels['resistance'] = self._cluster_levels(resistance_levels, threshold=0.005)
        levels['support'] = self._cluster_levels(support_levels, threshold=0.005)
        
        return levels
    
    def _cluster_levels(self, levels: List[float], threshold: float = 0.005) -> List[float]:
        """خوشه‌بندی سطوح نزدیک به هم"""
        if not levels:
            return []
        
        levels.sort()
        clusters = []
        current_cluster = [levels[0]]
        
        for level in levels[1:]:
            if abs(level - current_cluster[-1]) / current_cluster[-1] < threshold:
                current_cluster.append(level)
            else:
                clusters.append(np.mean(current_cluster))
                current_cluster = [level]
        
        if current_cluster:
            clusters.append(np.mean(current_cluster))
        
        return clusters