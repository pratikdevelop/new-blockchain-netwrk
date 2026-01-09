# 🌐 Green Giggle Network - Public Deployment Guide

## Setting Up a Real Public Blockchain Network

---

## 🎯 Overview

This guide will help you deploy Green Giggle Network as a **real public blockchain** that anyone can connect to over the internet.

---

## 📋 Prerequisites

### Server Requirements (Per Node)

- **OS:** Ubuntu 20.04+ / Debian 11+ / CentOS 8+
- **RAM:** Minimum 2GB (4GB recommended)
- **CPU:** 2+ cores
- **Storage:** 50GB+ SSD
- **Network:** Public IP address
- **Bandwidth:** 100Mbps+ recommended

### Domain Setup (Optional but Recommended)

```bash
# Example DNS records
bootstrap.greengiggle.network  →  Your_Server_IP
node1.greengiggle.network      →  Node1_IP
node2.greengiggle.network      →  Node2_IP
```

---

## 🚀 Step 1: Deploy Bootstrap Nodes

Bootstrap nodes are **critical** - they're the entry points for new nodes joining the network.

### On Your Server

```bash
# 1. Install dependencies
sudo apt update
sudo apt install python3 python3-pip -y
pip3 install flask flask-cors flask-socketio flask-limiter ecdsa requests psutil

# 2. Upload blockchain.py and network_deployment.py
scp blockchain.py user@your-server:/opt/blockchain/
scp network_deployment.py user@your-server:/opt/blockchain/

# 3. Create systemd service
sudo nano /etc/systemd/system/blockchain-bootstrap.service
```

**Service File:**
```ini
[Unit]
Description=Green Giggle Bootstrap Node
After=network.target

[Service]
Type=simple
User=blockchain
WorkingDirectory=/opt/blockchain
ExecStart=/usr/bin/python3 blockchain.py \
    --port 5000 \
    --host 0.0.0.0 \
    --public \
    --bootstrap \
    --difficulty 4 \
    --db /var/lib/blockchain/bootstrap.db
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
# 4. Start service
sudo systemctl daemon-reload
sudo systemctl enable blockchain-bootstrap
sudo systemctl start blockchain-bootstrap

# 5. Check status
sudo systemctl status blockchain-bootstrap
sudo journalctl -u blockchain-bootstrap -f
```

### Configure Firewall

```bash
# Allow blockchain port
sudo ufw allow 5000/tcp

# Allow SSH (if needed)
sudo ufw allow 22/tcp

# Enable firewall
sudo ufw enable
```

---

## 🔧 Step 2: Update Bootstrap Node List

Edit `network_deployment.py`:

```python
BOOTSTRAP_NODES = [
    "bootstrap.greengiggle.network:5000",  # Your bootstrap node
    "bootstrap2.greengiggle.network:5000", # Backup bootstrap
    "1.2.3.4:5000",  # IP address works too
]

DNS_SEEDS = [
    "seed.greengiggle.network",  # Your DNS seed
]
```

---

## 🌍 Step 3: Deploy Regular Network Nodes

### Server Setup

```bash
# On each node server
python3 blockchain.py \
    --port 5000 \
    --host 0.0.0.0 \
    --public \
    --peers bootstrap.greengiggle.network:5000 \
    --difficulty 4 \
    --db /var/lib/blockchain/node.db
```

### Systemd Service for Regular Nodes

```ini
[Unit]
Description=Green Giggle Network Node
After=network.target

[Service]
Type=simple
User=blockchain
WorkingDirectory=/opt/blockchain
ExecStart=/usr/bin/python3 blockchain.py \
    --port 5000 \
    --host 0.0.0.0 \
    --public \
    --peers bootstrap.greengiggle.network:5000 \
    --max-peers 50 \
    --min-peers 8
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

## 🔐 Step 4: Secure Your Node

### SSL/TLS Setup (with Nginx)

```bash
# Install Nginx and Certbot
sudo apt install nginx certbot python3-certbot-nginx -y

# Configure Nginx
sudo nano /etc/nginx/sites-available/blockchain
```

**Nginx Config:**
```nginx
server {
    listen 80;
    server_name node.greengiggle.network;
    
    location / {
        proxy_pass http://localhost:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/blockchain /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx

# Get SSL certificate
sudo certbot --nginx -d node.greengiggle.network
```

### Rate Limiting (Enhanced)

```bash
# In production mode
python3 blockchain.py --production
```

---

## 📡 Step 5: Setup DNS Seeds

DNS seeds allow automatic peer discovery. Create A records that return multiple IPs:

```bash
# Setup DNS round-robin
seed.greengiggle.network  →  IP1
seed.greengiggle.network  →  IP2
seed.greengiggle.network  →  IP3
```

Or use a DNS seed server:

```python
# Simple DNS seed server
from flask import Flask, jsonify
import random

app = Flask(__name__)

# List of known node IPs
NODES = [
    "1.2.3.4:5000",
    "5.6.7.8:5000",
    "9.10.11.12:5000"
]

@app.route('/nodes')
def get_nodes():
    # Return random selection
    return jsonify(random.sample(NODES, min(10, len(NODES))))

if __name__ == '__main__':
    app.run(port=8080)
```

---

## 🔍 Step 6: Verify Network Connectivity

### Test Your Node

```bash
# From external machine
curl http://your-node-ip:5000/health
curl http://your-node-ip:5000/stats
curl http://your-node-ip:5000/peers
```

### Check Peer Connections

```bash
# On your node
curl http://localhost:5000/peers

# Should show connected peers
{
  "peers": [
    "bootstrap.greengiggle.network:5000",
    "node1.greengiggle.network:5000",
    "45.67.89.10:5000"
  ]
}
```

### Test Peer Discovery

```bash
# Start a new node anywhere in the world
python3 blockchain.py \
    --port 5000 \
    --public \
    --peers bootstrap.greengiggle.network:5000

# It should automatically discover other peers
```

---

## 🌍 Step 7: Enable Port Forwarding (Home/Office)

If running from home/office:

### Router Configuration

1. Login to your router (usually 192.168.1.1)
2. Find "Port Forwarding" or "Virtual Servers"
3. Add rule:
   - **External Port:** 5000
   - **Internal Port:** 5000
   - **Internal IP:** Your computer's local IP
   - **Protocol:** TCP

### Check Port is Open

```bash
# Online tool
# Visit: https://www.yougetsignal.com/tools/open-ports/

# Or use netcat
nc -zv your-external-ip 5000
```

---

## 📊 Step 8: Monitor Network Health

### Deploy Monitoring

```bash
# On monitoring server
python3 monitoring.py \
    --node-url http://bootstrap.greengiggle.network:5000 \
    --port 8080
```

### Monitor Multiple Nodes

```python
# monitor_network.py
import requests
from concurrent.futures import ThreadPoolExecutor

NODES = [
    "bootstrap.greengiggle.network:5000",
    "node1.greengiggle.network:5000",
    "node2.greengiggle.network:5000",
]

def check_node(node):
    try:
        response = requests.get(f"http://{node}/stats", timeout=5)
        if response.status_code == 200:
            data = response.json()
            return {
                'node': node,
                'status': 'online',
                'blocks': data['blocks'],
                'peers': data['peers']
            }
    except:
        return {'node': node, 'status': 'offline'}

with ThreadPoolExecutor(max_workers=10) as executor:
    results = list(executor.map(check_node, NODES))

for result in results:
    print(f"{result['node']}: {result['status']}")
```

---

## 🎮 Step 9: User Onboarding

### For End Users

#### Desktop/Server Users

```bash
# Connect to your network
python3 blockchain.py \
    --port 5000 \
    --peers bootstrap.greengiggle.network:5000

# Or use the client
python3 blockchain_client.py
# Enter node URL: http://bootstrap.greengiggle.network:5000
```

#### Web Users

Host the dashboard:

```bash
# Serve dashboard
cd /var/www/html
cp dashboard.html index.html

# Users visit: https://explorer.greengiggle.network
```

#### Mobile Users

Deploy mobile wallet as PWA:

```bash
# Serve mobile_wallet.html with HTTPS
# Users can install it as an app on their phones
```

---

## 🔧 Step 10: Network Maintenance

### Update Bootstrap Nodes List

```python
# Periodically update in code
BOOTSTRAP_NODES = [
    "bootstrap.greengiggle.network:5000",
    "backup-bootstrap.greengiggle.network:5000",
    # Add more as network grows
]
```

### Handle Network Forks

```bash
# Monitor for forks
python3 monitoring.py --check-forks

# If fork detected, ensure majority follows correct chain
```

### Backup Strategy

```bash
# Daily backups
0 2 * * * tar -czf /backups/blockchain-$(date +\%Y\%m\%d).tar.gz /var/lib/blockchain/
```

---

## 📈 Network Growth Strategy

### Phase 1: Initial Launch (3-5 Nodes)

- Deploy 3-5 bootstrap nodes
- Geographic distribution (US, EU, Asia)
- Test all functionality
- Internal testing only

### Phase 2: Beta Network (10-20 Nodes)

- Public beta announcement
- Testnet for developers
- Bug bounty program
- Community testing

### Phase 3: Mainnet Launch (50+ Nodes)

- Public mainnet launch
- Community node operators
- Exchange listings (if applicable)
- Marketing push

### Phase 4: Decentralization (500+ Nodes)

- Community takes over
- Foundation steps back
- Governance mechanisms
- Self-sustaining network

---

## 🛡️ Security Checklist

- [ ] Bootstrap nodes on secure, dedicated servers
- [ ] SSL/TLS for all public endpoints
- [ ] Rate limiting enabled (production mode)
- [ ] Firewall configured (only allow necessary ports)
- [ ] Regular security updates
- [ ] DDoS protection (Cloudflare/similar)
- [ ] Backup strategy implemented
- [ ] Monitoring and alerting setup
- [ ] Incident response plan documented
- [ ] Regular penetration testing

---

## 📞 Support & Resources

### Community

- **Discord:** discord.gg/greengiggle
- **Telegram:** t.me/greengiggle
- **Forum:** forum.greengiggle.network

### Documentation

- **API Docs:** docs.greengiggle.network/api
- **Developer Guide:** docs.greengiggle.network/dev
- **Network Status:** status.greengiggle.network

### Getting Help

```bash
# Node issues
sudo journalctl -u blockchain-bootstrap -n 100

# Network issues
python3 network_deployment.py --test-connectivity

# Report bugs
# GitHub: github.com/greengiggle/blockchain/issues
```

---

## 🎯 Quick Deployment Commands

### Bootstrap Node (Cloud Server)

```bash
# One command deployment
curl -fsSL https://raw.githubusercontent.com/greengiggle/blockchain/main/install.sh | bash -s bootstrap
```

### Regular Node

```bash
# Join the network
curl -fsSL https://raw.githubusercontent.com/greengiggle/blockchain/main/install.sh | bash -s node
```

### Local Development

```bash
# Test locally with 3 nodes
./scripts/start-local-network.sh
```

---

## ✅ Success Criteria

Your network is successfully deployed when:

1. ✅ Bootstrap nodes are publicly accessible
2. ✅ New nodes can discover peers automatically
3. ✅ Blocks are being mined and propagated
4. ✅ Transactions are confirmed across network
5. ✅ Network has geographic distribution
6. ✅ Monitoring shows healthy metrics
7. ✅ Users can connect with mobile/web wallets
8. ✅ No single point of failure

---

## 🚀 Next Steps

1. **Deploy 3 bootstrap nodes** in different regions
2. **Update DNS records** to point to your servers
3. **Configure SSL/TLS** for secure connections
4. **Invite beta testers** to join network
5. **Monitor and optimize** based on real usage
6. **Build community** around your blockchain
7. **Plan governance** for long-term sustainability

**Your network is now ready for the world! 🌍**

---

## 📝 Example: Complete 3-Node Network

### Node 1 (US) - Bootstrap

```bash
ssh user@us-node.greengiggle.network
python3 blockchain.py --port 5000 --host 0.0.0.0 --public --bootstrap
```

### Node 2 (EU)

```bash
ssh user@eu-node.greengiggle.network
python3 blockchain.py --port 5000 --host 0.0.0.0 --public --peers us-node.greengiggle.network:5000
```

### Node 3 (Asia)

```bash
ssh user@asia-node.greengiggle.network
python3 blockchain.py --port 5000 --host 0.0.0.0 --public --peers us-node.greengiggle.network:5000
```

Now anyone can connect:

```bash
python3 blockchain.py --peers us-node.greengiggle.network:5000
```

**Congratulations! You have a real, global blockchain network! 🎉**