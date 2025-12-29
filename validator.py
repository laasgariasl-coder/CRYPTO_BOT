"""
اعتبارسنجی داده‌های بازار
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

logger = logging.getLogger(__name__)

class DataValidator:
    """اعتبارسنجی کیفیت داده‌های بازار"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.validation_config = config.get('validation', {})
        logger.info("DataValidator initialized")
    
    def validate_ohlcv_data(self, df: pd.DataFrame, symbol: str = None, 
                           exchange: str = None) -> Dict[str, Any]:
        """
        اعتبارسنجی جامع داده‌های OHLCV
        
        پارامترها:
            df: DataFrame حاوی داده‌های OHLCV
            symbol: نماد معاملاتی (اختیاری)
            exchange: صرافی (اختیاری)
        
        بازگشت:
            دیکشنری حاوی نتایج اعتبارسنجی
        """
        if df.empty:
            return {
                'valid': False,
                'score': 0,
                'issues': ['Empty dataframe'],
                'summary': 'No data available'
            }
        
        validation_results = {
            'valid': True,
            'score': 100,
            'issues': [],
            'warnings': [],
            'summary': '',
            'statistics': {},
            'timestamp': datetime.now()
        }
        
        # اعتبارسنجی ساختاری
        structural_results = self._validate_structure(df)
        validation_results.update(structural_results)
        
        # اعتبارسنجی مقادیر
        value_results = self._validate_values(df)
        validation_results['issues'].extend(value_results.get('issues', []))
        validation_results['warnings'].extend(value_results.get('warnings', []))
        
        # اعتبارسنجی زمانی
        time_results = self._validate_timestamps(df)
        validation_results['issues'].extend(time_results.get('issues', []))
        validation_results['warnings'].extend(time_results.get('warnings', []))
        
        # اعتبارسنجی منطقی
        logic_results = self._validate_logic(df)
        validation_results['issues'].extend(logic_results.get('issues', []))
        validation_results['warnings'].extend(logic_results.get('warnings', []))
        
        # محاسبه آمار
        stats_results = self._calculate_statistics(df)
        validation_results['statistics'] = stats_results
        
        # محاسبه نمره کیفیت
        quality_score = self._calculate_quality_score(validation_results)
        validation_results['score'] = quality_score
        validation_results['valid'] = quality_score >= 70  # حداقل 70% برای معتبر بودن
        
        # خلاصه نتایج
        validation_results['summary'] = self._generate_summary(validation_results)
        
        # لاگ کردن نتایج
        if validation_results['valid']:
            logger.info(f"Data validation passed for {symbol or 'unknown'}: Score {quality_score:.1f}")
        else:
            logger.warning(f"Data validation failed for {symbol or 'unknown'}: Score {quality_score:.1f}")
            logger.warning(f"Issues: {validation_results['issues']}")
        
        return validation_results
    
    def _validate_structure(self, df: pd.DataFrame) -> Dict[str, Any]:
        """اعتبارسنجی ساختار DataFrame"""
        results = {'structure_issues': [], 'structure_warnings': []}
        
        # بررسی ستون‌های الزامی
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            results['structure_issues'].append(f"Missing required columns: {missing_columns}")
        
        # بررسی تایپ ستون‌ها
        numeric_columns = ['open', 'high', 'low', 'close', 'volume']
        for col in numeric_columns:
            if col in df.columns:
                if not pd.api.types.is_numeric_dtype(df[col]):
                    results['structure_issues'].append(f"Column '{col}' is not numeric")
        
        # بررسی ایندکس
        if not isinstance(df.index, pd.DatetimeIndex):
            results['structure_warnings'].append("Index is not DatetimeIndex")
        
        return results
    
    def _validate_values(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        """اعتبارسنجی مقادیر داده"""
        results = {'issues': [], 'warnings': []}
        
        # بررسی مقادیر NaN/Null
        nan_counts = df.isna().sum()
        total_cells = df.size
        
        if nan_counts.sum() > 0:
            nan_percentage = (nan_counts.sum() / total_cells) * 100
            if nan_percentage > 5:
                results['issues'].append(f"High percentage of NaN values: {nan_percentage:.1f}%")
            else:
                results['warnings'].append(f"Some NaN values found: {nan_counts.sum()} cells")
        
        # بررسی مقادیر صفر یا منفی
        for price_col in ['open', 'high', 'low', 'close']:
            if price_col in df.columns:
                zero_or_negative = (df[price_col] <= 0).sum()
                if zero_or_negative > 0:
                    results['issues'].append(f"Zero or negative values in {price_col}: {zero_or_negative}")
        
        # بررسی حجم صفر
        if 'volume' in df.columns:
            zero_volume = (df['volume'] == 0).sum()
            if zero_volume > len(df) * 0.1:  # بیش از 10% حجم صفر
                results['issues'].append(f"High number of zero volume bars: {zero_volume}")
            elif zero_volume > 0:
                results['warnings'].append(f"Some zero volume bars: {zero_volume}")
        
        # بررسی outliers قیمت
        if all(col in df.columns for col in ['high', 'low', 'close']):
            price_change = df['close'].pct_change().abs()
            
            # تغییرات شدید قیمت
            extreme_changes = (price_change > 0.5).sum()  # تغییر بیش از 50%
            if extreme_changes > 0:
                results['warnings'].append(f"Extreme price changes detected: {extreme_changes} bars > 50%")
            
            # High < Low
            invalid_hl = (df['high'] < df['low']).sum()
            if invalid_hl > 0:
                results['issues'].append(f"High < Low in {invalid_hl} bars")
            
            # قیمت خارج از محدوده High-Low
            invalid_oc = ((df['open'] < df['low']) | (df['open'] > df['high']) | 
                         (df['close'] < df['low']) | (df['close'] > df['high'])).sum()
            if invalid_oc > 0:
                results['issues'].append(f"Open/Close outside High-Low range in {invalid_oc} bars")
        
        return results
    
    def _validate_timestamps(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        """اعتبارسنجی تایم‌استمپ‌ها"""
        results = {'issues': [], 'warnings': []}
        
        if len(df) < 2:
            return results
        
        # بررسی توالی زمانی
        time_diff = df.index.to_series().diff().dt.total_seconds()
        
        # گپ‌های زمانی غیرعادی
        median_gap = time_diff.median()
        
        # گپ‌های بزرگ (بیش از 10 برابر میانه)
        large_gaps = ((time_diff > median_gap * 10) & (time_diff > 60)).sum()
        if large_gaps > 0:
            results['warnings'].append(f"Large time gaps detected: {large_gaps}")
        
        # گپ‌های منفی (تایم‌استمپ معکوس)
        negative_gaps = (time_diff < 0).sum()
        if negative_gaps > 0:
            results['issues'].append(f"Negative time gaps (reverse timestamps): {negative_gaps}")
        
        # تایم‌استمپ‌های تکراری
        duplicate_timestamps = df.index.duplicated().sum()
        if duplicate_timestamps > 0:
            results['issues'].append(f"Duplicate timestamps: {duplicate_timestamps}")
        
        # بررسی محدوده زمانی
        time_range = df.index.max() - df.index.min()
        if time_range < timedelta(hours=1):
            results['warnings'].append(f"Short time range: {time_range}")
        
        return results
    
    def _validate_logic(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        """اعتبارسنجی منطق داده"""
        results = {'issues': [], 'warnings': []}
        
        if len(df) < 3:
            return results
        
        # بررسی تغییرات قیمت غیرعادی
        if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            # اسپایک‌های قیمت (spikes)
            for i in range(1, len(df) - 1):
                prev_close = df['close'].iloc[i-1]
                current_high = df['high'].iloc[i]
                current_low = df['low'].iloc[i]
                next_close = df['close'].iloc[i+1]
                
                # اسپایک بالا
                if (current_high > prev_close * 1.5 and 
                    current_high > next_close * 1.5 and
                    abs(df['close'].iloc[i] - prev_close) < prev_close * 0.1):
                    results['warnings'].append(f"Price spike detected at index {df.index[i]}")
                
                # اسپایک پایین
                if (current_low < prev_close * 0.5 and 
                    current_low < next_close * 0.5 and
                    abs(df['close'].iloc[i] - prev_close) < prev_close * 0.1):
                    results['warnings'].append(f"Price drop spike detected at index {df.index[i]}")
        
        # بررسی حجم غیرعادی
        if 'volume' in df.columns:
            volume_mean = df['volume'].mean()
            volume_std = df['volume'].std()
            
            # حجم‌های outlier
            volume_outliers = (df['volume'] > volume_mean + 3 * volume_std).sum()
            if volume_outliers > 0:
                results['warnings'].append(f"Volume outliers detected: {volume_outliers}")
            
            # تغییرات شدید حجم
            volume_change = df['volume'].pct_change().abs()
            extreme_volume_changes = (volume_change > 10).sum()  # تغییر بیش از 1000%
            if extreme_volume_changes > 0:
                results['warnings'].append(f"Extreme volume changes: {extreme_volume_changes}")
        
        # بررسی رابطه حجم و تغییر قیمت
        if all(col in df.columns for col in ['volume', 'close']):
            price_change = df['close'].pct_change().abs()
            volume_norm = df['volume'] / df['volume'].rolling(20).mean()
            
            # تغییرات قیمت بزرگ با حجم کم
            low_volume_big_move = ((price_change > 0.1) & (volume_norm < 0.5)).sum()
            if low_volume_big_move > 0:
                results['warnings'].append(f"Big price moves with low volume: {low_volume_big_move}")
        
        return results
    
    def _calculate_statistics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """محاسبه آمار داده"""
        stats = {}
        
        # آمار عمومی
        stats['rows'] = len(df)
        stats['columns'] = len(df.columns)
        stats['date_range'] = {
            'start': df.index.min().isoformat() if not df.empty else None,
            'end': df.index.max().isoformat() if not df.empty else None,
            'duration_days': (df.index.max() - df.index.min()).days if len(df) > 1 else 0
        }
        
        # آمار قیمت
        if 'close' in df.columns:
            stats['price'] = {
                'current': float(df['close'].iloc[-1]) if not df.empty else 0,
                'min': float(df['close'].min()),
                'max': float(df['close'].max()),
                'mean': float(df['close'].mean()),
                'std': float(df['close'].std()),
                'last_change': float(df['close'].pct_change().iloc[-1]) if len(df) > 1 else 0
            }
        
        # آمار حجم
        if 'volume' in df.columns:
            stats['volume'] = {
                'current': float(df['volume'].iloc[-1]) if not df.empty else 0,
                'min': float(df['volume'].min()),
                'max': float(df['volume'].max()),
                'mean': float(df['volume'].mean()),
                'total': float(df['volume'].sum())
            }
        
        # آمار کیفیت
        stats['quality'] = {
            'nan_percentage': (df.isna().sum().sum() / df.size * 100) if df.size > 0 else 0,
            'zero_volume_percentage': ((df['volume'] == 0).sum() / len(df) * 100) if 'volume' in df.columns and len(df) > 0 else 0,
            'price_range_percentage': ((df['close'].max() - df['close'].min()) / df['close'].min() * 100) if 'close' in df.columns and len(df) > 0 else 0
        }
        
        return stats
    
    def _calculate_quality_score(self, validation_results: Dict) -> float:
        """محاسبه نمره کیفیت داده"""
        base_score = 100
        
        # کسر برای issues
        for issue in validation_results.get('issues', []):
            if 'Missing required columns' in issue:
                base_score -= 30
            elif 'Zero or negative values' in issue:
                base_score -= 20
            elif 'High < Low' in issue or 'outside High-Low range' in issue:
                base_score -= 25
            elif 'Negative time gaps' in issue or 'Duplicate timestamps' in issue:
                base_score -= 15
            else:
                base_score -= 10
        
        # کسر برای warnings
        for warning in validation_results.get('warnings', []):
            if 'Large time gaps' in warning:
                base_score -= 5
            elif 'Extreme price changes' in warning or 'Price spike' in warning:
                base_score -= 8
            elif 'Volume outliers' in warning:
                base_score -= 3
            else:
                base_score -= 2
        
        # پاداش برای داده‌های تمیز
        stats = validation_results.get('statistics', {})
        if stats:
            if stats.get('quality', {}).get('nan_percentage', 100) < 1:
                base_score += 5
            if stats.get('quality', {}).get('zero_volume_percentage', 100) < 5:
                base_score += 5
            if stats.get('rows', 0) > 100:
                base_score += 5
        
        return max(0, min(100, base_score))
    
    def _generate_summary(self, validation_results: Dict) -> str:
        """تولید خلاصه نتایج اعتبارسنجی"""
        score = validation_results['score']
        issues_count = len(validation_results.get('issues', []))
        warnings_count = len(validation_results.get('warnings', []))
        
        if score >= 90:
            status = "Excellent"
        elif score >= 80:
            status = "Good"
        elif score >= 70:
            status = "Fair"
        elif score >= 50:
            status = "Poor"
        else:
            status = "Bad"
        
        summary = f"Data Quality: {status} ({score:.1f}/100)"
        if issues_count > 0 or warnings_count > 0:
            summary += f" - Issues: {issues_count}, Warnings: {warnings_count}"
        
        return summary
    
    def clean_data(self, df: pd.DataFrame, validation_results: Dict = None) -> pd.DataFrame:
        """پاکسازی داده‌ها بر اساس نتایج اعتبارسنجی"""
        if df.empty:
            return df
        
        df_clean = df.copy()
        
        # اگر نتایج اعتبارسنجی موجود نباشد، اعتبارسنجی کن
        if validation_results is None:
            validation_results = self.validate_ohlcv_data(df_clean)
        
        # حذف ردیف‌های با مقادیر NaN در ستون‌های ضروری
        required_cols = ['open', 'high', 'low', 'close']
        existing_cols = [col for col in required_cols if col in df_clean.columns]
        
        if existing_cols:
            df_clean = df_clean.dropna(subset=existing_cols)
        
        # اصلاح High < Low
        if all(col in df_clean.columns for col in ['high', 'low']):
            invalid_mask = df_clean['high'] < df_clean['low']
            if invalid_mask.any():
                # تعویض High و Low
                df_clean.loc[invalid_mask, ['high', 'low']] = df_clean.loc[invalid_mask, ['low', 'high']].values
        
        # اصلاح قیمت‌های خارج از محدوده
        if all(col in df_clean.columns for col in ['open', 'high', 'low', 'close']):
            # Open خارج از محدوده
            open_invalid = (df_clean['open'] < df_clean['low']) | (df_clean['open'] > df_clean['high'])
            if open_invalid.any():
                df_clean.loc[open_invalid, 'open'] = (df_clean.loc[open_invalid, 'high'] + df_clean.loc[open_invalid, 'low']) / 2
            
            # Close خارج از محدوده
            close_invalid = (df_clean['close'] < df_clean['low']) | (df_clean['close'] > df_clean['high'])
            if close_invalid.any():
                df_clean.loc[close_invalid, 'close'] = (df_clean.loc[close_invalid, 'high'] + df_clean.loc[close_invalid, 'low']) / 2
        
        # پر کردن حجم صفر
        if 'volume' in df_clean.columns:
            zero_volume = df_clean['volume'] == 0
            if zero_volume.any():
                # جایگزینی با میانگین متحرک
                avg_volume = df_clean['volume'].rolling(20, min_periods=1).mean()
                df_clean.loc[zero_volume, 'volume'] = avg_volume[zero_volume]
        
        # حذف outliers قیمت شدید
        if 'close' in df_clean.columns and len(df_clean) > 10:
            returns = df_clean['close'].pct_change().abs()
            extreme_returns = returns > 0.5  # تغییر بیش از 50%
            
            if extreme_returns.any():
                # حذف outliers
                df_clean = df_clean[~extreme_returns]
        
        # مرتب‌سازی بر اساس ایندکس
        df_clean = df_clean.sort_index()
        
        # حذف تایم‌استمپ‌های تکراری
        df_clean = df_clean[~df_clean.index.duplicated(keep='first')]
        
        logger.info(f"Data cleaning completed. Original: {len(df)} rows, Cleaned: {len(df_clean)} rows")
        
        return df_clean
    
    def compare_data_sources(self, data_sources: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """مقایسه داده‌های دریافتی از منابع مختلف"""
        results = {
            'sources': list(data_sources.keys()),
            'comparison': {},
            'consensus_score': 0,
            'recommended_source': None
        }
        
        if not data_sources:
            return results
        
        source_scores = {}
        
        for source_name, df in data_sources.items():
            if df.empty:
                source_scores[source_name] = 0
                continue
            
            # اعتبارسنجی داده‌های این منبع
            validation = self.validate_ohlcv_data(df, symbol=f"Source: {source_name}")
            source_scores[source_name] = validation['score']
            
            # ذخیره نتایج
            results['comparison'][source_name] = {
                'score': validation['score'],
                'rows': len(df),
                'date_range': {
                    'start': df.index.min().isoformat() if not df.empty else None,
                    'end': df.index.max().isoformat() if not df.empty else None
                },
                'price_range': {
                    'min': float(df['close'].min()) if 'close' in df.columns else None,
                    'max': float(df['close'].max()) if 'close' in df.columns else None
                }
            }
        
        # انتخاب بهترین منبع
        if source_scores:
            best_source = max(source_scores.items(), key=lambda x: x[1])
            results['recommended_source'] = best_source[0]
            results['consensus_score'] = best_source[1]
            
            logger.info(f"Recommended data source: {best_source[0]} (Score: {best_source[1]:.1f})")
        
        return results
    
    def detect_anomalies(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """شناسایی ناهنجاری‌های موجود در داده"""
        anomalies = []
        
        if len(df) < 10:
            return anomalies
        
        # ناهنجاری‌های قیمت
        if 'close' in df.columns:
            returns = df['close'].pct_change()
            
            # تغییرات شدید قیمت
            threshold = returns.abs().std() * 3
            extreme_moves = returns.abs() > threshold
            
            for idx in df.index[extreme_moves]:
                anomalies.append({
                    'timestamp': idx,
                    'type': 'extreme_price_move',
                    'severity': 'high',
                    'description': f"Extreme price move: {returns[idx]:.2%}",
                    'value': float(returns[idx])
                })
        
        # ناهنجاری‌های حجم
        if 'volume' in df.columns:
            volume_mean = df['volume'].mean()
            volume_std = df['volume'].std()
            
            # حجم‌های outlier
            volume_outliers = df['volume'] > volume_mean + 3 * volume_std
            
            for idx in df.index[volume_outliers]:
                volume_ratio = df.loc[idx, 'volume'] / volume_mean
                anomalies.append({
                    'timestamp': idx,
                    'type': 'volume_outlier',
                    'severity': 'medium',
                    'description': f"Volume outlier: {volume_ratio:.1f}x average",
                    'value': float(df.loc[idx, 'volume'])
                })
        
        # ناهنجاری‌های زمانی
        if len(df) > 2:
            time_gaps = df.index.to_series().diff().dt.total_seconds()
            avg_gap = time_gaps.mean()
            
            # گپ‌های زمانی غیرعادی
            abnormal_gaps = time_gaps > avg_gap * 5
            
            for idx in df.index[abnormal_gaps]:
                gap_hours = time_gaps[idx] / 3600
                anomalies.append({
                    'timestamp': idx,
                    'type': 'time_gap',
                    'severity': 'low',
                    'description': f"Abnormal time gap: {gap_hours:.1f} hours",
                    'value': float(time_gaps[idx])
                })
        
        return anomalies
    
    def generate_quality_report(self, df: pd.DataFrame, symbol: str = None) -> Dict[str, Any]:
        """تولید گزارش کامل کیفیت داده"""
        # اعتبارسنجی
        validation = self.validate_ohlcv_data(df, symbol)
        
        # شناسایی ناهنجاری‌ها
        anomalies = self.detect_anomalies(df)
        
        # محاسبه آمار پیشرفته
        advanced_stats = self._calculate_advanced_statistics(df)
        
        # جمع‌بندی
        report = {
            'symbol': symbol or 'Unknown',
            'timestamp': datetime.now().isoformat(),
            'validation': validation,
            'anomalies': anomalies,
            'statistics': advanced_stats,
            'recommendations': self._generate_recommendations(validation, anomalies)
        }
        
        return report
    
    def _calculate_advanced_statistics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """محاسبه آمار پیشرفته"""
        stats = {}
        
        if len(df) < 2:
            return stats
        
        # آمار بازدهی
        if 'close' in df.columns:
            returns = df['close'].pct_change().dropna()
            
            stats['returns'] = {
                'mean': float(returns.mean()),
                'std': float(returns.std()),
                'skewness': float(returns.skew()),
                'kurtosis': float(returns.kurtosis()),
                'sharpe_ratio': float(returns.mean() / returns.std() * np.sqrt(252)) if returns.std() > 0 else 0,
                'max_drawdown': self._calculate_max_drawdown(df['close'])
            }
        
        # آمار حجم
        if 'volume' in df.columns:
            volume_returns = df['volume'].pct_change().dropna()
            
            stats['volume'] = {
                'mean': float(df['volume'].mean()),
                'std': float(df['volume'].std()),
                'autocorrelation': float(df['volume'].autocorr()),
                'volume_price_correlation': float(df['volume'].corr(df['close'])) if 'close' in df.columns else 0
            }
        
        # آمار نوسان
        if 'high' in df.columns and 'low' in df.columns:
            daily_range = (df['high'] - df['low']) / df['close']
            stats['volatility'] = {
                'avg_daily_range': float(daily_range.mean()),
                'max_daily_range': float(daily_range.max()),
                'range_std': float(daily_range.std())
            }
        
        return stats
    
    def _calculate_max_drawdown(self, prices: pd.Series) -> float:
        """محاسبه حداکثر drawdown"""
        cumulative = prices / prices.iloc[0]
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return float(drawdown.min() * 100)  # به درصد
    
    def _generate_recommendations(self, validation: Dict, anomalies: List) -> List[str]:
        """تولید توصیه‌ها بر اساس نتایج"""
        recommendations = []
        
        # توصیه‌های بر اساس نمره اعتبارسنجی
        score = validation.get('score', 0)
        
        if score < 70:
            recommendations.append("Data quality is poor. Consider using different data source.")
        elif score < 80:
            recommendations.append("Data quality is fair. Some cleaning recommended.")
        
        # توصیه‌های بر اساس issues
        issues = validation.get('issues', [])
        if any('Missing required columns' in issue for issue in issues):
            recommendations.append("Add missing required columns or find complete data source.")
        
        if any('High < Low' in issue for issue in issues):
            recommendations.append("Fix invalid high-low pairs in data.")
        
        # توصیه‌های بر اساس anomalies
        if anomalies:
            high_severity = sum(1 for a in anomalies if a.get('severity') == 'high')
            if high_severity > 0:
                recommendations.append(f"Found {high_severity} high-severity anomalies. Investigate before using data.")
        
        return recommendations
