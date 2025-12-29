"""
مدیریت کش برای داده‌های بازار
"""

import pickle
import hashlib
import json
from typing import Any, Optional, Dict
import os
from datetime import datetime, timedelta
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class CacheManager:
    """مدیریت کش برای بهبود عملکرد"""
    
    def __init__(self, cache_dir: str = "data/cache", ttl: int = 300):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl  # زمان حیات به ثانیه
        self.memory_cache = {}
        logger.info(f"CacheManager initialized with TTL: {ttl}s")
    
    def _get_cache_key(self, *args, **kwargs) -> str:
        """تولید کلید یکتا برای کش"""
        key_string = json.dumps({'args': args, 'kwargs': kwargs}, sort_keys=True)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def _get_cache_path(self, key: str) -> Path:
        """دریافت مسیر فایل کش"""
        return self.cache_dir / f"{key}.cache"
    
    def get(self, key: str) -> Any:
        """دریافت داده از کش"""
        # اول از کش حافظه بررسی کن
        if key in self.memory_cache:
            data, timestamp = self.memory_cache[key]
            if datetime.now() - timestamp < timedelta(seconds=self.ttl):
                logger.debug(f"Memory cache hit: {key}")
                return data
        
        # سپس از کش فایل بررسی کن
        cache_path = self._get_cache_path(key)
        
        if cache_path.exists():
            try:
                mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
                if datetime.now() - mtime < timedelta(seconds=self.ttl):
                    with open(cache_path, 'rb') as f:
                        data = pickle.load(f)
                    
                    # در حافظه هم ذخیره کن
                    self.memory_cache[key] = (data, datetime.now())
                    logger.debug(f"File cache hit: {key}")
                    return data
                else:
                    # حذف فایل منقضی شده
                    cache_path.unlink()
                    logger.debug(f"Expired cache removed: {key}")
            except Exception as e:
                logger.error(f"Error reading cache file {key}: {e}")
        
        return None
    
    def set(self, key: str, data: Any, ttl: Optional[int] = None):
        """ذخیره داده در کش"""
        ttl = ttl or self.ttl
        
        try:
            # ذخیره در حافظه
            self.memory_cache[key] = (data, datetime.now())
            
            # ذخیره در فایل
            cache_path = self._get_cache_path(key)
            with open(cache_path, 'wb') as f:
                pickle.dump(data, f)
            
            logger.debug(f"Cache set: {key}")
            
        except Exception as e:
            logger.error(f"Error setting cache {key}: {e}")
    
    def delete(self, key: str):
        """حذف داده از کش"""
        # از حافظه
        if key in self.memory_cache:
            del self.memory_cache[key]
        
        # از فایل
        cache_path = self._get_cache_path(key)
        if cache_path.exists():
            cache_path.unlink()
        
        logger.debug(f"Cache deleted: {key}")
    
    def clear(self):
        """پاک کردن تمام کش"""
        self.memory_cache.clear()
        
        # پاک کردن فایل‌های کش
        for cache_file in self.cache_dir.glob("*.cache"):
            try:
                cache_file.unlink()
            except Exception as e:
                logger.error(f"Error deleting cache file {cache_file}: {e}")
        
        logger.info("Cache cleared")
    
    def clear_expired(self):
        """پاک کردن کش‌های منقضی شده"""
        current_time = datetime.now()
        
        # پاک کردن از حافظه
        expired_keys = []
        for key, (data, timestamp) in self.memory_cache.items():
            if current_time - timestamp > timedelta(seconds=self.ttl):
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.memory_cache[key]
        
        # پاک کردن از فایل
        for cache_file in self.cache_dir.glob("*.cache"):
            try:
                mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
                if current_time - mtime > timedelta(seconds=self.ttl):
                    cache_file.unlink()
            except Exception as e:
                logger.error(f"Error checking cache file {cache_file}: {e}")
        
        if expired_keys:
            logger.debug(f"Cleared {len(expired_keys)} expired cache entries")
    
    def get_stats(self) -> Dict:
        """دریافت آمار کش"""
        # آمار حافظه
        memory_stats = {
            'entries': len(self.memory_cache),
            'size': sum(len(pickle.dumps(data)) for data, _ in self.memory_cache.values())
        }
        
        # آمار فایل
        file_stats = {
            'files': 0,
            'total_size': 0,
            'expired_files': 0
        }
        
        current_time = datetime.now()
        for cache_file in self.cache_dir.glob("*.cache"):
            file_stats['files'] += 1
            file_stats['total_size'] += cache_file.stat().st_size
            
            mtime = datetime.fromtimestamp(cache_file.stat().st_mtime)
            if current_time - mtime > timedelta(seconds=self.ttl):
                file_stats['expired_files'] += 1
        
        return {
            'memory': memory_stats,
            'file': file_stats,
            'ttl': self.ttl,
            'cache_dir': str(self.cache_dir)
        }

class DataCache:
    """کش تخصصی برای داده‌های بازار"""
    
    def __init__(self, cache_manager: CacheManager):
        self.cache = cache_manager
        self.prefix = "market_data"
    
    def get_ohlcv(self, exchange: str, symbol: str, timeframe: str, limit: int):
        """دریافت داده‌های OHLCV از کش"""
        key = f"{self.prefix}:ohlcv:{exchange}:{symbol}:{timeframe}:{limit}"
        return self.cache.get(key)
    
    def set_ohlcv(self, exchange: str, symbol: str, timeframe: str, limit: int, data):
        """ذخیره داده‌های OHLCV در کش"""
        key = f"{self.prefix}:ohlcv:{exchange}:{symbol}:{timeframe}:{limit}"
        # TTL کوتاه‌تر برای داده‌های لحظه‌ای
        self.cache.set(key, data, ttl=60)
    
    def get_orderbook(self, exchange: str, symbol: str, limit: int):
        """دریافت عمق بازار از کش"""
        key = f"{self.prefix}:orderbook:{exchange}:{symbol}:{limit}"
        return self.cache.get(key)
    
    def set_orderbook(self, exchange: str, symbol: str, limit: int, data):
        """ذخیره عمق بازار در کش"""
        key = f"{self.prefix}:orderbook:{exchange}:{symbol}:{limit}"
        # TTL بسیار کوتاه برای عمق بازار
        self.cache.set(key, data, ttl=10)
    
    def get_ticker(self, exchange: str, symbol: str):
        """دریافت تیکر از کش"""
        key = f"{self.prefix}:ticker:{exchange}:{symbol}"
        return self.cache.get(key)
    
    def set_ticker(self, exchange: str, symbol: str, data):
        """ذخیره تیکر در کش"""
        key = f"{self.prefix}:ticker:{exchange}:{symbol}"
        # TTL کوتاه برای قیمت لحظه‌ای
        self.cache.set(key, data, ttl=5)
    
    def clear_market_data(self, exchange: str = None, symbol: str = None):
        """پاک کردن داده‌های بازار"""
        if exchange and symbol:
            pattern = f"{self.prefix}:*:{exchange}:{symbol}:*"
        elif exchange:
            pattern = f"{self.prefix}:*:{exchange}:*"
        elif symbol:
            pattern = f"{self.prefix}:*:*:{symbol}:*"
        else:
            pattern = f"{self.prefix}:*"
        
        # این یک پیاده‌سازی ساده است
        # در نسخه واقعی باید فایل‌ها را جستجو و حذف کرد
        logger.info(f"Clearing market data cache: {pattern}")
