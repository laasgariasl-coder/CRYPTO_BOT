"""
مدیریت ریسک - نسخه کامل
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
import logging
from scipy import stats
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class RiskManager:
    """مدیریت ریسک پیشرفته"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.risk_config = config['risk']
        self.position_history = []
        self.trade_history = []
        logger.info("RiskManager initialized")
    
    def calculate_position_size(self, capital: float, entry_price: float, 
                               stop_loss: float, confidence: float = 0.5,
                               symbol: str = None) -> Dict:
        """محاسبه سایز پوزیشن با روش‌های مختلف"""
        
        # محاسبه ریسک مطلق
        risk_amount = capital * self.risk_config['max_portfolio_risk']
        
        # محاسبه فاصله استاپ لاس
        stop_distance_pct = abs(entry_price - stop_loss) / entry_price
        
        if stop_distance_pct == 0:
            logger.warning("Stop loss distance is zero")
            stop_distance_pct = 0.01  # حداقل 1%
        
        # روش Fixed Fractional
        position_size_fixed = risk_amount / (entry_price * stop_distance_pct)
        
        # روش Kelly Criterion (ساده‌شده)
        win_probability = confidence
        win_loss_ratio = self.risk_config.get('min_risk_reward', 1.5)
        
        kelly_fraction = win_probability - ((1 - win_probability) / win_loss_ratio)
        kelly_fraction = max(0, kelly_fraction) * self.risk_config.get('kelly_fraction', 0.5)
        
        position_size_kelly = capital * kelly_fraction / entry_price
        
        # محدودیت‌ها
        max_position = capital * self.risk_config['position_sizing']['max_position_size']
        min_position = capital * self.risk_config['position_sizing']['min_position_size']
        
        position_size = min(position_size_fixed, position_size_kelly)
        position_value = position_size * entry_price
        
        # اعمال محدودیت‌ها
        if position_value > max_position:
            position_size = max_position / entry_price
            logger.warning(f"Position size capped at max: {max_position:.2f}")
        
        if position_value < min_position:
            position_size = 0
            logger.warning("Position size below minimum threshold")
        
        # محاسبه نسبت ریسک به بازده
        take_profit = entry_price + (entry_price - stop_loss) * win_loss_ratio
        risk_reward_ratio = abs(take_profit - entry_price) / abs(entry_price - stop_loss)
        
        # ریسک پورتفولیو
        portfolio_risk = (abs(entry_price - stop_loss) * position_size) / capital * 100
        
        return {
            'position_size': position_size,
            'position_value': position_value,
            'entry_price': entry_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'risk_amount': abs(entry_price - stop_loss) * position_size,
            'risk_percent': portfolio_risk,
            'risk_reward_ratio': risk_reward_ratio,
            'stop_distance_pct': stop_distance_pct * 100,
            'max_position_size': max_position,
            'kelly_fraction': kelly_fraction,
            'method': 'fixed_fractional' if position_size_fixed <= position_size_kelly else 'kelly'
        }
    
    def calculate_var(self, returns: pd.Series, confidence_level: float = 0.95) -> Dict:
        """محاسبه Value at Risk"""
        if len(returns) < 30:
            return {'var': 0, 'cvar': 0, 'confidence': confidence_level}
        
        # روش تاریخی
        var_historical = np.percentile(returns, (1 - confidence_level) * 100)
        
        # روش پارامتری (فرض نرمال)
        mean = returns.mean()
        std = returns.std()
        var_parametric = stats.norm.ppf(1 - confidence_level, mean, std)
        
        # Conditional VaR (Expected Shortfall)
        cvar = returns[returns <= var_historical].mean()
        
        return {
            'var_historical': abs(var_historical),
            'var_parametric': abs(var_parametric),
            'cvar': abs(cvar) if not np.isnan(cvar) else 0,
            'confidence_level': confidence_level,
            'mean_return': mean,
            'volatility': std
        }
    
    def calculate_correlation_matrix(self, price_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """محاسبه ماتریس همبستگی"""
        symbols = list(price_data.keys())
        returns = {}
        
        for symbol in symbols:
            if 'data' in price_data[symbol]:
                df = price_data[symbol]['data']
                if not df.empty and 'close' in df.columns:
                    returns[symbol] = df['close'].pct_change().dropna()
        
        if not returns:
            return pd.DataFrame()
        
        # ایجاد DataFrame از بازدهی‌ها
        returns_df = pd.DataFrame(returns)
        
        # محاسبه ماتریس همبستگی
        corr_matrix = returns_df.corr()
        
        return corr_matrix
    
    def check_portfolio_concentration(self, positions: List[Dict]) -> Dict:
        """بررسی تمرکز پورتفولیو"""
        if not positions:
            return {'concentration_score': 0, 'issues': [], 'diversification_score': 100}
        
        total_value = sum(pos.get('value', 0) for pos in positions)
        
        if total_value == 0:
            return {'concentration_score': 0, 'issues': [], 'diversification_score': 100}
        
        issues = []
        
        # بررسی تمرکز روی یک نماد
        max_position = max(positions, key=lambda x: x.get('value', 0))
        max_position_pct = (max_position['value'] / total_value) * 100
        
        if max_position_pct > 30:  # بیش از 30% در یک نماد
            issues.append(f"High concentration in {max_position.get('symbol')}: {max_position_pct:.1f}%")
        
        # بررسی تعداد نمادها
        num_symbols = len(set(pos.get('symbol') for pos in positions))
        if num_symbols < 3:
            issues.append(f"Low diversification: only {num_symbols} symbols")
        
        # محاسبه امتیاز تمرکز
        concentration_score = max_position_pct / 100
        
        # امتیاز تنوع
        max_diversification_score = 100
        diversification_deduction = (max_position_pct - 20) * 2 if max_position_pct > 20 else 0
        diversification_deduction += max(0, (3 - num_symbols) * 10)
        
        diversification_score = max(0, max_diversification_score - diversification_deduction)
        
        return {
            'concentration_score': concentration_score,
            'diversification_score': diversification_score,
            'issues': issues,
            'max_position_pct': max_position_pct,
            'num_symbols': num_symbols,
            'total_value': total_value
        }
    
    def calculate_drawdown(self, equity_curve: pd.Series) -> Dict:
        """محاسبه Drawdown"""
        if len(equity_curve) < 2:
            return {'current_drawdown': 0, 'max_drawdown': 0, 'recovery_required': 0}
        
        # محاسبه drawdown
        rolling_max = equity_curve.expanding().max()
        drawdown = (equity_curve - rolling_max) / rolling_max * 100
        
        current_drawdown = drawdown.iloc[-1]
        max_drawdown = drawdown.min()
        
        # محاسبه درصد لازم برای بازگشت
        if current_drawdown < 0:
            recovery_required = abs(current_drawdown) / (100 + current_drawdown) * 100
        else:
            recovery_required = 0
        
        return {
            'current_drawdown': current_drawdown,
            'max_drawdown': max_drawdown,
            'recovery_required': recovery_required,
            'drawdown_series': drawdown,
            'underwater_days': (drawdown < 0).sum() if isinstance(drawdown, pd.Series) else 0
        }
    
    def calculate_sharpe_ratio(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """محاسبه Sharpe Ratio"""
        if len(returns) < 2 or returns.std() == 0:
            return 0
        
        annualized_return = returns.mean() * 252  # فرض 252 روز معاملاتی
        annualized_vol = returns.std() * np.sqrt(252)
        
        if annualized_vol == 0:
            return 0
        
        sharpe = (annualized_return - risk_free_rate) / annualized_vol
        return sharpe
    
    def calculate_sortino_ratio(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """محاسبه Sortino Ratio"""
        if len(returns) < 2:
            return 0
        
        # فقط انحراف معیار منفی
        negative_returns = returns[returns < 0]
        
        if len(negative_returns) == 0:
            return float('inf')
        
        downside_dev = negative_returns.std()
        
        if downside_dev == 0:
            return 0
        
        annualized_return = returns.mean() * 252
        sortino = (annualized_return - risk_free_rate) / (downside_dev * np.sqrt(252))
        
        return sortino
    
    def check_risk_limits(self, positions: List[Dict], new_position: Dict = None) -> Dict:
        """بررسی محدودیت‌های ریسک"""
        violations = []
        warnings = []
        
        # جمع‌آوری تمام پوزیشن‌ها
        all_positions = positions.copy()
        if new_position:
            all_positions.append(new_position)
        
        # محاسبه مجموع ارزش
        total_value = sum(pos.get('value', 0) for pos in all_positions)
        
        if total_value == 0:
            return {'passed': True, 'violations': [], 'warnings': []}
        
        # بررسی محدودیت تعداد پوزیشن‌های همزمان
        if len(all_positions) > self.risk_config['limits']['max_concurrent_trades']:
            violations.append(f"Exceeded max concurrent trades: {len(all_positions)} > {self.risk_config['limits']['max_concurrent_trades']}")
        
        # بررسی اهرم
        total_leverage = sum(pos.get('leverage', 1) for pos in all_positions) / len(all_positions)
        if total_leverage > self.risk_config['limits']['max_leverage']:
            violations.append(f"Exceeded max leverage: {total_leverage:.2f} > {self.risk_config['limits']['max_leverage']}")
        
        # بررسی drawdown روزانه
        daily_pnl = sum(pos.get('daily_pnl', 0) for pos in all_positions)
        if daily_pnl < -total_value * self.risk_config['limits']['max_daily_loss']:
            violations.append(f"Exceeded max daily loss: ${-daily_pnl:.2f}")
        
        # بررسی ریسک پورتفولیو
        total_risk = sum(pos.get('risk_amount', 0) for pos in all_positions)
        portfolio_risk_pct = (total_risk / total_value) * 100
        
        if portfolio_risk_pct > self.risk_config['max_portfolio_risk'] * 100:
            warnings.append(f"High portfolio risk: {portfolio_risk_pct:.2f}%")
        
        return {
            'passed': len(violations) == 0,
            'violations': violations,
            'warnings': warnings,
            'metrics': {
                'total_positions': len(all_positions),
                'total_value': total_value,
                'total_risk': total_risk,
                'portfolio_risk_pct': portfolio_risk_pct,
                'avg_leverage': total_leverage,
                'daily_pnl': daily_pnl
            }
        }
    
    def generate_risk_report(self, positions: List[Dict], equity_history: pd.Series) -> Dict:
        """تولید گزارش ریسک"""
        # محاسبه معیارهای مختلف
        returns = equity_history.pct_change().dropna()
        
        var_results = self.calculate_var(returns)
        drawdown_results = self.calculate_drawdown(equity_history)
        concentration_results = self.check_portfolio_concentration(positions)
        
        sharpe = self.calculate_sharpe_ratio(returns)
        sortino = self.calculate_sortino_ratio(returns)
        
        # محاسبه امتیاز ریسک کلی (0-100، هرچه کمتر بهتر)
        risk_score = 0
        
        # جریمه برای drawdown بالا
        risk_score += min(30, abs(drawdown_results['max_drawdown']) * 3)
        
        # جریمه برای تمرکز بالا
        risk_score += (1 - concentration_results['diversification_score'] / 100) * 20
        
        # جریمه برای VaR بالا
        risk_score += min(20, var_results['var_historical'] * 100)
        
        # جریمه برای شارپ پایین
        if sharpe < 1:
            risk_score += (1 - sharpe) * 10
        
        risk_score = min(100, risk_score)
        
        return {
            'risk_score': risk_score,
            'risk_level': 'LOW' if risk_score < 30 else 'MEDIUM' if risk_score < 70 else 'HIGH',
            'sharpe_ratio': sharpe,
            'sortino_ratio': sortino,
            'max_drawdown': drawdown_results['max_drawdown'],
            'current_drawdown': drawdown_results['current_drawdown'],
            'value_at_risk': var_results['var_historical'],
            'conditional_var': var_results['cvar'],
            'concentration': concentration_results,
            'portfolio_stats': {
                'total_positions': len(positions),
                'total_value': concentration_results.get('total_value', 0),
                'diversification_score': concentration_results.get('diversification_score', 0)
            },
            'timestamp': datetime.now()
        }
    
    def log_trade(self, trade_data: Dict):
        """لاگ کردن معامله برای تحلیل ریسک"""
        self.trade_history.append({
            **trade_data,
            'timestamp': datetime.now()
        })
        
        # محدود کردن تاریخچه به 1000 معامله آخر
        if len(self.trade_history) > 1000:
            self.trade_history = self.trade_history[-1000:]
    
    def log_position(self, position_data: Dict):
        """لاگ کردن پوزیشن"""
        self.position_history.append({
            **position_data,
            'timestamp': datetime.now()
        })
        
        # محدود کردن تاریخچه
        if len(self.position_history) > 100:
            self.position_history = self.position_history[-100:]
