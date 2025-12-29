"""
Exchange Data Collector Module
"""

import asyncio
import ccxt.async_support as ccxt
from typing import Dict, List, Any, Optional
import logging


class ExchangeDataCollector:
    """Collects market data from cryptocurrency exchanges"""
    
    def __init__(
        self,
        exchange_priority: List[str] = None,
        api_keys: Dict[str, Dict] = None,
        logger: Optional[logging.Logger] = None
    ):
        self.exchange_priority = exchange_priority or ['binance', 'kucoin', 'bybit']
        self.api_keys = api_keys or {}
        self.logger = logger or logging.getLogger(__name__)
        
        self.exchanges: Dict[str, Any] = {}
        self.active_exchange = None
        
    async def initialize(self):
        """Initialize exchange connections"""
        for exchange_name in self.exchange_priority:
            try:
                exchange_class = getattr(ccxt, exchange_name)
                
                config = {
                    'enableRateLimit': True,
                    'timeout': 30000,
                    'options': {'defaultType': 'spot'}
                }
                
                # Add API keys if available
                if exchange_name in self.api_keys:
                    config.update(self.api_keys[exchange_name])
                
                exchange = exchange_class(config)
                await exchange.load_markets()
                
                self.exchanges[exchange_name] = exchange
                
                if self.active_exchange is None:
                    self.active_exchange = exchange_name
                    self.logger.info(f"Active exchange: {exchange_name}")
                
            except Exception as e:
                self.logger.warning(f"Failed to initialize {exchange_name}: {e}")
        
        if not self.active_exchange:
            raise Exception("No exchanges could be initialized")
        
        return True
    
    async def fetch_ohlcv(self, symbol: str, timeframe: str = '5m', limit: int = 100):
        """Fetch OHLCV data"""
        if not self.exchanges:
            await self.initialize()
        
        exchange = self.exchanges.get(self.active_exchange)
        if not exchange:
            raise Exception("No active exchange")
        
        try:
            return await exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
        except Exception as e:
            self.logger.error(f"Error fetching OHLCV for {symbol}: {e}")
            raise
    
    async def fetch_ticker(self, symbol: str):
        """Fetch ticker data"""
        if not self.exchanges:
            await self.initialize()
        
        exchange = self.exchanges.get(self.active_exchange)
        if not exchange:
            raise Exception("No active exchange")
        
        try:
            return await exchange.fetch_ticker(symbol)
        except Exception as e:
            self.logger.error(f"Error fetching ticker for {symbol}: {e}")
            raise
    
    async def fetch_order_book(self, symbol: str, limit: int = 10):
        """Fetch order book"""
        if not self.exchanges:
            await self.initialize()
        
        exchange = self.exchanges.get(self.active_exchange)
        if not exchange:
            raise Exception("No active exchange")
        
        try:
            return await exchange.fetch_order_book(symbol, limit)
        except Exception as e:
            self.logger.error(f"Error fetching order book for {symbol}: {e}")
            raise
    
    async def close(self):
        """Close all exchange connections"""
        for exchange_name, exchange in self.exchanges.items():
            try:
                await exchange.close()
            except:
                pass
        self.exchanges.clear()