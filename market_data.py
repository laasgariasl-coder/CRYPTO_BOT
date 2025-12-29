"""
مدیریت داده‌های بازار - نسخه کامل با اتصال واقعی
"""

import asyncio
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime, timedelta
import ccxt.async_support as ccxt
import warnings
warnings.filterwarnings('ignore')

logger = logging.getLogger(__name__)

class MarketDataManager:
    """مدیریت داده‌های بازار - با اتصال واقعی به صرافی‌ها"""
    
    def __init__(self, config: Dict):
        self.config = config
        self.exchanges: Dict[str, Any] = {}
        self.data_store = {}
        self.last_update = {}
        self._initialize_exchanges()
        logger.info(f"MarketDataManager initialized for REAL data from exchanges")
    
    def _initialize_exchanges(self):
        """مقداردهی اولیه اتصال به صرافی‌های واقعی"""
        exchange_configs = {
            'binance': {
                'class': ccxt.binance,
                'options': {
                    'enableRateLimit': True,
                    'options': {'defaultType': 'spot'}
                }
            },
            'kucoin': {
                'class': ccxt.kucoin,
                'options': {'enableRateLimit': True}
            },
            'bybit': {
                'class': ccxt.bybit,
                'options': {
                    'enableRateLimit': True,
                    'options': {'defaultType': 'spot'}
                }
            },
            'okx': {
                'class': ccxt.okx,
                'options': {'enableRateLimit': True}
            },
            'phemex': {
                'class': ccxt.phemex,
                'options': {'enableRateLimit': True}
            }
        }
        
        for exchange_id in self.config['data']['exchanges']:
            if exchange_id in exchange_configs:
                try:
                    exchange_class = exchange_configs[exchange_id]['class']
                    options = exchange_configs[exchange_id]['options'].copy()
                    
                    # دریافت API keys از environment
                    import os
                    api_key = os.getenv(f'{exchange_id.upper()}_API_KEY')
                    api_secret = os.getenv(f'{exchange_id.upper()}_API_SECRET')
                    
                    if api_key and api_secret and api_key != f'your_{exchange_id}_api_key_here':
                        options['apiKey'] = api_key
                        options['secret'] = api_secret
                        logger.info(f"✓ API keys loaded for {exchange_id}")
                    else:
                        logger.warning(f"⚠️ No API keys for {exchange_id} - using public endpoints")
                    
                    self.exchanges[exchange_id] = exchange_class(options)
                    logger.info(f"✓ Initialized {exchange_id} exchange")
                    
                except Exception as e:
                    logger.error(f"❌ Failed to initialize {exchange_id}: {e}")
            else:
                logger.warning(f"Exchange {exchange_id} not supported")
    
    async def fetch_real_ohlcv(self, symbol: str, timeframe: str = '1h', 
                              limit: int = 100, exchange_id: str = 'binance') -> Optional[pd.DataFrame]:
        """دریافت داده‌های OHLCV واقعی از صرافی"""
        try:
            exchange = self.exchanges.get(exchange_id)
            if not exchange:
                logger.error(f"Exchange {exchange_id} not initialized")
                return None
            
            logger.info(f"📡 Fetching REAL data for {symbol} from {exchange_id} ({timeframe})...")
            
            # دریافت داده از صرافی
            ohlcv = await exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            
            if not ohlcv:
                logger.warning(f"No data returned for {symbol} from {exchange_id}")
                return None
            
            # تبدیل به DataFrame
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            
            # اعتبارسنجی داده
            if df.empty:
                logger.warning(f"Empty DataFrame for {symbol}")
                return None
            
            # پر کردن مقادیر NaN
            if df.isna().any().any():
                logger.warning(f"NaN values found in {symbol} data, filling...")
                df = df.fillna(method='ffill').fillna(method='bfill')
            
            logger.info(f"✅ Fetched {len(df)} real bars for {symbol}")
            logger.info(f"   Price: ${df['close'].iloc[-1]:.2f}")
            logger.info(f"   Volume: {df['volume'].iloc[-1]:.2f}")
            logger.info(f"   Range: ${df['close'].min():.2f} - ${df['close'].max():.2f}")
            
            return df
            
        except ccxt.NetworkError as e:
            logger.error(f"🌐 Network error fetching {symbol}: {e}")
        except ccxt.ExchangeError as e:
            logger.error(f"🏢 Exchange error fetching {symbol}: {e}")
        except ccxt.RequestTimeout as e:
            logger.error(f"⏱️ Timeout fetching {symbol}: {e}")
        except Exception as e:
            logger.error(f"❌ Error fetching {symbol}: {e}")
        
        return None
    
    async def update_all_market_data(self) -> int:
        """به‌روزرسانی تمام داده‌های بازار از صرافی‌های واقعی"""
        symbols = self.config['data']['symbols']
        exchanges = self.config['data']['exchanges']
        timeframes = self.config['analysis']['timeframes']
        
        success_count = 0
        
        for symbol in symbols[:3]:  # محدود به ۳ نماد برای تست
            for exchange_id in exchanges[:2]:  # محدود به ۲ صرافی برای تست
                for timeframe in timeframes[:1]:  # فقط اولین تایم‌فریم
                    try:
                        logger.info(f"\n🔄 Updating {symbol} from {exchange_id} ({timeframe})...")
                        
                        df = await self.fetch_real_ohlcv(
                            symbol=symbol,
                            timeframe=timeframe,
                            limit=200,  # داده کافی
                            exchange_id=exchange_id
                        )
                        
                        if df is not None and not df.empty:
                            key = f"{symbol}_{exchange_id}_{timeframe}"
                            self.data_store[key] = {
                                'data': df,
                                'symbol': symbol,
                                'exchange': exchange_id,
                                'timeframe': timeframe,
                                'updated_at': datetime.now(),
                                'is_real_data': True,
                                'metadata': {
                                    'source': 'real_exchange',
                                    'rows': len(df),
                                    'price_current': float(df['close'].iloc[-1]),
                                    'price_change_24h': self._calculate_24h_change(df) if len(df) > 24 else 0
                                }
                            }
                            self.last_update[key] = datetime.now()
                            success_count += 1
                            
                            # نمایش اطلاعات
                            logger.info(f"   ✓ Updated: {symbol}")
                            logger.info(f"   📊 Latest: ${df['close'].iloc[-1]:.2f}")
                            if len(df) > 1:
                                change = ((df['close'].iloc[-1] - df['close'].iloc[-2]) / df['close'].iloc[-2] * 100)
                                logger.info(f"   📈 Change: {change:+.2f}%")
                            
                    except Exception as e:
                        logger.error(f"❌ Error updating {symbol} from {exchange_id}: {e}")
        
        if success_count > 0:
            logger.info(f"\n✅ Successfully updated {success_count} data points")
        else:
            logger.error("❌ Failed to update any market data!")
            logger.info("Possible issues:")
            logger.info("  1. Check internet connection")
            logger.info("  2. Exchange might be down")
            logger.info("  3. Symbol might not exist")
            logger.info("  4. API rate limits")
        
        return success_count
    
    def _calculate_24h_change(self, df: pd.DataFrame) -> float:
        """محاسبه تغییرات 24 ساعته"""
        if len(df) < 24:
            return 0
        
        current = df['close'].iloc[-1]
        past_24h = df['close'].iloc[-24] if len(df) >= 24 else df['close'].iloc[0]
        
        if past_24h == 0:
            return 0
        
        return ((current - past_24h) / past_24h) * 100
    
    async def get_symbol_data(self, symbol: str, exchange_id: str = None, 
                             timeframe: str = '1h') -> Optional[Dict]:
        """دریافت داده‌های یک نماد از صرافی واقعی"""
        if exchange_id is None:
            # استفاده از اولین صرافی فعال
            exchange_id = self.config['data']['exchanges'][0] if self.config['data']['exchanges'] else 'binance'
        
        key = f"{symbol}_{exchange_id}_{timeframe}"
        
        # بررسی کش (5 دقیقه اعتبار)
        if key in self.data_store:
            data = self.data_store[key]
            last_update = self.last_update.get(key)
            
            if last_update and (datetime.now() - last_update).seconds < 300:  # 5 minutes
                logger.debug(f"Using cached data for {symbol}")
                return data
        
        # دریافت داده جدید
        logger.info(f"🔍 Fetching fresh data for {symbol} from {exchange_id}...")
        df = await self.fetch_real_ohlcv(symbol, timeframe, limit=200, exchange_id=exchange_id)
        
        if df is not None and not df.empty:
            data = {
                'data': df,
                'symbol': symbol,
                'exchange': exchange_id,
                'timeframe': timeframe,
                'updated_at': datetime.now(),
                'is_real_data': True,
                'price_info': {
                    'current': float(df['close'].iloc[-1]),
                    'open': float(df['open'].iloc[-1]),
                    'high': float(df['high'].iloc[-1]),
                    'low': float(df['low'].iloc[-1]),
                    'volume': float(df['volume'].iloc[-1]),
                    'change_1h': self._calculate_1h_change(df) if len(df) > 1 else 0,
                    'change_24h': self._calculate_24h_change(df) if len(df) > 24 else 0
                }
            }
            self.data_store[key] = data
            self.last_update[key] = datetime.now()
            
            logger.info(f"✅ Got fresh data for {symbol}: ${data['price_info']['current']:.2f}")
            return data
        else:
            logger.warning(f"⚠️ Could not fetch data for {symbol}")
            return None
    
    def _calculate_1h_change(self, df: pd.DataFrame) -> float:
        """محاسبه تغییرات 1 ساعته"""
        if len(df) < 2:
            return 0
        
        current = df['close'].iloc[-1]
        previous = df['close'].iloc[-2]
        
        if previous == 0:
            return 0
        
        return ((current - previous) / previous) * 100
    
    async def get_real_time_price(self, symbol: str, exchange_id: str = 'binance') -> Optional[Dict]:
        """دریافت قیمت لحظه‌ای"""
        try:
            exchange = self.exchanges.get(exchange_id)
            if not exchange:
                return None
            
            logger.debug(f"Fetching ticker for {symbol} from {exchange_id}...")
            ticker = await exchange.fetch_ticker(symbol)
            
            if ticker:
                price_data = {
                    'symbol': symbol,
                    'exchange': exchange_id,
                    'last': ticker.get('last'),
                    'bid': ticker.get('bid'),
                    'ask': ticker.get('ask'),
                    'high': ticker.get('high'),
                    'low': ticker.get('low'),
                    'volume': ticker.get('baseVolume'),
                    'quote_volume': ticker.get('quoteVolume'),
                    'change': ticker.get('percentage'),
                    'timestamp': datetime.now(),
                    'spread': None
                }
                
                # محاسبه اسپرد
                if price_data['bid'] and price_data['ask']:
                    price_data['spread'] = ((price_data['ask'] - price_data['bid']) / price_data['bid']) * 100
                
                logger.debug(f"Got ticker for {symbol}: ${price_data['last']}")
                return price_data
                
        except Exception as e:
            logger.error(f"Error fetching real-time price for {symbol}: {e}")
        
        return None
    
    async def test_connection(self, exchange_id: str = 'binance') -> bool:
        """تست اتصال به صرافی"""
        try:
            exchange = self.exchanges.get(exchange_id)
            if not exchange:
                logger.error(f"Exchange {exchange_id} not initialized")
                return False
            
            # تست با یک درخواست ساده
            ticker = await exchange.fetch_ticker('BTC/USDT')
            if ticker:
                logger.info(f"✅ Connection to {exchange_id} successful")
                logger.info(f"   BTC/USDT: ${ticker.get('last')}")
                return True
            else:
                logger.warning(f"⚠️ Connection to {exchange_id} test failed")
                return False
                
        except Exception as e:
            logger.error(f"❌ Connection test failed for {exchange_id}: {e}")
            return False
    
    async def cleanup(self):
        """پاک‌سازی منابع - این متد قبلاً وجود نداشت!"""
        logger.info("🧹 Cleaning up exchange connections...")
        
        for exchange_id, exchange in self.exchanges.items():
            try:
                await exchange.close()
                logger.debug(f"Closed connection to {exchange_id}")
            except Exception as e:
                logger.error(f"Error closing {exchange_id}: {e}")
        
        self.exchanges.clear()
        logger.info("✅ MarketDataManager cleanup completed")