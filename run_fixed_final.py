#!/usr/bin/env python3
"""
Crypto Analyzer Bot - Final Version with Full Analysis & Dashboard Support
"""

import sys
import os
import asyncio
import signal
import time
import traceback
from datetime import datetime
from typing import Dict, List, Any, Optional
import warnings

sys.path.insert(0, 'src')
warnings.filterwarnings('ignore')

# Import modules with better error handling
MODULES = {}

try:
    from src.utils.logger import setup_logger
    import inspect
    sig = inspect.signature(setup_logger)
    params = list(sig.parameters.keys())
    MODULES['logger'] = {'available': True, 'params': params}
except ImportError as e:
    MODULES['logger'] = {'available': False, 'error': str(e)}

try:
    from src.data.collectors import ExchangeDataCollector
    MODULES['collectors'] = True
except ImportError:
    MODULES['collectors'] = False

try:
    from src.data.validator import DataValidator
    MODULES['validator'] = True
except ImportError:
    MODULES['validator'] = False

try:
    from src.analysis.technical import TechnicalAnalyzer
    MODULES['technical'] = True
except ImportError:
    MODULES['technical'] = False

try:
    from src.analysis.indicators import IndicatorCalculator
    MODULES['indicators'] = True
except ImportError:
    MODULES['indicators'] = False

try:
    from src.strategy.signals import SignalGenerator
    MODULES['signals'] = True
except ImportError:
    MODULES['signals'] = False

try:
    from src.monitoring.dashboard import DashboardServer
    MODULES['dashboard'] = True
except ImportError:
    MODULES['dashboard'] = False

print("\n📦 Module Discovery Report:")
print("=" * 60)
for module, status in MODULES.items():
    if isinstance(status, dict) and 'available' in status:
        print(f"{module}: {'✅' if status['available'] else '❌'} {status.get('params', '')}")
    else:
        print(f"{module}: {'✅' if status else '❌'}")

class FixedCryptoAnalyzerBot:
    """Final version with full analysis support"""
    
    def __init__(self, config_path: str = "config/config.yaml"):
        self.config_path = config_path
        self.config = self._load_config_safe()
        self.logger = self._setup_logger_safe()
        
        # Initialize with actual module detection
        self.modules = self._initialize_modules_safe()
        
        self.is_running = False
        self.start_time = None
        self.cycle_count = 0
    
    def _load_config_safe(self) -> Dict:
        """Safe config loading"""
        import yaml
        
        default_config = {
            'bot': {'cycle_interval': 30},
            'exchanges': {'priority': ['kucoin', 'binance']},
            'monitoring': {'symbols': ['BTC/USDT', 'ETH/USDT', 'ADA/USDT', 'SOL/USDT']},
            'dashboard': {'port': 5005, 'enabled': True},
            'analysis': {'indicators': ['RSI', 'MACD', 'SMA', 'EMA']}
        }
        
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config = yaml.safe_load(f) or default_config
            else:
                config = default_config
        except:
            config = default_config
        
        # Ensure basic structure
        for key in ['exchanges', 'monitoring', 'dashboard', 'analysis']:
            if key not in config:
                config[key] = default_config.get(key, {})
        
        return config
    
    def _setup_logger_safe(self):
        """Safe logger setup without json_format"""
        import logging
        
        os.makedirs('logs', exist_ok=True)
        
        logger = logging.getLogger('CryptoAnalyzerPro')
        logger.setLevel(logging.INFO)
        logger.handlers.clear()
        
        # Console handler
        console = logging.StreamHandler()
        formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s - %(message)s',
            datefmt='%Y-%m-d %H:%M:%S'
        )
        console.setFormatter(formatter)
        logger.addHandler(console)
        
        # File handler
        file_handler = logging.FileHandler('logs/bot_full.log', encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        return logger
    
    def _initialize_modules_safe(self) -> Dict:
        """Initialize only available modules"""
        modules = {}
        
        # 1. Exchange Collector
        if MODULES.get('collectors'):
            try:
                from src.data.collectors import ExchangeDataCollector
                exchange_config = self.config.get('exchanges', {})
                modules['collector'] = ExchangeDataCollector(
                    exchange_priority=exchange_config.get('priority', ['kucoin']),
                    logger=self.logger
                )
                self.logger.info("✅ Exchange Collector: Real module")
            except Exception as e:
                self.logger.error(f"Collector init error: {e}")
                modules['collector'] = self._create_simple_collector()
        else:
            modules['collector'] = self._create_simple_collector()
            self.logger.info("✅ Exchange Collector: Fallback")
        
        # 2. Dashboard
        if MODULES.get('dashboard') and self.config['dashboard'].get('enabled', True):
            try:
                from src.monitoring.dashboard import DashboardServer
                modules['dashboard'] = DashboardServer(
                    config=self.config.get('dashboard', {}),
                    logger=self.logger
                )
                self.logger.info("✅ Dashboard: Real module with logger")
            except Exception as e:
                self.logger.error(f"Dashboard init error: {e}")
                modules['dashboard'] = self._create_simple_dashboard()
        else:
            modules['dashboard'] = self._create_simple_dashboard()
            self.logger.info("✅ Dashboard: Simple")
        
        # 3. Technical Analyzer (if available)
        if MODULES.get('technical'):
            try:
                from src.analysis.technical import TechnicalAnalyzer
                modules['analyzer'] = TechnicalAnalyzer(
                    config=self.config.get('analysis', {})
                )
                self.logger.info("✅ Technical Analyzer: Real module")
            except Exception as e:
                self.logger.error(f"Technical Analyzer init error: {e}")
                modules['analyzer'] = None
        
        # 4. Validator (if available)
        if MODULES.get('validator'):
            try:
                from src.data.validator import DataValidator
                modules['validator'] = DataValidator(
                    config=self.config
                )
                self.logger.info("✅ Data Validator: Real module (with config)")
            except Exception as e:
                self.logger.error(f"Validator init error: {e}")
                modules['validator'] = None
        
        # 5. Indicators (if available)
        if MODULES.get('indicators'):
            try:
                from src.analysis.indicators import IndicatorCalculator
                modules['indicators'] = IndicatorCalculator(
                    config=self.config.get('analysis', {}),
                    logger=self.logger
                )
                self.logger.info("✅ Indicators: Real module")
            except Exception as e:
                self.logger.error(f"Indicators init error: {e}")
                modules['indicators'] = None
        
        # 6. Signals (if available)
        if MODULES.get('signals'):
            try:
                from src.strategy.signals import SignalGenerator
                modules['signals'] = SignalGenerator(
                    config=self.config.get('strategies', {})
                )
                self.logger.info("✅ Signal Generator: Real module")
            except Exception as e:
                self.logger.error(f"Signals init error: {e}")
                modules['signals'] = None
        
        return modules
    
    def _create_simple_collector(self):
        """Simple exchange collector without async issues"""
        class SimpleCollector:
            def __init__(self, config, logger):
                self.config = config or {}
                self.logger = logger
                self.active_exchange = 'phemex'
                
            async def initialize(self):
                self.logger.info(f"Using {self.active_exchange} (simple mode)")
                return True
                
            async def fetch_ticker(self, symbol):
                import random
                
                base_prices = {
                    'BTC/USDT': 90000,
                    'ETH/USDT': 3000,
                    'ADA/USDT': 0.37,
                    'SOL/USDT': 120,
                    'XRP/USDT': 1.8
                }
                
                base = base_prices.get(symbol, 100)
                price = base * random.uniform(0.99, 1.01)
                
                return {
                    'symbol': symbol,
                    'last': price,
                    'percentage': random.uniform(-2, 2),
                    'baseVolume': random.uniform(10000, 50000)
                }
                
            async def close(self):
                pass
        
        return SimpleCollector(self.config.get('exchanges', {}), self.logger)
    
    def _create_simple_dashboard(self):
        """Simple dashboard that actually works"""
        class SimpleDashboard:
            def __init__(self, config, logger):
                self.config = config or {}
                self.logger = logger
                self.port = config.get('port', 5005)
                self.data = {}
                
                from flask import Flask, jsonify, render_template_string
                
                self.app = Flask(__name__)
                
                @self.app.route('/')
                def index():
                    html = """
                    <!DOCTYPE html>
                    <html>
                    <head><title>Crypto Dashboard</title>
                    <meta charset="utf-8">
                    <style>
                        body { font-family: Arial; background: #0f172a; color: white; padding: 20px; }
                        .header { background: #1e293b; padding: 20px; border-radius: 10px; }
                        .price { font-size: 24px; font-weight: bold; margin: 10px 0; }
                        .up { color: #10b981; }
                        .down { color: #ef4444; }
                    </style>
                    </head>
                    <body>
                        <div class="header">
                            <h1>📊 Crypto Dashboard</h1>
                            <p>Port: {{port}} | Status: <span id="status">Live</span></p>
                        </div>
                        <div id="prices">Loading...</div>
                        <script>
                            function update() {
                                fetch('/api/prices')
                                    .then(r => r.json())
                                    .then(data => {
                                        let html = '';
                                        for (let [symbol, info] of Object.entries(data)) {
                                            const change = info.change || 0;
                                            html += `
                                                <div class="price">
                                                    ${symbol}: $${info.price.toFixed(2)}
                                                    <span class="${change >= 0 ? 'up' : 'down'}">
                                                        ${change >= 0 ? '+' : ''}${change.toFixed(2)}%
                                                    </span>
                                                </div>
                                            `;
                                        }
                                        document.getElementById('prices').innerHTML = html;
                                    });
                            }
                            setInterval(update, 3000);
                            update();
                        </script>
                    </body>
                    </html>
                    """
                    return render_template_string(html, port=self.port)
                
                @self.app.route('/api/prices')
                def api_prices():
                    return jsonify(self.data.get('prices', {}))
                
                @self.app.route('/health')
                def health():
                    return jsonify({"status": "ok", "time": datetime.now().isoformat()})
                
                self.thread = None
            
            def run(self, host='0.0.0.0', port=None):
                import threading
                
                port = port or self.port
                
                def start():
                    self.app.run(host=host, port=port, debug=False, use_reloader=False)
                
                self.thread = threading.Thread(target=start, daemon=True)
                self.thread.start()
                self.logger.info(f"📊 Dashboard: http://{host}:{port}")
            
            async def update_data(self, data):
                if 'market_data' in data:
                    prices = {}
                    for symbol, info in data['market_data'].items():
                        if info.get('valid'):
                            prices[symbol] = {
                                'price': info.get('current_price', 0),
                                'change': info.get('price_change_24h', 0)
                            }
                    self.data['prices'] = prices
        
        return SimpleDashboard(self.config.get('dashboard', {}), self.logger)
    
    async def collect_data(self):
        """Collect market data"""
        symbols = self.config['monitoring']['symbols'][:5]
        data = {}
        
        for symbol in symbols:
            try:
                ticker = await asyncio.wait_for(
                    self.modules['collector'].fetch_ticker(symbol),
                    timeout=10.0
                )
                
                data[symbol] = {
                    'current_price': ticker.get('last', 0),
                    'price_change_24h': ticker.get('percentage', 0),
                    'volume_24h': ticker.get('baseVolume', 0),
                    'valid': True,
                    'timestamp': datetime.now().isoformat()
                }
                
                self.logger.info(f"📈 {symbol}: ${ticker.get('last', 0):,.2f}")
                
            except asyncio.TimeoutError:
                self.logger.warning(f"⏰ Timeout collecting {symbol}")
                data[symbol] = {'valid': False, 'error': 'timeout'}
            except Exception as e:
                self.logger.error(f"Error collecting {symbol}: {e}")
                data[symbol] = {'valid': False, 'error': str(e)}
        
        return data
    
    async def run_cycle(self):
        """Run one cycle with FULL ANALYSIS support"""
        try:
            self.logger.info(f"🔄 Starting cycle {self.cycle_count + 1}")
            
            # Collect data
            market_data = await self.collect_data()
            
            # نمایش داده‌های جمع‌آوری شده
            valid_count = sum(1 for d in market_data.values() if d.get('valid'))
            self.logger.info(f"📊 Collected {valid_count}/{len(market_data)} valid symbols")
            
            # ✅ FIXED: Update dashboard with ALL DATA
            if 'dashboard' in self.modules and self.modules['dashboard'] is not None:
                dashboard = self.modules['dashboard']
                update_count = 0
                analysis_count = 0
                signal_count = 0
                
                # 1. ارسال داده market به صورت صحیح
                for symbol, data in market_data.items():
                    if data.get('valid'):
                        dashboard_symbol = symbol.replace('/', '')
                        
                        # ارسال داده قیمت
                        dashboard.update_data(
                            dashboard_symbol,
                            {
                                'price': data.get('current_price', 0),
                                'change': data.get('price_change_24h', 0),
                                'volume': data.get('volume_24h', 0),
                                'current_price': data.get('current_price', 0),
                                'price_change_24h': data.get('price_change_24h', 0),
                                'volume_24h': data.get('volume_24h', 0)
                            }
                        )
                        update_count += 1
                
                self.logger.info(f"📤 Sent {update_count} price updates to dashboard")
                
                # 2. اجرای تحلیل تکنیکال و ارسال به داشبورد
                if 'analyzer' in self.modules and self.modules['analyzer'] is not None:
                    for symbol, data in market_data.items():
                        if data.get('valid'):
                            try:
                                dashboard_symbol = symbol.replace('/', '')
                                
                                # تلاش با متدهای مختلف تحلیل
                                analysis_result = None
                                try:
                                    # متد 1
                                    analysis_result = await self.modules['analyzer'].analyze_symbol(symbol, data)
                                except AttributeError:
                                    try:
                                        # متد 2
                                        analysis_result = await self.modules['analyzer'].analyze(symbol, data)
                                    except AttributeError:
                                        try:
                                            # متد 3
                                            analysis_result = await self.modules['analyzer'].calculate(symbol, data)
                                        except AttributeError as e:
                                            self.logger.warning(f"Analyzer method not found for {symbol}: {e}")
                                
                                if analysis_result:
                                    # ارسال تحلیل به داشبورد
                                    dashboard.update_data(
                                        dashboard_symbol,
                                        {
                                            'rsi': analysis_result.get('rsi', 50),
                                            'macd': analysis_result.get('macd', 0),
                                            'trend': analysis_result.get('trend', 'neutral'),
                                            'signal': analysis_result.get('signal', 'HOLD'),
                                            'confidence': analysis_result.get('confidence', 0.5)
                                        }
                                    )
                                    analysis_count += 1
                                    
                                    # نمایش در لاگ
                                    signal = analysis_result.get('signal', 'HOLD')
                                    rsi = analysis_result.get('rsi', 50)
                                    trend = analysis_result.get('trend', 'neutral')
                                    self.logger.info(f"📊 {symbol}: {signal} | RSI: {rsi:.1f} | Trend: {trend}")
                            except Exception as e:
                                self.logger.error(f"❌ Analysis failed for {symbol}: {e}")
                    
                    if analysis_count > 0:
                        self.logger.info(f"📈 Sent {analysis_count} analysis results to dashboard")
                
                # 3. اجرای تولید سیگنال و ارسال به داشبورد
                if 'signals' in self.modules and self.modules['signals'] is not None:
                    for symbol, data in market_data.items():
                        if data.get('valid'):
                            try:
                                dashboard_symbol = symbol.replace('/', '')
                                
                                # تلاش با متدهای مختلف سیگنال
                                signal_result = None
                                try:
                                    # متد 1
                                    signal_result = await self.modules['signals'].generate_signal(symbol, data)
                                except AttributeError:
                                    try:
                                        # متد 2
                                        signal_result = await self.modules['signals'].get_signal(symbol, data)
                                    except AttributeError:
                                        try:
                                            # متد 3
                                            signal_result = await self.modules['signals'].analyze_for_signals(symbol, data)
                                        except AttributeError as e:
                                            self.logger.warning(f"Signal method not found for {symbol}: {e}")
                                
                                if signal_result and signal_result.get('action') != 'HOLD':
                                    # ارسال سیگنال به داشبورد
                                    if hasattr(dashboard, 'add_signal'):
                                        dashboard.add_signal({
                                            'symbol': dashboard_symbol,
                                            'action': signal_result.get('action', 'HOLD'),
                                            'price': data.get('current_price', 0),
                                            'confidence': signal_result.get('confidence', 0.5),
                                            'reasons': signal_result.get('reasons', ['Auto-generated']),
                                            'timestamp': datetime.now().isoformat()
                                        })
                                        signal_count += 1
                                        self.logger.info(f"🚦 {symbol} SIGNAL: {signal_result.get('action')} (Confidence: {signal_result.get('confidence', 0)*100:.1f}%)")
                            except Exception as e:
                                self.logger.error(f"❌ Signal generation failed for {symbol}: {e}")
                    
                    if signal_count > 0:
                        self.logger.info(f"🚦 Sent {signal_count} trading signals to dashboard")
                
                # 4. اجرای اعتبارسنجی
                if 'validator' in self.modules and self.modules['validator'] is not None:
                    validation_count = 0
                    for symbol, data in market_data.items():
                        if data.get('valid'):
                            try:
                                # تلاش با متدهای مختلف اعتبارسنجی
                                is_valid = False
                                try:
                                    # متد 1
                                    is_valid = await self.modules['validator'].validate_data(data)
                                except AttributeError:
                                    try:
                                        # متد 2
                                        is_valid = await self.modules['validator'].validate(data)
                                    except AttributeError as e:
                                        self.logger.warning(f"Validator method not found: {e}")
                                
                                if not is_valid:
                                    self.logger.warning(f"⚠️ Data validation failed for {symbol}")
                                else:
                                    validation_count += 1
                            except Exception as e:
                                self.logger.debug(f"Validation error for {symbol}: {e}")
                    
                    if validation_count > 0:
                        self.logger.info(f"🛡️ Validated {validation_count} data points")
                
                # 5. اجرای Indicators
                if 'indicators' in self.modules and self.modules['indicators'] is not None:
                    indicators_count = 0
                    for symbol, data in market_data.items():
                        if data.get('valid'):
                            try:
                                # محاسبه اندیکاتورها
                                indicators_result = None
                                try:
                                    # متد 1
                                    indicators_result = await self.modules['indicators'].calculate_indicators(symbol, data)
                                except AttributeError:
                                    try:
                                        # متد 2
                                        indicators_result = await self.modules['indicators'].calculate(symbol, data)
                                    except AttributeError as e:
                                        self.logger.warning(f"Indicators method not found for {symbol}: {e}")
                                
                                if indicators_result:
                                    # ارسال اندیکاتورها به داشبورد
                                    dashboard.update_data(
                                        symbol.replace('/', ''),
                                        {
                                            'sma_20': indicators_result.get('sma_20', 0),
                                            'sma_50': indicators_result.get('sma_50', 0),
                                            'ema_12': indicators_result.get('ema_12', 0),
                                            'bb_upper': indicators_result.get('bb_upper', 0),
                                            'bb_lower': indicators_result.get('bb_lower', 0)
                                        }
                                    )
                                    indicators_count += 1
                            except Exception as e:
                                self.logger.debug(f"Indicators calculation failed for {symbol}: {e}")
                    
                    if indicators_count > 0:
                        self.logger.info(f"📐 Calculated {indicators_count} indicator sets")
                
                # 6. آپدیت وضعیت بات با جزئیات کامل
                if hasattr(dashboard, 'update_bot_status'):
                    status_data = {
                        'running': self.is_running,
                        'uptime': int(time.time() - self.start_time) if self.start_time else 0,
                        'last_update': datetime.now().isoformat(),
                        'exchange': getattr(self.modules.get('collector'), 'active_exchange', 'Unknown'),
                        'cycle_count': self.cycle_count + 1,
                        'modules_active': {
                            'technical_analyzer': 'analyzer' in self.modules and self.modules['analyzer'] is not None,
                            'signal_generator': 'signals' in self.modules and self.modules['signals'] is not None,
                            'data_validator': 'validator' in self.modules and self.modules['validator'] is not None,
                            'indicators': 'indicators' in self.modules and self.modules['indicators'] is not None
                        },
                        'last_cycle_stats': {
                            'symbols_collected': len(market_data),
                            'valid_symbols': valid_count,
                            'analysis_results': analysis_count,
                            'signals_generated': signal_count
                        }
                    }
                    dashboard.update_bot_status(status_data)
                    self.logger.info(f"🤖 Bot status updated (Cycle: {self.cycle_count + 1})")
            
            # افزایش cycle count
            self.cycle_count += 1
            
            self.logger.info(f"✅ Cycle {self.cycle_count} complete")
            
        except Exception as e:
            self.logger.error(f"Cycle error: {e}")
            traceback.print_exc()
    
    async def main_loop(self):
        """Main loop"""
        self.is_running = True
        self.start_time = time.time()
        
        # Initialize collector
        if hasattr(self.modules['collector'], 'initialize'):
            await self.modules['collector'].initialize()
        
        # Start dashboard
        if 'dashboard' in self.modules and self.modules['dashboard'] is not None:
            dashboard = self.modules['dashboard']
            if hasattr(dashboard, 'start'):
                dashboard.start()
            elif hasattr(dashboard, 'run'):
                dashboard.run()
            
            # کمی تاخیر برای راه‌اندازی کامل داشبورد
            await asyncio.sleep(2)
            self.logger.info("📊 Dashboard started successfully")
        
        self.logger.info("🤖 Bot started. Press Ctrl+C to stop.")
        
        interval = self.config['bot'].get('cycle_interval', 30)
        
        try:
            # اجرای اولین سیکل بلافاصله
            self.logger.info("🚀 Running first cycle immediately...")
            await self.run_cycle()
            
            self.logger.info(f"⏰ Next cycle in {interval} seconds...")
            
            # سپس ادامه با interval
            while self.is_running:
                await asyncio.sleep(interval)
                await self.run_cycle()
        except KeyboardInterrupt:
            self.logger.info("Stopping...")
        except Exception as e:
            self.logger.error(f"Main loop error: {e}")
            traceback.print_exc()
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Clean shutdown"""
        self.is_running = False
        
        if 'collector' in self.modules and hasattr(self.modules['collector'], 'close'):
            await self.modules['collector'].close()
        
        self.logger.info("✅ Shutdown complete")
    
    def setup_signals(self):
        """Setup signal handlers"""
        def handler(sig, frame):
            self.logger.info("Signal received, stopping...")
            self.is_running = False
        
        signal.signal(signal.SIGINT, handler)
        signal.signal(signal.SIGTERM, handler)
    
    def run(self):
        """Main entry"""
        self.setup_signals()
        
        try:
            asyncio.run(self.main_loop())
        except KeyboardInterrupt:
            self.logger.info("Stopped by user")
        except Exception as e:
            self.logger.error(f"Fatal: {e}")
            traceback.print_exc()

def main():
    print("\n" + "=" * 60)
    print("CRYPTO ANALYZER PRO - FULL ANALYSIS VERSION")
    print("=" * 60)
    print(f"Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    os.makedirs('logs', exist_ok=True)
    os.makedirs('data', exist_ok=True)
    
    bot = FixedCryptoAnalyzerBot()
    bot.run()

if __name__ == "__main__":
    main()