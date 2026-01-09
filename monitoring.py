"""
Green Giggle Network - Monitoring & Analytics Dashboard
Real-time metrics, logging, and performance monitoring
"""

import time
import json
import threading
import logging
from datetime import datetime, timedelta
from collections import deque
from typing import Dict, List, Deque
import requests
from flask import Flask, render_template_string, jsonify
from dataclasses import dataclass, asdict
import psutil
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class MetricSnapshot:
    """Single metric snapshot"""
    timestamp: float
    blocks: int
    difficulty: int
    pending_txs: int
    peers: int
    total_supply: float
    cpu_percent: float
    memory_percent: float
    disk_usage: float

class BlockchainMonitor:
    """Monitor blockchain node metrics"""
    
    def __init__(self, node_url: str = "http://localhost:5000", history_size: int = 100):
        self.node_url = node_url
        self.metrics_history: Deque[MetricSnapshot] = deque(maxlen=history_size)
        self.alerts: List[Dict] = []
        self.is_monitoring = False
        self.monitor_thread = None
        
        # Alert thresholds
        self.thresholds = {
            'cpu_percent': 80.0,
            'memory_percent': 85.0,
            'disk_usage': 90.0,
            'pending_txs': 1000,
            'block_time': 60.0  # seconds
        }
        
        # Performance stats
        self.last_block_time = None
        self.last_block_index = 0
        self.block_times: Deque[float] = deque(maxlen=50)
        
    def collect_metrics(self) -> MetricSnapshot:
        """Collect current metrics"""
        try:
            # Get blockchain stats
            response = requests.get(f"{self.node_url}/stats", timeout=5)
            stats = response.json()
            
            # Get system stats
            cpu = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory().percent
            disk = psutil.disk_usage('/').percent
            
            snapshot = MetricSnapshot(
                timestamp=time.time(),
                blocks=stats.get('blocks', 0),
                difficulty=stats.get('difficulty', 0),
                pending_txs=stats.get('pending_transactions', 0),
                peers=stats.get('peers', 0),
                total_supply=stats.get('total_supply', 0),
                cpu_percent=cpu,
                memory_percent=memory,
                disk_usage=disk
            )
            
            # Check for new blocks
            if snapshot.blocks > self.last_block_index:
                if self.last_block_time:
                    block_time = time.time() - self.last_block_time
                    self.block_times.append(block_time)
                    
                    if block_time > self.thresholds['block_time']:
                        self.add_alert('warning', f'Slow block time: {block_time:.1f}s')
                
                self.last_block_time = time.time()
                self.last_block_index = snapshot.blocks
            
            # Check thresholds
            self.check_thresholds(snapshot)
            
            return snapshot
            
        except Exception as e:
            logger.error(f"Failed to collect metrics: {e}")
            return None
    
    def check_thresholds(self, snapshot: MetricSnapshot):
        """Check if metrics exceed thresholds"""
        if snapshot.cpu_percent > self.thresholds['cpu_percent']:
            self.add_alert('critical', f'High CPU usage: {snapshot.cpu_percent:.1f}%')
        
        if snapshot.memory_percent > self.thresholds['memory_percent']:
            self.add_alert('critical', f'High memory usage: {snapshot.memory_percent:.1f}%')
        
        if snapshot.disk_usage > self.thresholds['disk_usage']:
            self.add_alert('critical', f'High disk usage: {snapshot.disk_usage:.1f}%')
        
        if snapshot.pending_txs > self.thresholds['pending_txs']:
            self.add_alert('warning', f'Large mempool: {snapshot.pending_txs} pending transactions')
    
    def add_alert(self, severity: str, message: str):
        """Add alert"""
        alert = {
            'timestamp': datetime.now().isoformat(),
            'severity': severity,
            'message': message
        }
        
        # Don't duplicate recent alerts
        recent = [a for a in self.alerts[-10:] if a['message'] == message]
        if not recent:
            self.alerts.append(alert)
            logger.warning(f"ALERT [{severity}]: {message}")
    
    def start_monitoring(self, interval: int = 10):
        """Start monitoring loop"""
        self.is_monitoring = True
        
        def monitor_loop():
            logger.info("🔍 Monitoring started")
            
            while self.is_monitoring:
                snapshot = self.collect_metrics()
                if snapshot:
                    self.metrics_history.append(snapshot)
                time.sleep(interval)
            
            logger.info("🔍 Monitoring stopped")
        
        self.monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def stop_monitoring(self):
        """Stop monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
    
    def get_statistics(self) -> Dict:
        """Get aggregated statistics"""
        if not self.metrics_history:
            return {}
        
        recent = list(self.metrics_history)[-20:]
        
        avg_block_time = sum(self.block_times) / len(self.block_times) if self.block_times else 0
        
        return {
            'current': asdict(recent[-1]),
            'averages': {
                'cpu_percent': sum(m.cpu_percent for m in recent) / len(recent),
                'memory_percent': sum(m.memory_percent for m in recent) / len(recent),
                'pending_txs': sum(m.pending_txs for m in recent) / len(recent),
            },
            'performance': {
                'avg_block_time': avg_block_time,
                'blocks_per_hour': 3600 / avg_block_time if avg_block_time > 0 else 0,
                'total_blocks': recent[-1].blocks,
                'total_supply': recent[-1].total_supply
            },
            'alerts': {
                'total': len(self.alerts),
                'critical': len([a for a in self.alerts if a['severity'] == 'critical']),
                'warning': len([a for a in self.alerts if a['severity'] == 'warning']),
                'recent': self.alerts[-10:]
            }
        }
    
    def get_time_series(self, metric: str, duration: int = 300) -> Dict:
        """Get time series data for a metric"""
        cutoff = time.time() - duration
        data = [m for m in self.metrics_history if m.timestamp > cutoff]
        
        return {
            'timestamps': [datetime.fromtimestamp(m.timestamp).strftime('%H:%M:%S') 
                          for m in data],
            'values': [getattr(m, metric) for m in data]
        }
    
    def export_metrics(self, filename: str = None):
        """Export metrics to JSON"""
        if not filename:
            filename = f"metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        data = {
            'export_time': datetime.now().isoformat(),
            'node_url': self.node_url,
            'metrics': [asdict(m) for m in self.metrics_history],
            'alerts': self.alerts,
            'statistics': self.get_statistics()
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"📊 Metrics exported to {filename}")
        return filename


# Monitoring Dashboard HTML
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Blockchain Monitoring Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        .gradient-bg { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }
        .glass { 
            background: rgba(255, 255, 255, 0.1);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        .alert-critical { border-left: 4px solid #ef4444; }
        .alert-warning { border-left: 4px solid #f59e0b; }
        .alert-info { border-left: 4px solid #3b82f6; }
    </style>
</head>
<body class="bg-gray-900 text-white min-h-screen">
    <nav class="gradient-bg shadow-lg p-4">
        <div class="max-w-7xl mx-auto">
            <h1 class="text-2xl font-bold">📊 Blockchain Monitoring Dashboard</h1>
        </div>
    </nav>

    <div class="max-w-7xl mx-auto p-6">
        <!-- Status Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <div class="glass rounded-lg p-4">
                <div class="text-gray-400 text-sm">Node Status</div>
                <div id="nodeStatus" class="text-2xl font-bold mt-2">●</div>
            </div>
            <div class="glass rounded-lg p-4">
                <div class="text-gray-400 text-sm">Blocks</div>
                <div id="blocks" class="text-2xl font-bold mt-2">-</div>
            </div>
            <div class="glass rounded-lg p-4">
                <div class="text-gray-400 text-sm">Avg Block Time</div>
                <div id="blockTime" class="text-2xl font-bold mt-2">-</div>
            </div>
            <div class="glass rounded-lg p-4">
                <div class="text-gray-400 text-sm">Active Alerts</div>
                <div id="alerts" class="text-2xl font-bold mt-2">-</div>
            </div>
        </div>

        <!-- Charts -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
            <div class="glass rounded-lg p-6">
                <h3 class="text-lg font-bold mb-4">System Resources</h3>
                <canvas id="resourceChart" height="200"></canvas>
            </div>
            <div class="glass rounded-lg p-6">
                <h3 class="text-lg font-bold mb-4">Blockchain Metrics</h3>
                <canvas id="blockchainChart" height="200"></canvas>
            </div>
        </div>

        <!-- Performance Stats -->
        <div class="glass rounded-lg p-6 mb-6">
            <h3 class="text-lg font-bold mb-4">Performance Statistics</h3>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div>
                    <div class="text-gray-400 text-sm">CPU Usage</div>
                    <div id="cpuUsage" class="text-xl font-bold">-</div>
                </div>
                <div>
                    <div class="text-gray-400 text-sm">Memory Usage</div>
                    <div id="memUsage" class="text-xl font-bold">-</div>
                </div>
                <div>
                    <div class="text-gray-400 text-sm">Pending TXs</div>
                    <div id="pendingTxs" class="text-xl font-bold">-</div>
                </div>
                <div>
                    <div class="text-gray-400 text-sm">Blocks/Hour</div>
                    <div id="blocksPerHour" class="text-xl font-bold">-</div>
                </div>
            </div>
        </div>

        <!-- Recent Alerts -->
        <div class="glass rounded-lg p-6">
            <h3 class="text-lg font-bold mb-4">Recent Alerts</h3>
            <div id="alertsList" class="space-y-2">
                <p class="text-gray-400">No alerts</p>
            </div>
        </div>
    </div>

    <script>
        let resourceChart, blockchainChart;
        
        function initCharts() {
            const chartOptions = {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: 'white' } } },
                scales: {
                    y: { 
                        beginAtZero: true,
                        grid: { color: 'rgba(255,255,255,0.1)' },
                        ticks: { color: 'white' }
                    },
                    x: {
                        grid: { color: 'rgba(255,255,255,0.1)' },
                        ticks: { color: 'white' }
                    }
                }
            };

            resourceChart = new Chart(document.getElementById('resourceChart'), {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'CPU %',
                            data: [],
                            borderColor: '#ef4444',
                            backgroundColor: 'rgba(239, 68, 68, 0.1)'
                        },
                        {
                            label: 'Memory %',
                            data: [],
                            borderColor: '#3b82f6',
                            backgroundColor: 'rgba(59, 130, 246, 0.1)'
                        }
                    ]
                },
                options: chartOptions
            });

            blockchainChart = new Chart(document.getElementById('blockchainChart'), {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'Blocks',
                            data: [],
                            borderColor: '#10b981',
                            backgroundColor: 'rgba(16, 185, 129, 0.1)'
                        },
                        {
                            label: 'Pending TXs',
                            data: [],
                            borderColor: '#f59e0b',
                            backgroundColor: 'rgba(245, 158, 11, 0.1)'
                        }
                    ]
                },
                options: chartOptions
            });
        }

        async function updateDashboard() {
            try {
                const response = await fetch('/api/metrics');
                const data = await response.json();

                // Update status cards
                document.getElementById('nodeStatus').innerHTML = 
                    '<span class="text-green-400">● Online</span>';
                document.getElementById('blocks').textContent = 
                    data.performance.total_blocks;
                document.getElementById('blockTime').textContent = 
                    data.performance.avg_block_time.toFixed(1) + 's';
                document.getElementById('alerts').textContent = 
                    data.alerts.total;

                // Update performance stats
                document.getElementById('cpuUsage').textContent = 
                    data.averages.cpu_percent.toFixed(1) + '%';
                document.getElementById('memUsage').textContent = 
                    data.averages.memory_percent.toFixed(1) + '%';
                document.getElementById('pendingTxs').textContent = 
                    Math.round(data.averages.pending_txs);
                document.getElementById('blocksPerHour').textContent = 
                    data.performance.blocks_per_hour.toFixed(1);

                // Update charts
                updateCharts(data);

                // Update alerts
                updateAlerts(data.alerts.recent);
            } catch (error) {
                document.getElementById('nodeStatus').innerHTML = 
                    '<span class="text-red-400">● Offline</span>';
            }
        }

        function updateCharts(data) {
            const time = new Date().toLocaleTimeString();

            // Resource chart
            if (resourceChart.data.labels.length > 20) {
                resourceChart.data.labels.shift();
                resourceChart.data.datasets[0].data.shift();
                resourceChart.data.datasets[1].data.shift();
            }
            resourceChart.data.labels.push(time);
            resourceChart.data.datasets[0].data.push(data.averages.cpu_percent);
            resourceChart.data.datasets[1].data.push(data.averages.memory_percent);
            resourceChart.update();

            // Blockchain chart
            if (blockchainChart.data.labels.length > 20) {
                blockchainChart.data.labels.shift();
                blockchainChart.data.datasets[0].data.shift();
                blockchainChart.data.datasets[1].data.shift();
            }
            blockchainChart.data.labels.push(time);
            blockchainChart.data.datasets[0].data.push(data.performance.total_blocks);
            blockchainChart.data.datasets[1].data.push(data.averages.pending_txs);
            blockchainChart.update();
        }

        function updateAlerts(alerts) {
            if (!alerts || alerts.length === 0) {
                document.getElementById('alertsList').innerHTML = 
                    '<p class="text-gray-400">No recent alerts</p>';
                return;
            }

            const html = alerts.map(alert => `
                <div class="bg-gray-800 rounded p-3 alert-${alert.severity}">
                    <div class="flex justify-between items-start">
                        <div>
                            <span class="font-semibold ${
                                alert.severity === 'critical' ? 'text-red-400' : 'text-yellow-400'
                            }">
                                ${alert.severity.toUpperCase()}
                            </span>
                            <p class="text-sm mt-1">${alert.message}</p>
                        </div>
                        <span class="text-xs text-gray-500">${
                            new Date(alert.timestamp).toLocaleTimeString()
                        }</span>
                    </div>
                </div>
            `).join('');

            document.getElementById('alertsList').innerHTML = html;
        }

        // Initialize
        document.addEventListener('DOMContentLoaded', () => {
            initCharts();
            updateDashboard();
            setInterval(updateDashboard, 5000); // Update every 5s
        });
    </script>
</body>
</html>
"""

# Flask app for monitoring dashboard
def create_monitoring_app(monitor: BlockchainMonitor):
    """Create Flask monitoring app"""
    app = Flask(__name__)
    
    @app.route('/')
    def dashboard():
        return render_template_string(DASHBOARD_HTML)
    
    @app.route('/api/metrics')
    def get_metrics():
        return jsonify(monitor.get_statistics())
    
    @app.route('/api/timeseries/<metric>')
    def get_timeseries(metric):
        return jsonify(monitor.get_time_series(metric))
    
    @app.route('/api/export')
    def export_metrics():
        filename = monitor.export_metrics()
        return jsonify({'filename': filename, 'message': 'Metrics exported'})
    
    return app


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Blockchain Monitoring Dashboard')
    parser.add_argument('--node-url', type=str, default='http://localhost:5000',
                       help='Blockchain node URL')
    parser.add_argument('--port', type=int, default=8080,
                       help='Dashboard port (default: 8080)')
    parser.add_argument('--interval', type=int, default=10,
                       help='Monitoring interval in seconds (default: 10)')
    parser.add_argument('--export', action='store_true',
                       help='Export metrics to JSON and exit')
    
    args = parser.parse_args()
    
    monitor = BlockchainMonitor(args.node_url)
    
    if args.export:
        # Just export metrics
        monitor.start_monitoring(args.interval)
        print("Collecting metrics for 60 seconds...")
        time.sleep(60)
        monitor.stop_monitoring()
        filename = monitor.export_metrics()
        print(f"✅ Metrics exported to {filename}")
    else:
        # Start monitoring and web dashboard
        monitor.start_monitoring(args.interval)
        
        app = create_monitoring_app(monitor)
        
        print("\n" + "="*70)
        print("📊 BLOCKCHAIN MONITORING DASHBOARD")
        print("="*70)
        print(f"Monitoring Node: {args.node_url}")
        print(f"Dashboard URL: http://localhost:{args.port}")
        print(f"Update Interval: {args.interval}s")
        print("="*70 + "\n")
        
        try:
            app.run(host='0.0.0.0', port=args.port, debug=False)
        except KeyboardInterrupt:
            print("\n👋 Stopping monitor...")
            monitor.stop_monitoring()


if __name__ == '__main__':
    main()