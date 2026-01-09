"""
Green Giggle Network - Real Network Deployment
Bootstrap nodes, peer discovery, and public network support
"""

import socket
import json
import time
import threading
import requests
import logging
from typing import Set, List, Dict, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import hashlib
import random

logger = logging.getLogger(__name__)

# ===== Bootstrap & Seed Nodes =====
BOOTSTRAP_NODES = [
    # Add your public bootstrap nodes here
    "bootstrap1.greengiggle.network:5000",
    "bootstrap2.greengiggle.network:5000",
    # For local testing:
    "localhost:5000",
        "nyc-bootstrap.greengiggle.network:5000",
    "lon-bootstrap.greengiggle.network:5000",
    "sgp-bootstrap.greengiggle.network:5000",
]

# DNS Seeds (domain names that return node IPs)
DNS_SEEDS = [
    "seed.greengiggle.network",
    "seed-us.greengiggle.network",
    "seed-eu.greengiggle.network",
]

# ===== Peer Discovery =====
class PeerDiscovery:
    """Advanced peer discovery system"""
    
    def __init__(self, node_host: str, node_port: int):
        self.node_host = node_host
        self.node_port = node_port
        self.peers: Set[str] = set()
        self.banned_peers: Set[str] = set()
        self.peer_info: Dict[str, Dict] = {}
        self.discovery_running = False
        
        # Configuration
        self.max_peers = 50
        self.min_peers = 8
        self.peer_timeout = 30
        self.discovery_interval = 60
        
    def get_external_ip(self) -> str:
        """Get external IP address"""
        try:
            # Try multiple services
            services = [
                'https://api.ipify.org?format=json',
                'https://ifconfig.me/ip',
                'https://icanhazip.com'
            ]
            
            for service in services:
                try:
                    response = requests.get(service, timeout=5)
                    if 'json' in service:
                        return response.json()['ip']
                    else:
                        return response.text.strip()
                except:
                    continue
                    
            # Fallback to local IP
            return self.get_local_ip()
        except Exception as e:
            logger.error(f"Failed to get external IP: {e}")
            return self.get_local_ip()
    
    def get_local_ip(self) -> str:
        """Get local IP address"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"
    
    def get_my_address(self) -> str:
        """Get this node's address"""
        if self.node_host == "0.0.0.0":
            ip = self.get_external_ip()
        else:
            ip = self.node_host
        return f"{ip}:{self.node_port}"
    
    def resolve_dns_seeds(self) -> List[str]:
        """Resolve DNS seeds to get peer IPs"""
        peers = []
        
        for seed in DNS_SEEDS:
            try:
                # Resolve domain
                ips = socket.getaddrinfo(seed, None)
                for ip_info in ips:
                    ip = ip_info[4][0]
                    # Assume default port
                    peers.append(f"{ip}:5000")
                    logger.info(f"DNS seed {seed} resolved to {ip}")
            except socket.gaierror:
                logger.debug(f"Could not resolve DNS seed: {seed}")
            except Exception as e:
                logger.error(f"Error resolving DNS seed {seed}: {e}")
        
        return peers
    
    def connect_to_bootstrap(self):
        """Connect to bootstrap nodes"""
        logger.info("Connecting to bootstrap nodes...")
        
        for bootstrap in BOOTSTRAP_NODES:
            try:
                response = requests.get(
                    f"http://{bootstrap}/peers",
                    timeout=5
                )
                
                if response.status_code == 200:
                    data = response.json()
                    bootstrap_peers = data.get('peers', [])
                    
                    for peer in bootstrap_peers:
                        if peer not in self.banned_peers:
                            self.peers.add(peer)
                    
                    logger.info(f"✅ Connected to bootstrap: {bootstrap}")
                    logger.info(f"   Got {len(bootstrap_peers)} peers")
                    
                    # Announce ourselves
                    self.announce_to_peer(bootstrap)
                    
            except Exception as e:
                logger.debug(f"Bootstrap node {bootstrap} unavailable: {e}")
    
    def announce_to_peer(self, peer: str):
        """Announce this node to a peer"""
        try:
            my_address = self.get_my_address()
            
            response = requests.post(
                f"http://{peer}/peers/add",
                json={'peer': my_address},
                timeout=5
            )
            
            if response.status_code == 200:
                logger.info(f"✅ Announced to peer: {peer}")
                return True
        except Exception as e:
            logger.debug(f"Failed to announce to {peer}: {e}")
        
        return False
    
    def discover_peers_from_peers(self):
        """Ask existing peers for their peers"""
        if not self.peers:
            return
        
        # Ask random peers
        sample_size = min(5, len(self.peers))
        sample_peers = random.sample(list(self.peers), sample_size)
        
        for peer in sample_peers:
            try:
                response = requests.get(
                    f"http://{peer}/peers",
                    timeout=5
                )
                
                if response.status_code == 200:
                    data = response.json()
                    peer_list = data.get('peers', [])
                    
                    for new_peer in peer_list:
                        if (new_peer not in self.banned_peers and 
                            new_peer != self.get_my_address() and
                            len(self.peers) < self.max_peers):
                            self.peers.add(new_peer)
                    
                    logger.info(f"Discovered {len(peer_list)} peers from {peer}")
                    
            except Exception as e:
                logger.debug(f"Failed to discover from {peer}: {e}")
    
    def ping_peers(self):
        """Ping all peers to check if they're alive"""
        logger.info(f"Pinging {len(self.peers)} peers...")
        
        dead_peers = set()
        
        for peer in list(self.peers):
            try:
                response = requests.get(
                    f"http://{peer}/health",
                    timeout=3
                )
                
                if response.status_code == 200:
                    # Update peer info
                    self.peer_info[peer] = {
                        'last_seen': time.time(),
                        'status': 'online'
                    }
                else:
                    dead_peers.add(peer)
                    
            except Exception as e:
                logger.debug(f"Peer {peer} unreachable: {e}")
                dead_peers.add(peer)
        
        # Remove dead peers
        for peer in dead_peers:
            self.peers.discard(peer)
            if peer in self.peer_info:
                del self.peer_info[peer]
        
        if dead_peers:
            logger.info(f"Removed {len(dead_peers)} dead peers")
        
        logger.info(f"Active peers: {len(self.peers)}")
    
    def start_discovery(self):
        """Start peer discovery loop"""
        self.discovery_running = True
        
        def discovery_loop():
            logger.info("🔍 Peer discovery started")
            
            # Initial discovery
            self.connect_to_bootstrap()
            
            # Try DNS seeds
            dns_peers = self.resolve_dns_seeds()
            for peer in dns_peers:
                if peer not in self.banned_peers:
                    self.peers.add(peer)
            
            while self.discovery_running:
                try:
                    # Maintain minimum peers
                    if len(self.peers) < self.min_peers:
                        logger.info("Too few peers, reconnecting to bootstrap...")
                        self.connect_to_bootstrap()
                    
                    # Discover new peers
                    self.discover_peers_from_peers()
                    
                    # Ping existing peers
                    self.ping_peers()
                    
                    # Log status
                    logger.info(f"📊 Network Status: {len(self.peers)} peers connected")
                    
                except Exception as e:
                    logger.error(f"Discovery error: {e}")
                
                # Wait before next cycle
                time.sleep(self.discovery_interval)
        
        discovery_thread = threading.Thread(target=discovery_loop, daemon=True)
        discovery_thread.start()
    
    def stop_discovery(self):
        """Stop peer discovery"""
        self.discovery_running = False
        logger.info("🛑 Peer discovery stopped")
    
    def get_peer_list(self) -> List[str]:
        """Get list of active peers"""
        return list(self.peers)
    
    def add_peer(self, peer: str):
        """Manually add a peer"""
        if peer not in self.banned_peers and peer != self.get_my_address():
            self.peers.add(peer)
            logger.info(f"Added peer: {peer}")
    
    def ban_peer(self, peer: str, reason: str = ""):
        """Ban a malicious peer"""
        self.banned_peers.add(peer)
        self.peers.discard(peer)
        logger.warning(f"⛔ Banned peer {peer}: {reason}")

# ===== Network Configuration =====
class NetworkConfig:
    """Network configuration and constants"""
    
    # Network identifiers
    NETWORK_MAGIC = 0xD9B4BEF9  # Network magic bytes
    PROTOCOL_VERSION = 1
    NETWORK_ID = "greengiggle-mainnet"  # or "testnet"
    
    # Port configuration
    DEFAULT_PORT = 5000
    TESTNET_PORT = 15000
    
    # Network limits
    MAX_BLOCK_SIZE = 1024 * 1024  # 1 MB
    MAX_TX_SIZE = 100 * 1024      # 100 KB
    MAX_MESSAGE_SIZE = 2 * 1024 * 1024  # 2 MB
    
    # Timeouts
    CONNECT_TIMEOUT = 10
    READ_TIMEOUT = 30
    PING_INTERVAL = 60
    
    @staticmethod
    def get_network_id() -> str:
        """Get current network identifier"""
        return NetworkConfig.NETWORK_ID
    
    @staticmethod
    def is_testnet() -> bool:
        """Check if running on testnet"""
        return "testnet" in NetworkConfig.NETWORK_ID.lower()

# ===== Public Node Server =====
class PublicNodeServer:
    """Enhanced server for public nodes"""
    
    def __init__(self, blockchain, host: str = "0.0.0.0", port: int = 5000):
        self.blockchain = blockchain
        self.host = host
        self.port = port
        self.discovery = PeerDiscovery(host, port)
        
        # Statistics
        self.stats = {
            'connections': 0,
            'requests': 0,
            'blocks_served': 0,
            'txs_served': 0,
            'start_time': time.time()
        }
    
    def start(self):
        """Start the public node"""
        logger.info(f"🚀 Starting public node on {self.host}:{self.port}")
        
        # Start peer discovery
        self.discovery.start_discovery()
        
        # Print node info
        self.print_node_info()
        
        # Sync with network
        self.sync_with_network()
    
    def print_node_info(self):
        """Print node information"""
        my_address = self.discovery.get_my_address()
        
        print("\n" + "="*70)
        print("🌐 PUBLIC NODE INFORMATION")
        print("="*70)
        print(f"Node Address:    {my_address}")
        print(f"Network:         {NetworkConfig.get_network_id()}")
        print(f"Protocol:        v{NetworkConfig.PROTOCOL_VERSION}")
        print(f"External IP:     {self.discovery.get_external_ip()}")
        print(f"Local IP:        {self.discovery.get_local_ip()}")
        print(f"Listening Port:  {self.port}")
        print("="*70)
        print("\n🔗 Connect to this node:")
        print(f"   --peers {my_address}")
        print("="*70 + "\n")
    
    def sync_with_network(self):
        """Sync blockchain with network"""
        logger.info("🔄 Syncing with network...")
        
        peers = self.discovery.get_peer_list()
        if not peers:
            logger.warning("⚠️  No peers available for sync")
            return
        
        # Try to get chain from peers
        for peer in peers:
            try:
                response = requests.get(f"http://{peer}/chain", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    logger.info(f"Received chain from {peer}: {data['length']} blocks")
                    
                    # Validate and replace if longer
                    # (blockchain.replace_chain would handle this)
                    
                    break
            except Exception as e:
                logger.debug(f"Failed to sync with {peer}: {e}")
    
    def get_stats(self) -> Dict:
        """Get node statistics"""
        uptime = time.time() - self.stats['start_time']
        
        return {
            **self.stats,
            'uptime_seconds': uptime,
            'uptime_hours': uptime / 3600,
            'peers': len(self.discovery.peers),
            'requests_per_minute': self.stats['requests'] / (uptime / 60) if uptime > 0 else 0
        }

# ===== Network Monitor =====
class NetworkMonitor:
    """Monitor network health"""
    
    def __init__(self, discovery: PeerDiscovery):
        self.discovery = discovery
        self.monitoring = False
    
    def start_monitoring(self):
        """Start network monitoring"""
        self.monitoring = True
        
        def monitor_loop():
            while self.monitoring:
                try:
                    peers = self.discovery.get_peer_list()
                    
                    # Collect network stats
                    online_peers = 0
                    total_blocks = []
                    
                    for peer in peers[:10]:  # Sample
                        try:
                            response = requests.get(
                                f"http://{peer}/stats",
                                timeout=3
                            )
                            if response.status_code == 200:
                                online_peers += 1
                                data = response.json()
                                total_blocks.append(data.get('blocks', 0))
                        except:
                            pass
                    
                    # Calculate consensus
                    if total_blocks:
                        avg_blocks = sum(total_blocks) / len(total_blocks)
                        max_blocks = max(total_blocks)
                        min_blocks = min(total_blocks)
                        
                        logger.info(f"📊 Network: {online_peers}/{len(peers)} peers online")
                        logger.info(f"   Blocks: avg={avg_blocks:.0f}, max={max_blocks}, min={min_blocks}")
                        
                        # Check for forks
                        if max_blocks - min_blocks > 10:
                            logger.warning("⚠️  Possible network fork detected!")
                    
                except Exception as e:
                    logger.error(f"Monitoring error: {e}")
                
                time.sleep(60)  # Monitor every minute
        
        threading.Thread(target=monitor_loop, daemon=True).start()
        logger.info("📡 Network monitoring started")
    
    def stop_monitoring(self):
        """Stop monitoring"""
        self.monitoring = False

# ===== Helper Functions =====
def setup_public_node(blockchain, args):
    """Setup and start a public node"""
    
    # Create public node server
    server = PublicNodeServer(
        blockchain=blockchain,
        host=args.host,
        port=args.port
    )
    
    # Add bootstrap peers if provided
    if args.peers:
        for peer in args.peers:
            server.discovery.add_peer(peer)
    
    # Start node
    server.start()
    
    # Start network monitor
    monitor = NetworkMonitor(server.discovery)
    monitor.start_monitoring()
    
    return server, monitor

def create_bootstrap_node(port: int = 5000):
    """Create a bootstrap node"""
    logger.info(f"🌟 Creating bootstrap node on port {port}")
    
    # Bootstrap nodes should:
    # 1. Have a static IP/domain
    # 2. High uptime
    # 3. Track all known peers
    # 4. Serve peer lists to new nodes
    
    print("\n" + "="*70)
    print("🌟 BOOTSTRAP NODE")
    print("="*70)
    print(f"This node will act as a network entry point")
    print(f"Other nodes can connect using: --peers <your-ip>:{port}")
    print("="*70 + "\n")

# ===== Network Utilities =====
class NetworkUtils:
    """Network utility functions"""
    
    @staticmethod
    def test_connectivity(host: str, port: int) -> bool:
        """Test if a host:port is reachable"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((host, port))
            sock.close()
            return result == 0
        except:
            return False
    
    @staticmethod
    def get_network_info() -> Dict:
        """Get network information"""
        try:
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            
            return {
                'hostname': hostname,
                'local_ip': local_ip,
                'can_accept_connections': NetworkUtils.test_connectivity('0.0.0.0', 5000)
            }
        except Exception as e:
            return {'error': str(e)}
    
    @staticmethod
    def port_forward_check(port: int) -> bool:
        """Check if port forwarding is configured"""
        # This is a simplified check
        try:
            response = requests.get(
                f'https://portchecker.co/check?port={port}',
                timeout=10
            )
            return 'open' in response.text.lower()
        except:
            return False

# ===== Command Line Interface =====
def add_network_arguments(parser):
    """Add network-related arguments to parser"""
    
    network_group = parser.add_argument_group('Network Options')
    
    network_group.add_argument(
        '--public',
        action='store_true',
        help='Run as public node (enable peer discovery)'
    )
    
    network_group.add_argument(
        '--bootstrap',
        action='store_true',
        help='Run as bootstrap node (entry point for network)'
    )
    
    network_group.add_argument(
        '--network',
        type=str,
        choices=['mainnet', 'testnet'],
        default='mainnet',
        help='Network to connect to'
    )
    
    network_group.add_argument(
        '--max-peers',
        type=int,
        default=50,
        help='Maximum number of peers (default: 50)'
    )
    
    network_group.add_argument(
        '--min-peers',
        type=int,
        default=8,
        help='Minimum number of peers (default: 8)'
    )
    
    network_group.add_argument(
        '--external-ip',
        type=str,
        help='Manually specify external IP address'
    )
    
    network_group.add_argument(
        '--upnp',
        action='store_true',
        help='Enable UPnP for automatic port forwarding'
    )

# ===== Example Usage =====
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Network Deployment Tool')
    parser.add_argument('--port', type=int, default=5000)
    parser.add_argument('--bootstrap', action='store_true')
    add_network_arguments(parser)
    
    args = parser.parse_args()
    
    # Configure network
    if args.network == 'testnet':
        NetworkConfig.NETWORK_ID = "greengiggle-testnet"
        NetworkConfig.DEFAULT_PORT = NetworkConfig.TESTNET_PORT
    
    # Create discovery
    discovery = PeerDiscovery("0.0.0.0", args.port)
    
    if args.bootstrap:
        create_bootstrap_node(args.port)
    
    # Start discovery
    discovery.start_discovery()
    
    # Keep running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        discovery.stop_discovery()
        print("\n👋 Shutting down...")