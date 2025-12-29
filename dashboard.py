"""
Dashboard Server Module - Simple but Fully Functional Version
No SocketIO, Pure REST API + Auto-refresh frontend
"""

import json
import logging
import os
import threading
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
import traceback

# Flask imports - Minimal
try:
    from flask import Flask, render_template_string, jsonify, request, send_from_directory
    from flask_cors import CORS
    FLASK_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Flask import failed: {e}")
    FLASK_AVAILABLE = False

# ============================================================================
# DATA CLASSES FOR TYPE SAFETY
# ============================================================================

@dataclass
class MarketData:
    symbol: str
    current_price: float = 0.0
    price_change_24h: float = 0.0
    volume_24h: float = 0.0
    valid: bool = False
    last_updated: str = ""
    
    def to_dict(self):
        return {
            'symbol': self.symbol,
            'current_price': self.current_price,
            'price_change_24h': self.price_change_24h,
            'volume_24h': self.volume_24h,
            'valid': self.valid,
            'last_updated': self.last_updated
        }

@dataclass
class AnalysisData:
    symbol: str
    indicators: Dict[str, float] = None
    trend: str = "neutral"
    signal: str = "HOLD"
    confidence: float = 0.5
    timestamp: str = ""
    
    def __post_init__(self):
        if self.indicators is None:
            self.indicators = {'rsi': 50.0, 'macd': 0.0, 'bb_width': 0.2}
    
    def to_dict(self):
        return {
            'symbol': self.symbol,
            'indicators': self.indicators,
            'trend': self.trend,
            'signal': self.signal,
            'confidence': self.confidence,
            'timestamp': self.timestamp
        }

@dataclass
class TradingSignal:
    symbol: str
    action: str  # BUY, SELL, HOLD
    price: float = 0.0
    confidence: float = 0.5
    reasons: List[str] = None
    timestamp: str = ""
    
    def __post_init__(self):
        if self.reasons is None:
            self.reasons = []
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            'symbol': self.symbol,
            'action': self.action,
            'price': self.price,
            'confidence': self.confidence,
            'reasons': self.reasons,
            'timestamp': self.timestamp
        }

@dataclass 
class BotStatus:
    running: bool = False
    uptime: int = 0
    last_update: str = ""
    exchange: str = "Unknown"
    cycle_count: int = 0
    start_time: str = ""
    
    def to_dict(self):
        return {
            'running': self.running,
            'uptime': self.uptime,
            'last_update': self.last_update,
            'exchange': self.exchange,
            'cycle_count': self.cycle_count,
            'start_time': self.start_time
        }

# ============================================================================
# HTML TEMPLATE - SIMPLE BUT EFFECTIVE
# ============================================================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Crypto Analyzer Dashboard</title>
    <style>
        /* Modern CSS Reset */
        * { margin: 0; padding: 0; box-sizing: border-box; }
        
        /* Variables */
        :root {
            --primary: #3b82f6;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --dark: #0f172a;
            --light: #f8fafc;
            --gray: #64748b;
        }
        
        /* Base Styles */
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: var(--dark);
            color: var(--light);
            line-height: 1.6;
            min-height: 100vh;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        /* Header */
        .header {
            background: rgba(15, 23, 42, 0.9);
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            padding: 20px 0;
            backdrop-filter: blur(10px);
            position: sticky;
            top: 0;
            z-index: 1000;
        }
        
        .header-content {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        
        .logo {
            display: flex;
            align-items: center;
            gap: 15px;
        }
        
        .logo h1 {
            font-size: 1.5rem;
            font-weight: 700;
            background: linear-gradient(90deg, var(--primary), var(--success));
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }
        
        .status-indicator {
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.9rem;
            color: var(--gray);
        }
        
        .status-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--success);
        }
        
        /* Stats Grid */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }
        
        .stat-card {
            background: rgba(30, 41, 59, 0.7);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 20px;
            backdrop-filter: blur(10px);
            transition: all 0.3s ease;
        }
        
        .stat-card:hover {
            transform: translateY(-2px);
            border-color: var(--primary);
            box-shadow: 0 10px 25px rgba(0, 0, 0, 0.2);
        }
        
        .stat-title {
            font-size: 0.85rem;
            color: var(--gray);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
        }
        
        .stat-value {
            font-size: 1.8rem;
            font-weight: 700;
        }
        
        .positive { color: var(--success); }
        .negative { color: var(--danger); }
        .neutral { color: var(--gray); }
        
        /* Dashboard Layout */
        .dashboard-layout {
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 25px;
            margin-bottom: 40px;
        }
        
        @media (max-width: 1024px) {
            .dashboard-layout {
                grid-template-columns: 1fr;
            }
        }
        
        .main-panel, .side-panel {
            display: flex;
            flex-direction: column;
            gap: 25px;
        }
        
        .panel {
            background: rgba(30, 41, 59, 0.7);
            border: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 16px;
            padding: 25px;
            backdrop-filter: blur(10px);
        }
        
        .panel-header {
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        }
        
        .panel-icon {
            width: 4px;
            height: 24px;
            background: var(--primary);
            border-radius: 2px;
        }
        
        .panel-title {
            font-size: 1.1rem;
            font-weight: 600;
        }
        
        /* Market Table */
        .market-table {
            width: 100%;
            border-collapse: collapse;
        }
        
        .market-table thead {
            background: rgba(0, 0, 0, 0.2);
        }
        
        .market-table th {
            padding: 15px;
            text-align: left;
            font-weight: 600;
            color: var(--gray);
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
        }
        
        .market-table td {
            padding: 15px;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }
        
        .market-table tr:hover {
            background: rgba(255, 255, 255, 0.05);
        }
        
        .symbol-cell {
            font-weight: 600;
            font-size: 0.95rem;
        }
        
        .price-change {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 0.85rem;
            font-weight: 600;
        }
        
        .price-change.positive {
            background: rgba(16, 185, 129, 0.1);
            color: var(--success);
        }
        
        .price-change.negative {
            background: rgba(239, 68, 68, 0.1);
            color: var(--danger);
        }
        
        /* Signal Cards */
        .signal-card {
            background: rgba(30, 41, 59, 0.9);
            border-left: 4px solid;
            border-radius: 10px;
            padding: 18px;
            margin-bottom: 12px;
            transition: all 0.3s ease;
        }
        
        .signal-card:hover {
            transform: translateX(5px);
            background: rgba(30, 41, 59, 0.95);
        }
        
        .signal-card.buy {
            border-color: var(--success);
            background: rgba(16, 185, 129, 0.1);
        }
        
        .signal-card.sell {
            border-color: var(--danger);
            background: rgba(239, 68, 68, 0.1);
        }
        
        .signal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        }
        
        .signal-symbol {
            font-weight: 700;
            font-size: 1rem;
        }
        
        .signal-action {
            padding: 6px 14px;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        
        .signal-action.buy {
            background: rgba(16, 185, 129, 0.2);
            color: var(--success);
        }
        
        .signal-action.sell {
            background: rgba(239, 68, 68, 0.2);
            color: var(--danger);
        }
        
        .signal-details {
            display: flex;
            justify-content: space-between;
            font-size: 0.85rem;
            color: var(--gray);
            margin-bottom: 10px;
        }
        
        .confidence-meter {
            height: 6px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 3px;
            overflow: hidden;
            margin-bottom: 8px;
        }
        
        .confidence-fill {
            height: 100%;
            border-radius: 3px;
            transition: width 0.5s ease;
        }
        
        .confidence-fill.high { background: var(--success); }
        .confidence-fill.medium { background: var(--warning); }
        .confidence-fill.low { background: var(--danger); }
        
        /* Market Overview */
        .sentiment-bar {
            display: flex;
            align-items: center;
            gap: 15px;
            margin: 15px 0;
        }
        
        .sentiment-track {
            flex: 1;
            height: 8px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 4px;
            overflow: hidden;
            position: relative;
        }
        
        .sentiment-bullish {
            height: 100%;
            background: var(--success);
            border-radius: 4px;
        }
        
        .sentiment-bearish {
            height: 100%;
            background: var(--danger);
            border-radius: 4px;
        }
        
        .sentiment-labels {
            display: flex;
            justify-content: space-between;
            font-size: 0.8rem;
            color: var(--gray);
            margin-top: 5px;
        }
        
        /* Bot Status */
        .status-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 12px 0;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }
        
        .status-item:last-child {
            border-bottom: none;
        }
        
        .status-label {
            color: var(--gray);
            font-size: 0.9rem;
        }
        
        .status-value {
            font-weight: 600;
            font-size: 0.95rem;
        }
        
        .status-value.running {
            color: var(--success);
        }
        
        .status-value.stopped {
            color: var(--danger);
        }
        
        /* Top Gainers */
        .gainer-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px 0;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
        }
        
        .gainer-item:last-child {
            border-bottom: none;
        }
        
        .gainer-symbol {
            font-weight: 600;
            font-size: 0.9rem;
        }
        
        .gainer-change {
            font-weight: 700;
            font-size: 0.9rem;
        }
        
        /* Loading State */
        .loading {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 40px;
            color: var(--gray);
            text-align: center;
        }
        
        .loading-spinner {
            width: 40px;
            height: 40px;
            border: 3px solid rgba(255, 255, 255, 0.1);
            border-top-color: var(--primary);
            border-radius: 50%;
            animation: spin 1s linear infinite;
            margin-bottom: 15px;
        }
        
        @keyframes spin {
            to { transform: rotate(360deg); }
        }
        
        /* Empty State */
        .empty-state {
            text-align: center;
            padding: 40px;
            color: var(--gray);
        }
        
        .empty-icon {
            font-size: 3rem;
            margin-bottom: 15px;
            opacity: 0.5;
        }
        
        /* Footer */
        .footer {
            text-align: center;
            padding: 25px;
            margin-top: 40px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            color: var(--gray);
            font-size: 0.85rem;
        }
        
        .footer p {
            margin: 5px 0;
        }
        
        /* Responsive Design */
        @media (max-width: 768px) {
            .container {
                padding: 15px;
            }
            
            .header-content {
                flex-direction: column;
                gap: 15px;
                text-align: center;
            }
            
            .stats-grid {
                grid-template-columns: repeat(2, 1fr);
                gap: 15px;
            }
            
            .panel {
                padding: 20px;
            }
            
            .market-table {
                display: block;
                overflow-x: auto;
            }
        }
        
        @media (max-width: 480px) {
            .stats-grid {
                grid-template-columns: 1fr;
            }
            
            .dashboard-layout {
                gap: 15px;
            }
        }
    </style>
</head>
<body>
    <!-- Header -->
    <div class="header">
        <div class="container">
            <div class="header-content">
                <div class="logo">
                    <h1>🚀 Crypto Analyzer Pro</h1>
                    <div class="status-indicator">
                        <div class="status-dot"></div>
                        <span id="connection-status">Connecting...</span>
                    </div>
                </div>
                <div style="color: var(--gray); font-size: 0.9rem;">
                    Exchange: <span id="exchange-name" style="color: var(--light); font-weight: 600;">KuCoin</span> | 
                    Port: <span id="dashboard-port" style="color: var(--light); font-weight: 600;">5005</span>
                </div>
            </div>
        </div>
    </div>
    
    <div class="container">
        <!-- Stats Overview -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-title">Active Symbols</div>
                <div class="stat-value" id="active-symbols">0</div>
            </div>
            <div class="stat-card">
                <div class="stat-title">Total Signals</div>
                <div class="stat-value" id="total-signals">0</div>
            </div>
            <div class="stat-card">
                <div class="stat-title">Market Sentiment</div>
                <div class="stat-value" id="market-sentiment">-</div>
            </div>
            <div class="stat-card">
                <div class="stat-title">Bot Uptime</div>
                <div class="stat-value" id="bot-uptime">00:00:00</div>
            </div>
        </div>
        
        <!-- Main Dashboard -->
        <div class="dashboard-layout">
            <!-- Left Column - Main Content -->
            <div class="main-panel">
                <!-- Market Data Panel -->
                <div class="panel">
                    <div class="panel-header">
                        <div class="panel-icon"></div>
                        <div class="panel-title">Live Market Data</div>
                    </div>
                    <div class="table-container">
                        <table class="market-table">
                            <thead>
                                <tr>
                                    <th>Symbol</th>
                                    <th>Price</th>
                                    <th>24h Change</th>
                                    <th>Volume</th>
                                    <th>Signal</th>
                                </tr>
                            </thead>
                            <tbody id="market-table-body">
                                <!-- Data will be inserted here by JavaScript -->
                            </tbody>
                        </table>
                        <div id="market-loading" class="loading">
                            <div class="loading-spinner"></div>
                            <div>Loading market data...</div>
                        </div>
                        <div id="market-empty" class="empty-state" style="display: none;">
                            <div class="empty-icon">📊</div>
                            <div>No market data available</div>
                            <div style="font-size: 0.8rem; margin-top: 10px;">Waiting for data updates...</div>
                        </div>
                    </div>
                </div>
                
                <!-- Recent Signals Panel -->
                <div class="panel">
                    <div class="panel-header">
                        <div class="panel-icon"></div>
                        <div class="panel-title">Recent Trading Signals</div>
                    </div>
                    <div id="signals-container">
                        <!-- Signals will be inserted here by JavaScript -->
                    </div>
                    <div id="signals-loading" class="loading">
                        <div class="loading-spinner"></div>
                        <div>Loading trading signals...</div>
                    </div>
                    <div id="signals-empty" class="empty-state" style="display: none;">
                        <div class="empty-icon">🚦</div>
                        <div>No trading signals yet</div>
                        <div style="font-size: 0.8rem; margin-top: 10px;">Signals will appear here when generated</div>
                    </div>
                </div>
            </div>
            
            <!-- Right Column - Side Panels -->
            <div class="side-panel">
                <!-- Market Overview Panel -->
                <div class="panel">
                    <div class="panel-header">
                        <div class="panel-icon"></div>
                        <div class="panel-title">Market Overview</div>
                    </div>
                    <div id="market-overview">
                        <!-- Market sentiment and top gainers will be inserted here -->
                    </div>
                    <div id="overview-loading" class="loading">
                        <div class="loading-spinner"></div>
                        <div>Loading market overview...</div>
                    </div>
                </div>
                
                <!-- Active Signals Panel -->
                <div class="panel">
                    <div class="panel-header">
                        <div class="panel-icon"></div>
                        <div class="panel-title">Active Signals</div>
                    </div>
                    <div id="active-signals-list">
                        <!-- Active signals will be inserted here -->
                    </div>
                    <div id="active-signals-empty" class="empty-state" style="display: none;">
                        <div class="empty-icon">📈</div>
                        <div>No active signals</div>
                    </div>
                </div>
                
                <!-- Bot Status Panel -->
                <div class="panel">
                    <div class="panel-header">
                        <div class="panel-icon"></div>
                        <div class="panel-title">Bot Status</div>
                    </div>
                    <div id="bot-status-details">
                        <!-- Bot status details will be inserted here -->
                    </div>
                    <div id="status-loading" class="loading">
                        <div class="loading-spinner"></div>
                        <div>Loading bot status...</div>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- Footer -->
        <div class="footer">
            <p>Crypto Analyzer Pro Dashboard • Real-time Monitoring • v4.0.0</p>
            <p>Last Update: <span id="last-update" style="color: var(--light); font-weight: 600;">Never</span> • 
               Auto-refresh every 3 seconds</p>
            <p style="margin-top: 10px; font-size: 0.8rem; opacity: 0.7;">
                Connected clients: <span id="connected-clients">0</span> • 
                Server uptime: <span id="server-uptime">00:00:00</span>
            </p>
        </div>
    </div>
    
    <!-- JavaScript -->
    <script>
        // Global state
        let currentData = {};
        let refreshInterval;
        let lastUpdateTime = 0;
        
        // DOM Elements
        const elements = {
            marketTable: document.getElementById('market-table-body'),
            signalsContainer: document.getElementById('signals-container'),
            activeSignalsList: document.getElementById('active-signals-list'),
            marketOverview: document.getElementById('market-overview'),
            botStatusDetails: document.getElementById('bot-status-details'),
            loadingElements: {
                market: document.getElementById('market-loading'),
                marketEmpty: document.getElementById('market-empty'),
                signals: document.getElementById('signals-loading'),
                signalsEmpty: document.getElementById('signals-empty'),
                overview: document.getElementById('overview-loading'),
                activeSignalsEmpty: document.getElementById('active-signals-empty'),
                status: document.getElementById('status-loading')
            }
        };
        
        // Status management
        function updateConnectionStatus(status) {
            const statusEl = document.getElementById('connection-status');
            const dot = document.querySelector('.status-dot');
            
            const statusConfig = {
                'connected': { text: 'Connected', color: '#10b981' },
                'disconnected': { text: 'Disconnected', color: '#ef4444' },
                'error': { text: 'Connection Error', color: '#f59e0b' },
                'default': { text: 'Connecting...', color: '#64748b' }
            };
            
            const config = statusConfig[status] || statusConfig.default;
            if (statusEl) statusEl.textContent = config.text;
            if (dot) dot.style.background = config.color;
        }
        
        // API Functions
        async function fetchDashboardData() {
            try {
                const response = await fetch('/api/data');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return await response.json();
            } catch (error) {
                console.error('Failed to fetch dashboard data:', error);
                updateConnectionStatus('error');
                return null;
            }
        }
        
        async function fetchPrices() {
            try {
                const response = await fetch('/api/prices');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return await response.json();
            } catch (error) {
                console.error('Failed to fetch prices:', error);
                return null;
            }
        }
        
        async function fetchSignals() {
            try {
                const response = await fetch('/api/signals');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return await response.json();
            } catch (error) {
                console.error('Failed to fetch signals:', error);
                return null;
            }
        }
        
        async function fetchStatus() {
            try {
                const response = await fetch('/api/status');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return await response.json();
            } catch (error) {
                console.error('Failed to fetch status:', error);
                return null;
            }
        }
        
        // Data Update Functions
        async function updateDashboard() {
            try {
                updateConnectionStatus('connected');
                
                // Fetch all data in parallel
                const [dashboardData, prices, signals, status] = await Promise.all([
                    fetchDashboardData(),
                    fetchPrices(),
                    fetchSignals(),
                    fetchStatus()
                ]);
                
                // Use dashboard data if available, otherwise combine individual fetches
                const data = dashboardData || {
                    market_data: prices || {},
                    signals: signals || [],
                    bot_status: status || {},
                    market_summary: {}
                };
                
                currentData = data;
                lastUpdateTime = Date.now();
                
                // Update UI
                updateMarketTable(data.market_data || {});
                updateSignalsList(data.signals || []);
                updateMarketOverview(data.market_summary || {});
                updateBotStatusDetails(data.bot_status || {});
                updateStats(data);
                
                // Update last update time
                document.getElementById('last-update').textContent = new Date().toLocaleTimeString();
                
            } catch (error) {
                console.error('Error updating dashboard:', error);
                updateConnectionStatus('error');
            }
        }
        
        function updateMarketTable(marketData) {
            const tbody = elements.marketTable;
            const loadingEl = elements.loadingElements.market;
            const emptyEl = elements.loadingElements.marketEmpty;
            
            if (!marketData || Object.keys(marketData).length === 0) {
                tbody.innerHTML = '';
                if (loadingEl) loadingEl.style.display = 'none';
                if (emptyEl) emptyEl.style.display = 'block';
                document.getElementById('active-symbols').textContent = '0';
                return;
            }
            
            // Hide loading/empty states
            if (loadingEl) loadingEl.style.display = 'none';
            if (emptyEl) emptyEl.style.display = 'none';
            
            let html = '';
            let activeCount = 0;
            
            Object.entries(marketData).forEach(([symbol, data]) => {
                if (!data.valid) return;
                
                activeCount++;
                const price = data.current_price || 0;
                const change = data.price_change_24h || 0;
                const volume = data.volume_24h || 0;
                
                // Get signal from analysis
                const analysis = currentData.analysis?.[symbol] || {};
                const signal = analysis.signal || 'HOLD';
                
                // Determine CSS classes
                const changeClass = change >= 0 ? 'positive' : 'negative';
                const changeIcon = change >= 0 ? '↗' : '↘';
                const signalClass = signal === 'BUY' ? 'positive' : signal === 'SELL' ? 'negative' : 'neutral';
                
                html += `
                    <tr>
                        <td class="symbol-cell">${symbol}</td>
                        <td>$${formatNumber(price, 2)}</td>
                        <td>
                            <span class="price-change ${changeClass}">
                                ${changeIcon} ${Math.abs(change).toFixed(2)}%
                            </span>
                        </td>
                        <td>${formatVolume(volume)}</td>
                        <td class="${signalClass}" style="font-weight: 600;">${signal}</td>
                    </tr>
                `;
            });
            
            tbody.innerHTML = html || '<tr><td colspan="5" class="empty-state">No market data</td></tr>';
            document.getElementById('active-symbols').textContent = activeCount;
        }
        
        function updateSignalsList(signals) {
            const container = elements.signalsContainer;
            const loadingEl = elements.loadingElements.signals;
            const emptyEl = elements.loadingElements.signalsEmpty;
            const activeContainer = elements.activeSignalsList;
            const activeEmptyEl = elements.loadingElements.activeSignalsEmpty;
            
            if (!signals || signals.length === 0) {
                // Main signals container
                if (loadingEl) loadingEl.style.display = 'none';
                if (emptyEl) emptyEl.style.display = 'block';
                if (container) container.innerHTML = '';
                
                // Active signals panel
                if (activeContainer) activeContainer.innerHTML = '';
                if (activeEmptyEl) activeEmptyEl.style.display = 'block';
                
                document.getElementById('total-signals').textContent = '0';
                return;
            }
            
            // Hide loading/empty states
            if (loadingEl) loadingEl.style.display = 'none';
            if (emptyEl) emptyEl.style.display = 'none';
            if (activeEmptyEl) activeEmptyEl.style.display = 'none';
            
            // Update total signals count
            document.getElementById('total-signals').textContent = signals.length;
            
            // Sort signals by timestamp (newest first)
            const sortedSignals = [...signals].sort((a, b) => 
                new Date(b.timestamp || 0) - new Date(a.timestamp || 0)
            );
            
            // Update main signals container (show all)
            if (container) {
                let html = '';
                sortedSignals.slice(0, 10).forEach(signal => {
                    html += createSignalCard(signal);
                });
                container.innerHTML = html;
            }
            
            // Update active signals panel (show only BUY/SELL)
            if (activeContainer) {
                const activeSignals = sortedSignals.filter(s => 
                    s.action === 'BUY' || s.action === 'SELL'
                ).slice(0, 5);
                
                if (activeSignals.length > 0) {
                    let html = '';
                    activeSignals.forEach(signal => {
                        html += createSignalCard(signal, true);
                    });
                    activeContainer.innerHTML = html;
                } else {
                    activeContainer.innerHTML = '';
                    if (activeEmptyEl) activeEmptyEl.style.display = 'block';
                }
            }
        }
        
        function createSignalCard(signal, compact = false) {
            const symbol = signal.symbol || '';
            const action = signal.action || 'HOLD';
            const price = signal.price || 0;
            const confidence = signal.confidence || 0;
            const reasons = signal.reasons || [];
            const timestamp = signal.timestamp ? new Date(signal.timestamp).toLocaleTimeString() : 'Just now';
            
            const confidenceClass = confidence >= 0.7 ? 'high' : confidence >= 0.5 ? 'medium' : 'low';
            const confidencePercent = Math.round(confidence * 100);
            
            if (compact) {
                return `
                    <div class="signal-card ${action.toLowerCase()}">
                        <div class="signal-header">
                            <div class="signal-symbol">${symbol}</div>
                            <div class="signal-action ${action.toLowerCase()}">${action}</div>
                        </div>
                        <div class="signal-details">
                            <div>$${formatNumber(price, 2)}</div>
                            <div>${confidencePercent}%</div>
                        </div>
                    </div>
                `;
            }
            
            return `
                <div class="signal-card ${action.toLowerCase()}">
                    <div class="signal-header">
                        <div class="signal-symbol">${symbol}</div>
                        <div class="signal-action ${action.toLowerCase()}">${action}</div>
                    </div>
                    <div class="signal-details">
                        <div>Price: $${formatNumber(price, 2)}</div>
                        <div>Confidence: ${confidencePercent}%</div>
                    </div>
                    ${confidence > 0 ? `
                        <div class="confidence-meter">
                            <div class="confidence-fill ${confidenceClass}" style="width: ${confidencePercent}%"></div>
                        </div>
                    ` : ''}
                    ${reasons.length > 0 ? `
                        <div style="font-size: 0.85rem; color: #94a3b8; margin-top: 8px;">
                            ${reasons.slice(0, 2).join(' • ')}
                        </div>
                    ` : ''}
                    <div style="font-size: 0.75rem; color: #64748b; margin-top: 8px;">
                        ${timestamp}
                    </div>
                </div>
            `;
        }
        
        function updateMarketOverview(summary) {
            const container = elements.marketOverview;
            const loadingEl = elements.loadingElements.overview;
            
            if (!summary || Object.keys(summary).length === 0) {
                if (loadingEl) loadingEl.style.display = 'block';
                if (container) container.innerHTML = '';
                return;
            }
            
            // Hide loading
            if (loadingEl) loadingEl.style.display = 'none';
            
            const bullish = summary.bullish_percentage || 0;
            const bearish = summary.bearish_percentage || 0;
            
            // Update sentiment in stats bar
            const sentimentEl = document.getElementById('market-sentiment');
            if (sentimentEl) {
                if (bullish > 60) {
                    sentimentEl.textContent = '🐂 Bullish';
                    sentimentEl.className = 'stat-value positive';
                } else if (bearish > 60) {
                    sentimentEl.textContent = '🐻 Bearish';
                    sentimentEl.className = 'stat-value negative';
                } else {
                    sentimentEl.textContent = '⚖️ Neutral';
                    sentimentEl.className = 'stat-value neutral';
                }
            }
            
            let html = `
                <div style="margin-bottom: 25px;">
                    <div style="color: #94a3b8; font-size: 0.9rem; margin-bottom: 10px;">Market Sentiment</div>
                    <div class="sentiment-bar">
                        <div class="sentiment-track">
                            <div class="sentiment-bullish" style="width: ${bullish}%"></div>
                            <div class="sentiment-bearish" style="width: ${bearish}%; margin-left: ${bullish}%"></div>
                        </div>
                    </div>
                    <div class="sentiment-labels">
                        <div>Bullish: ${bullish.toFixed(0)}%</div>
                        <div>Bearish: ${bearish.toFixed(0)}%</div>
                    </div>
                </div>
            `;
            
            // Top gainers
            const topGainers = summary.top_gainers || [];
            if (topGainers.length > 0) {
                html += `
                    <div>
                        <div style="color: #94a3b8; font-size: 0.9rem; margin-bottom: 15px;">📈 Top Gainers</div>
                `;
                
                topGainers.slice(0, 5).forEach(gainer => {
                    const symbol = gainer.symbol || '';
                    const change = gainer.change || 0;
                    
                    html += `
                        <div class="gainer-item">
                            <div class="gainer-symbol">${symbol}</div>
                            <div class="gainer-change positive">+${change.toFixed(2)}%</div>
                        </div>
                    `;
                });
                
                html += '</div>';
            }
            
            if (container) container.innerHTML = html;
        }
        
        function updateBotStatusDetails(status) {
            const container = elements.botStatusDetails;
            const loadingEl = elements.loadingElements.status;
            
            if (!status || Object.keys(status).length === 0) {
                if (loadingEl) loadingEl.style.display = 'block';
                if (container) container.innerHTML = '';
                return;
            }
            
            // Hide loading
            if (loadingEl) loadingEl.style.display = 'none';
            
            const uptime = status.uptime || 0;
            const hours = Math.floor(uptime / 3600);
            const minutes = Math.floor((uptime % 3600) / 60);
            const seconds = Math.floor(uptime % 60);
            
            const html = `
                <div class="status-item">
                    <div class="status-label">Status</div>
                    <div class="status-value ${status.running ? 'running' : 'stopped'}">
                        ${status.running ? '🟢 Running' : '🔴 Stopped'}
                    </div>
                </div>
                <div class="status-item">
                    <div class="status-label">Uptime</div>
                    <div class="status-value">${formatTime(hours)}:${formatTime(minutes)}:${formatTime(seconds)}</div>
                </div>
                <div class="status-item">
                    <div class="status-label">Exchange</div>
                    <div class="status-value">${status.exchange || 'Unknown'}</div>
                </div>
                <div class="status-item">
                    <div class="status-label">Cycles</div>
                    <div class="status-value">${status.cycle_count || 0}</div>
                </div>
                <div class="status-item">
                    <div class="status-label">Last Update</div>
                    <div class="status-value">${status.last_update ? new Date(status.last_update).toLocaleTimeString() : 'Never'}</div>
                </div>
            `;
            
            if (container) container.innerHTML = html;
        }
        
        function updateStats(data) {
            // Update bot uptime
            if (data.bot_status && data.bot_status.uptime) {
                const uptime = data.bot_status.uptime;
                const hours = Math.floor(uptime / 3600);
                const minutes = Math.floor((uptime % 3600) / 60);
                const seconds = Math.floor(uptime % 60);
                document.getElementById('bot-uptime').textContent = 
                    `${formatTime(hours)}:${formatTime(minutes)}:${formatTime(seconds)}`;
            }
            
            // Update exchange name
            if (data.bot_status && data.bot_status.exchange) {
                document.getElementById('exchange-name').textContent = data.bot_status.exchange;
            }
            
            // Update server info
            const now = Date.now();
            const serverUptime = data.bot_status?.uptime || 0;
            document.getElementById('server-uptime').textContent = 
                formatDuration(serverUptime);
        }
        
        // Utility Functions
        function formatNumber(num, decimals = 2) {
            if (num === null || num === undefined) return '0.00';
            return num.toLocaleString('en-US', {
                minimumFractionDigits: decimals,
                maximumFractionDigits: decimals
            });
        }
        
        function formatVolume(volume) {
            if (volume >= 1e9) return (volume / 1e9).toFixed(1) + 'B';
            if (volume >= 1e6) return (volume / 1e6).toFixed(1) + 'M';
            if (volume >= 1e3) return (volume / 1e3).toFixed(1) + 'K';
            return volume.toFixed(0);
        }
        
        function formatTime(value) {
            return value.toString().padStart(2, '0');
        }
        
        function formatDuration(seconds) {
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            const secs = Math.floor(seconds % 60);
            return `${formatTime(hours)}:${formatTime(minutes)}:${formatTime(secs)}`;
        }
        
        // Initialize dashboard
        function initDashboard() {
            // Set port display
            document.getElementById('dashboard-port').textContent = 
                window.location.port || '5005';
            
            // Initial data load
            updateDashboard();
            
            // Set up auto-refresh
            refreshInterval = setInterval(updateDashboard, 3000);
            
            // Set up connection monitoring
            setInterval(() => {
                const timeSinceUpdate = Date.now() - lastUpdateTime;
                if (timeSinceUpdate > 10000) { // 10 seconds without update
                    updateConnectionStatus('disconnected');
                }
            }, 5000);
            
            // Handle page visibility
            document.addEventListener('visibilitychange', () => {
                if (!document.hidden) {
                    updateDashboard();
                }
            });
        }
        
        // Start everything when page loads
        document.addEventListener('DOMContentLoaded', initDashboard);
        
        // Clean up on page unload
        window.addEventListener('beforeunload', () => {
            if (refreshInterval) {
                clearInterval(refreshInterval);
            }
        });
    </script>
</body>
</html>
"""

# ============================================================================
# DASHBOARD SERVER CLASS - SIMPLE AND RELIABLE
# ============================================================================

class DashboardServer:
    """Simple dashboard server without SocketIO - Pure REST API"""
    
    def __init__(
        self,
        config: Dict[str, Any],
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize dashboard server
        
        Args:
            config: Configuration dictionary
            logger: Optional logger instance
        """
        # Store configuration
        self.config = config if isinstance(config, dict) else {}
        
        # Setup logger
        self.logger = logger or self._setup_default_logger()
        
        # Initialize data storage
        self.data = {
            'market_data': {},
            'analysis': {},
            'signals': [],
            'market_summary': {
                'active_symbols': 0,
                'total_signals': 0,
                'bullish_percentage': 0,
                'bearish_percentage': 0,
                'top_gainers': [],
                'timestamp': datetime.now().isoformat()
            },
            'bot_status': {
                'running': False,
                'uptime': 0,
                'last_update': None,
                'exchange': self.config.get('exchange', 'Unknown'),
                'cycle_count': 0,
                'start_time': None
            }
        }
        
        # Check if Flask is available
        if not FLASK_AVAILABLE:
            self.logger.error("Flask not available. Dashboard cannot run.")
            self.flask_available = False
            return
        
        # Initialize Flask app
        self.app = Flask(__name__)
        CORS(self.app)
        
        # Server state
        self.server_thread = None
        self.is_running = False
        self.flask_available = True
        self.start_time = None
        
        # Setup routes
        self._setup_routes()
        
        self.logger.info(f"✅ Simple Dashboard server initialized (Port: {self.config.get('port', 5005)})")
    
    def _setup_default_logger(self) -> logging.Logger:
        """Setup a default logger if none provided"""
        logger = logging.getLogger('DashboardServer')
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            console_handler = logging.StreamHandler()
            console_format = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%H:%M:%S'
            )
            console_handler.setFormatter(console_format)
            logger.addHandler(console_handler)
        
        return logger
    
    def _setup_routes(self):
        """Setup all Flask routes"""
        
        @self.app.route('/')
        def index():
            """Main dashboard page"""
            return render_template_string(HTML_TEMPLATE)
        
        @self.app.route('/api/data')
        def get_data():
            """Get complete dashboard data"""
            return jsonify(self.data)
        
        @self.app.route('/api/prices')
        def get_prices():
            """Get current prices"""
            prices = {}
            for symbol, data in self.data.get('market_data', {}).items():
                if data.get('valid', False):
                    prices[symbol] = {
                        'price': data.get('current_price', 0),
                        'change': data.get('price_change_24h', 0),
                        'volume': data.get('volume_24h', 0),
                        'timestamp': datetime.now().isoformat()
                    }
            return jsonify(prices)
        
        @self.app.route('/api/signals')
        def get_signals():
            """Get current signals"""
            return jsonify(self.data.get('signals', []))
        
        @self.app.route('/api/status')
        def get_status():
            """Get bot status"""
            return jsonify(self.data.get('bot_status', {}))
        
        @self.app.route('/api/health')
        def health_check():
            """Health check endpoint"""
            return jsonify({
                'status': 'healthy',
                'timestamp': datetime.now().isoformat(),
                'uptime': self.data['bot_status'].get('uptime', 0),
                'active_symbols': self.data['market_summary']['active_symbols'],
                'total_signals': len(self.data['signals'])
            })
        
        @self.app.route('/api/update', methods=['POST'])
        def update_data():
            """Update data endpoint (for bot to push updates)"""
            try:
                data = request.get_json()
                if not data:
                    return jsonify({'error': 'No data provided'}), 400
                
                # Process update
                symbol = data.get('symbol')
                if symbol:
                    # Update market data
                    price_data = {
                        'current_price': data.get('price', 0),
                        'price_change_24h': data.get('change', 0),
                        'volume_24h': data.get('volume', 0),
                        'valid': True
                    }
                    self.update_market_data(symbol, price_data)
                    
                    # Update analysis if provided
                    if 'analysis' in data:
                        self.update_analysis(symbol, data['analysis'])
                
                return jsonify({'success': True})
            except Exception as e:
                return jsonify({'error': str(e)}), 500
    
    # ==================== PUBLIC METHODS ====================
    
    def run(self):
        """
        Run the dashboard server (compatibility method)
        
        Returns:
            bool: True if server started successfully
        """
        return self.start()
    
    def start(self):
        """Start the dashboard server"""
        if not self.flask_available:
            self.logger.error("Cannot start dashboard: Flask not available")
            return False
        
        try:
            port = self.config.get('port', 5005)
            host = self.config.get('host', '0.0.0.0')
            debug = self.config.get('debug', False)
            
            def run_server():
                self.logger.info(f"🚀 Starting dashboard server on http://{host}:{port}")
                self.app.run(
                    host=host,
                    port=port,
                    debug=debug,
                    use_reloader=False,
                    threaded=True
                )
            
            # Start server in a separate thread
            self.server_thread = threading.Thread(target=run_server, daemon=True)
            self.server_thread.start()
            
            # Wait for server to start
            time.sleep(2)
            self.is_running = True
            self.start_time = datetime.now()
            
            # Update bot status
            self.data['bot_status'].update({
                'running': True,
                'uptime': 0,
                'exchange': self.config.get('exchange', 'Unknown'),
                'start_time': datetime.now().isoformat(),
                'last_update': datetime.now().isoformat()
            })
            
            # Start background task to update uptime
            self._start_background_tasks()
            
            self.logger.info(f"✅ Dashboard server started successfully on port {port}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to start dashboard server: {e}")
            self.logger.debug(traceback.format_exc())
            return False
    
    def stop(self):
        """Stop the dashboard server"""
        if self.is_running:
            try:
                self.is_running = False
                self.data['bot_status']['running'] = False
                self.data['bot_status']['last_update'] = datetime.now().isoformat()
                self.logger.info("🛑 Dashboard server stopped")
            except Exception as e:
                self.logger.error(f"Error stopping dashboard server: {e}")
    
    def update_data(self, *args, **kwargs):
        """
        Universal update method for compatibility with run_fix.py
        
        Handles: update_data(symbol, data_dict)
        """
        try:
            # Extract parameters
            symbol = None
            data_dict = {}
            
            if len(args) >= 1:
                if isinstance(args[0], str):
                    symbol = args[0]
                    if len(args) >= 2 and isinstance(args[1], dict):
                        data_dict = args[1]
                    elif kwargs:
                        data_dict = kwargs
                elif isinstance(args[0], dict):
                    data_dict = args[0]
                    symbol = data_dict.get('symbol')
            
            # If symbol not found, check kwargs
            if not symbol and 'symbol' in kwargs:
                symbol = kwargs['symbol']
                data_dict = kwargs
            
            # Validate
            if not symbol:
                self.logger.warning("No symbol provided to update_data")
                return
            
            # Process the data
            self._process_update(symbol, data_dict)
            
            self.logger.debug(f"Updated data for {symbol}")
            
        except Exception as e:
            self.logger.error(f"Error in update_data: {e}")
            self.logger.debug(traceback.format_exc())
    
    def _process_update(self, symbol: str, data: Dict[str, Any]):
        """Process a single data update"""
        # Format symbol
        symbol = str(symbol).replace('/', '').upper()
        
        # Extract price data
        price_data = {
            'current_price': data.get('price') or data.get('current_price') or 0,
            'price_change_24h': data.get('change') or data.get('price_change_24h') or 0,
            'volume_24h': data.get('volume') or data.get('volume_24h') or 0,
            'valid': True,
            'last_updated': datetime.now().isoformat()
        }
        
        # Update market data
        self.update_market_data(symbol, price_data)
        
        # Extract and update analysis data
        analysis_data = {}
        if 'rsi' in data:
            analysis_data['indicators'] = {'rsi': data['rsi']}
        if 'trend' in data:
            analysis_data['trend'] = data['trend']
        if 'signal' in data:
            analysis_data['signal'] = data['signal']
        
        if analysis_data:
            self.update_analysis(symbol, analysis_data)
        
        # Auto-create signal if conditions met
        if 'signal' in data and data['signal'] in ['BUY', 'SELL']:
            signal_conf = data.get('confidence', 0.7)
            if signal_conf > 0.6:  # Only create signals with decent confidence
                self.add_signal({
                    'symbol': symbol,
                    'action': data['signal'],
                    'price': price_data['current_price'],
                    'confidence': signal_conf,
                    'reasons': ['Auto-generated from analysis']
                })
    
    def update_market_data(self, symbol: str, data: Dict[str, Any]):
        """Update market data for a symbol"""
        try:
            symbol = str(symbol).replace('/', '').upper()
            
            # Initialize if not exists
            if symbol not in self.data['market_data']:
                self.data['market_data'][symbol] = {
                    'valid': False,
                    'last_updated': None
                }
            
            # Update data
            self.data['market_data'][symbol].update({
                **data,
                'valid': True,
                'last_updated': datetime.now().isoformat()
            })
            
            # Update summary
            self._update_market_summary()
            
        except Exception as e:
            self.logger.error(f"Error updating market data for {symbol}: {e}")
    
    def update_analysis(self, symbol: str, analysis: Dict[str, Any]):
        """Update analysis for a symbol"""
        try:
            symbol = str(symbol).replace('/', '').upper()
            
            if symbol not in self.data['analysis']:
                self.data['analysis'][symbol] = {}
            
            self.data['analysis'][symbol].update({
                **analysis,
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            self.logger.error(f"Error updating analysis for {symbol}: {e}")
    
    def add_signal(self, signal: Dict[str, Any]):
        """Add a trading signal"""
        try:
            if 'symbol' not in signal or 'action' not in signal:
                return
            
            # Add required fields
            signal['symbol'] = str(signal['symbol']).replace('/', '').upper()
            signal['timestamp'] = signal.get('timestamp', datetime.now().isoformat())
            signal['confidence'] = signal.get('confidence', 0.5)
            
            # Add to list
            self.data['signals'].append(signal)
            
            # Keep only last 50 signals
            if len(self.data['signals']) > 50:
                self.data['signals'] = self.data['signals'][-50:]
            
            # Update summary
            self._update_market_summary()
            
            self.logger.info(f"Signal: {signal['symbol']} - {signal['action']}")
            
        except Exception as e:
            self.logger.error(f"Error adding signal: {e}")
    
    def update_bot_status(self, status: Dict[str, Any]):
        """Update bot status"""
        try:
            self.data['bot_status'].update({
                **status,
                'last_update': datetime.now().isoformat()
            })
        except Exception as e:
            self.logger.error(f"Error updating bot status: {e}")
    
    def _update_market_summary(self):
        """Update market summary statistics"""
        try:
            # Count active symbols
            active_symbols = sum(1 for data in self.data['market_data'].values() 
                               if data.get('valid', False))
            
            # Count signals
            total_signals = len(self.data['signals'])
            
            # Calculate sentiment from analysis
            bullish_count = 0
            bearish_count = 0
            total_analysis = 0
            
            for symbol, analysis in self.data['analysis'].items():
                trend = analysis.get('trend', 'neutral')
                if isinstance(trend, str):
                    if 'bull' in trend.lower():
                        bullish_count += 1
                    elif 'bear' in trend.lower():
                        bearish_count += 1
                total_analysis += 1
            
            # Calculate percentages
            if total_analysis > 0:
                bullish_percentage = (bullish_count / total_analysis) * 100
                bearish_percentage = (bearish_count / total_analysis) * 100
            else:
                bullish_percentage = 50
                bearish_percentage = 50
            
            # Find top gainers
            top_gainers = []
            for symbol, data in self.data['market_data'].items():
                if data.get('valid', False) and data.get('price_change_24h', 0) > 0:
                    top_gainers.append({
                        'symbol': symbol,
                        'change': data.get('price_change_24h', 0)
                    })
            
            # Sort and limit
            top_gainers.sort(key=lambda x: x['change'], reverse=True)
            top_gainers = top_gainers[:5]
            
            # Update summary
            self.data['market_summary'] = {
                'active_symbols': active_symbols,
                'total_signals': total_signals,
                'bullish_percentage': bullish_percentage,
                'bearish_percentage': bearish_percentage,
                'top_gainers': top_gainers,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error updating market summary: {e}")
    
    def _start_background_tasks(self):
        """Start background tasks"""
        
        def update_uptime():
            while self.is_running:
                try:
                    if self.start_time:
                        uptime = (datetime.now() - self.start_time).total_seconds()
                        self.data['bot_status']['uptime'] = int(uptime)
                    
                    time.sleep(1)
                except Exception as e:
                    self.logger.error(f"Error in uptime task: {e}")
                    time.sleep(5)
        
        # Start thread
        threading.Thread(target=update_uptime, daemon=True).start()
    
    def get_data_summary(self) -> Dict[str, Any]:
        """Get data summary"""
        return {
            'active_symbols': self.data['market_summary']['active_symbols'],
            'total_signals': len(self.data['signals']),
            'bot_status': self.data['bot_status']['running'],
            'market_sentiment': self.data['market_summary']['bullish_percentage']
        }

