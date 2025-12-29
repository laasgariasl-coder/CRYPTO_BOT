"""
مدیریت پایگاه داده
"""

import sqlite3
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
import pandas as pd
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class DatabaseManager:
    """مدیریت پایگاه داده SQLite"""
    
    def __init__(self, config: Dict):
        self.config = config
        db_path = Path(config['database']['path'])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_database()
        logger.info(f"Database initialized at {db_path}")
    
    def _init_database(self):
        """مقداردهی اولیه جداول"""
        cursor = self.conn.cursor()
        
        # جدول معاملات
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_id TEXT UNIQUE,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                price REAL NOT NULL,
                size REAL NOT NULL,
                value REAL NOT NULL,
                timestamp DATETIME NOT NULL,
                exchange TEXT,
                strategy TEXT,
                pnl REAL DEFAULT 0,
                pnl_percent REAL DEFAULT 0,
                status TEXT DEFAULT 'closed',
                metadata TEXT
            )
        ''')
        
        # جدول سیگنال‌ها
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                signal_id TEXT UNIQUE,
                symbol TEXT NOT NULL,
                signal_type TEXT NOT NULL,
                price REAL NOT NULL,
                target_price REAL,
                stop_price REAL,
                confidence REAL,
                strategy TEXT,
                strength TEXT,
                timestamp DATETIME NOT NULL,
                triggered INTEGER DEFAULT 0,
                metadata TEXT
            )
        ''')
        
        # جدول پورتفولیو
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS portfolio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                amount REAL NOT NULL,
                avg_price REAL NOT NULL,
                current_price REAL,
                value REAL,
                pnl REAL DEFAULT 0,
                pnl_percent REAL DEFAULT 0,
                timestamp DATETIME NOT NULL,
                metadata TEXT,
                UNIQUE(symbol)
            )
        ''')
        
        # جدول داده‌های بازار
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS market_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                timestamp DATETIME NOT NULL,
                open REAL,
                high REAL,
                low REAL,
                close REAL,
                volume REAL,
                exchange TEXT,
                UNIQUE(symbol, timeframe, timestamp)
            )
        ''')
        
        # جدول لاگ‌های عملکرد
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS performance_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric_name TEXT NOT NULL,
                metric_value REAL,
                timestamp DATETIME NOT NULL,
                metadata TEXT
            )
        ''')
        
        # ایجاد ایندکس‌ها
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_signals_timestamp ON signals(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timestamp ON market_data(symbol, timestamp)')
        
        self.conn.commit()
    
    def save_trade(self, trade_data: Dict[str, Any]):
        """ذخیره معامله"""
        try:
            cursor = self.conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO trades 
                (trade_id, symbol, side, price, size, value, timestamp, exchange, strategy, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_data.get('trade_id'),
                trade_data.get('symbol'),
                trade_data.get('side'),
                trade_data.get('price'),
                trade_data.get('size'),
                trade_data.get('value'),
                trade_data.get('timestamp'),
                trade_data.get('exchange'),
                trade_data.get('strategy'),
                json.dumps(trade_data.get('metadata', {}))
            ))
            
            self.conn.commit()
            logger.debug(f"Trade saved: {trade_data.get('trade_id')}")
            
        except Exception as e:
            logger.error(f"Error saving trade: {e}")
            self.conn.rollback()
    
    def save_signal(self, signal_data: Dict[str, Any]):
        """ذخیره سیگنال"""
        try:
            cursor = self.conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO signals 
                (signal_id, symbol, signal_type, price, target_price, stop_price, 
                 confidence, strategy, strength, timestamp, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                signal_data.get('signal_id'),
                signal_data.get('symbol'),
                signal_data.get('signal_type'),
                signal_data.get('price'),
                signal_data.get('target_price'),
                signal_data.get('stop_price'),
                signal_data.get('confidence'),
                signal_data.get('strategy'),
                signal_data.get('strength_label'),
                signal_data.get('timestamp'),
                json.dumps(signal_data.get('metadata', {}))
            ))
            
            self.conn.commit()
            logger.debug(f"Signal saved: {signal_data.get('signal_id')}")
            
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
            self.conn.rollback()
    
    def update_portfolio(self, portfolio_data: Dict[str, Any]):
        """به‌روزرسانی پورتفولیو"""
        try:
            cursor = self.conn.cursor()
            
            for symbol, data in portfolio_data.items():
                cursor.execute('''
                    INSERT OR REPLACE INTO portfolio 
                    (symbol, amount, avg_price, current_price, value, pnl, pnl_percent, timestamp, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    symbol,
                    data.get('amount', 0),
                    data.get('avg_price', 0),
                    data.get('current_price', 0),
                    data.get('value', 0),
                    data.get('pnl', 0),
                    data.get('pnl_percent', 0),
                    datetime.now(),
                    json.dumps(data.get('metadata', {}))
                ))
            
            self.conn.commit()
            logger.debug("Portfolio updated")
            
        except Exception as e:
            logger.error(f"Error updating portfolio: {e}")
            self.conn.rollback()
    
    def save_market_data(self, symbol: str, timeframe: str, data: pd.DataFrame, exchange: str = None):
        """ذخیره داده‌های بازار"""
        try:
            cursor = self.conn.cursor()
            
            for idx, row in data.iterrows():
                cursor.execute('''
                    INSERT OR IGNORE INTO market_data 
                    (symbol, timeframe, timestamp, open, high, low, close, volume, exchange)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    symbol,
                    timeframe,
                    idx.to_pydatetime(),
                    row.get('open'),
                    row.get('high'),
                    row.get('low'),
                    row.get('close'),
                    row.get('volume'),
                    exchange
                ))
            
            self.conn.commit()
            logger.debug(f"Market data saved: {symbol} {timeframe}")
            
        except Exception as e:
            logger.error(f"Error saving market data: {e}")
            self.conn.rollback()
    
    def log_performance(self, metric_name: str, metric_value: float, metadata: Dict = None):
        """ذخیره لاگ عملکرد"""
        try:
            cursor = self.conn.cursor()
            
            cursor.execute('''
                INSERT INTO performance_logs (metric_name, metric_value, timestamp, metadata)
                VALUES (?, ?, ?, ?)
            ''', (
                metric_name,
                metric_value,
                datetime.now(),
                json.dumps(metadata or {})
            ))
            
            self.conn.commit()
            
        except Exception as e:
            logger.error(f"Error logging performance: {e}")
            self.conn.rollback()
    
    def get_trades(self, start_date: datetime = None, end_date: datetime = None) -> pd.DataFrame:
        """دریافت معاملات"""
        try:
            query = "SELECT * FROM trades WHERE 1=1"
            params = []
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            
            query += " ORDER BY timestamp DESC"
            
            df = pd.read_sql_query(query, self.conn, params=params)
            return df
            
        except Exception as e:
            logger.error(f"Error fetching trades: {e}")
            return pd.DataFrame()
    
    def get_signals(self, start_date: datetime = None, end_date: datetime = None) -> pd.DataFrame:
        """دریافت سیگنال‌ها"""
        try:
            query = "SELECT * FROM signals WHERE 1=1"
            params = []
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            
            query += " ORDER BY timestamp DESC"
            
            df = pd.read_sql_query(query, self.conn, params=params)
            return df
            
        except Exception as e:
            logger.error(f"Error fetching signals: {e}")
            return pd.DataFrame()
    
    def get_portfolio(self) -> pd.DataFrame:
        """دریافت پورتفولیو"""
        try:
            df = pd.read_sql_query("SELECT * FROM portfolio", self.conn)
            return df
            
        except Exception as e:
            logger.error(f"Error fetching portfolio: {e}")
            return pd.DataFrame()
    
    def get_market_data(self, symbol: str, timeframe: str, 
                        start_date: datetime = None, end_date: datetime = None) -> pd.DataFrame:
        """دریافت داده‌های بازار"""
        try:
            query = "SELECT * FROM market_data WHERE symbol = ? AND timeframe = ?"
            params = [symbol, timeframe]
            
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            
            query += " ORDER BY timestamp"
            
            df = pd.read_sql_query(query, self.conn, params=params)
            
            if not df.empty:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df.set_index('timestamp', inplace=True)
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            return pd.DataFrame()
    
    def get_performance_stats(self, days: int = 30) -> Dict[str, Any]:
        """دریافت آمار عملکرد"""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            # معاملات
            trades_df = self.get_trades(start_date, end_date)
            
            if trades_df.empty:
                return {}
            
            # محاسبه آمار
            total_trades = len(trades_df)
            winning_trades = len(trades_df[trades_df['pnl'] > 0])
            losing_trades = len(trades_df[trades_df['pnl'] < 0])
            
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
            
            total_pnl = trades_df['pnl'].sum()
            avg_pnl = trades_df['pnl'].mean()
            avg_win = trades_df[trades_df['pnl'] > 0]['pnl'].mean() if winning_trades > 0 else 0
            avg_loss = trades_df[trades_df['pnl'] < 0]['pnl'].mean() if losing_trades > 0 else 0
            
            # Sharpe ratio (ساده‌شده)
            daily_returns = trades_df.groupby(pd.to_datetime(trades_df['timestamp']).dt.date)['pnl_percent'].sum()
            if len(daily_returns) > 1:
                sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252)
            else:
                sharpe = 0
            
            # Max drawdown
            cumulative = daily_returns.cumsum()
            running_max = cumulative.expanding().max()
            drawdown = (cumulative - running_max) / running_max * 100
            max_drawdown = drawdown.min()
            
            return {
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'win_rate': win_rate,
                'total_pnl': total_pnl,
                'avg_pnl': avg_pnl,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'profit_factor': abs(avg_win / avg_loss) if avg_loss != 0 else float('inf'),
                'sharpe_ratio': sharpe,
                'max_drawdown': max_drawdown,
                'period': f"{days} days"
            }
            
        except Exception as e:
            logger.error(f"Error calculating performance stats: {e}")
            return {}
    
    def backup(self):
        """پشتیبان‌گیری از پایگاه داده"""
        try:
            backup_dir = Path('data/backup')
            backup_dir.mkdir(parents=True, exist_ok=True)
            
            backup_file = backup_dir / f'db_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
            
            # ایجاد کپی از پایگاه داده
            backup_conn = sqlite3.connect(str(backup_file))
            self.conn.backup(backup_conn)
            backup_conn.close()
            
            logger.info(f"Database backed up to {backup_file}")
            
            # حذف پشتیبان‌های قدیمی
            self._cleanup_old_backups(backup_dir)
            
        except Exception as e:
            logger.error(f"Error backing up database: {e}")
    
    def _cleanup_old_backups(self, backup_dir: Path):
        """حذف پشتیبان‌های قدیمی"""
        try:
            max_backups = self.config['database']['max_backup_files']
            
            backup_files = sorted(backup_dir.glob('db_backup_*.db'), 
                                 key=lambda x: x.stat().st_mtime, reverse=True)
            
            if len(backup_files) > max_backups:
                for old_file in backup_files[max_backups:]:
                    old_file.unlink()
                    logger.debug(f"Removed old backup: {old_file}")
                    
        except Exception as e:
            logger.error(f"Error cleaning up old backups: {e}")
    
    def close(self):
        """بستن اتصال به پایگاه داده"""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

class RedisCache:
    """کش Redis"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.redis_client = None
        self._init_redis()
    
    def _init_redis(self):
        """مقداردهی اولیه Redis"""
        try:
            if self.config['database']['redis']['enabled']:
                import redis
                redis_url = self.config['database']['redis']['url']
                self.redis_client = redis.from_url(redis_url)
                logger.info("Redis cache initialized")
            else:
                logger.info("Redis cache is disabled")
        except Exception as e:
            logger.error(f"Error initializing Redis: {e}")
    
    def get(self, key: str) -> Any:
        """دریافت از Redis"""
        if not self.redis_client:
            return None
        
        try:
            value = self.redis_client.get(key)
            if value:
                return json.loads(value)
        except Exception as e:
            logger.error(f"Error getting from Redis: {e}")
        
        return None
    
    def set(self, key: str, value: Any, ttl: int = None):
        """ذخیره در Redis"""
        if not self.redis_client:
            return
        
        try:
            ttl = ttl or self.config['database']['redis'].get('cache_ttl', 300)
            self.redis_client.setex(key, ttl, json.dumps(value))
        except Exception as e:
            logger.error(f"Error setting in Redis: {e}")
    
    def delete(self, key: str):
        """حذف از Redis"""
        if not self.redis_client:
            return
        
        try:
            self.redis_client.delete(key)
        except Exception as e:
            logger.error(f"Error deleting from Redis: {e}")
    
    def clear(self):
        """پاک کردن Redis"""
        if not self.redis_client:
            return
        
        try:
            self.redis_client.flushdb()
            logger.info("Redis cache cleared")
        except Exception as e:
            logger.error(f"Error clearing Redis: {e}")
    
    def close(self):
        """بستن اتصال Redis"""
        if self.redis_client:
            self.redis_client.close()
