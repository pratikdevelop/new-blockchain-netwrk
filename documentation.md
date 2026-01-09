# 🚀 Green Giggle Network - Complete Documentation

## 📋 Table of Contents
1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [Installation](#installation)
4. [Components](#components)
5. [Usage Guide](#usage-guide)
6. [API Reference](#api-reference)
7. [Testing](#testing)
8. [Monitoring](#monitoring)
9. [Security](#security)
10. [Troubleshooting](#troubleshooting)

---

## 🎯 Overview

Green Giggle Network is a production-ready blockchain platform with features including:

- ✅ **Proof of Work** consensus
- ✅ **ECDSA** signature verification
- ✅ **Smart Contracts** support
- ✅ **P2P Networking** with auto-discovery
- ✅ **SQLite** persistence
- ✅ **Rate Limiting** & security
- ✅ **Web Dashboard** for exploration
- ✅ **Mobile Wallet** (PWA)
- ✅ **Monitoring Dashboard**
- ✅ **Complete API** testing suite

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install flask flask-cors flask-socketio flask-limiter ecdsa requests psutil
```

### 2. Start Blockchain Node

```bash
# Start first node
python blockchain.py --port 5000

# Start second node with peer
python blockchain.py --port 5001 --peers localhost:5000
```

### 3. Access Web Dashboard

Open `dashboard.html` in your browser or host it:

```bash
python -m http.server 8080
# Visit: http://localhost:8080/dashboard.html
```

### 4. Test the API

```bash
python api_tests.py --url http://localhost:5000
```

---

## 📦 Installation

### Full Installation

```bash
# Create project directory
mkdir green-giggle-blockchain
cd green-giggle-blockchain

# Install Python dependencies
pip install -r requirements.txt

# Download all files
# - blockchain.py (main blockchain node)
# - blockchain_client.py (CLI client)
# - api_tests.py (testing suite)
# - monitoring.py (monitoring dashboard)
# - load_testing.py (performance tests)
# - dashboard.html (web interface)
# - mobile_wallet.html (mobile PWA)
```

### Requirements File

Create `requirements.txt`:

```
flask==3.0.0
flask-cors==4.0.0
flask-socketio==5.3.0
flask-limiter==3.5.0
ecdsa==0.18.0
requests==2.31.0
python-socketio==5.10.0
psutil==5.9.0
```

---

## 🧩 Components

### 1. **Blockchain Node** (`blockchain.py`)

Main blockchain implementation with:
- Proof of Work mining
- Transaction validation
- Smart contract execution
- P2P networking
- Database persistence

**Usage:**
```bash
python blockchain.py --port 5000 --difficulty 4 --reward 50
```

### 2. **CLI Client** (`blockchain_client.py`)

Interactive command-line interface for:
- Wallet management
- Transaction sending
- Balance checking
- Mining
- History viewing

**Usage:**
```bash
python blockchain_client.py
# Or run tests:
python blockchain_client.py test
```

### 3. **Web Dashboard** (`dashboard.html`)

Full-featured web interface with:
- Real-time blockchain stats
- Block explorer
- Transaction viewer
- Wallet management
- Mining interface

**Features:**
- Live charts with Chart.js
- WebSocket real-time updates
- Responsive design
- Dark mode

### 4. **Mobile Wallet** (`mobile_wallet.html`)

Progressive Web App (PWA) with:
- Touch-optimized interface
- QR code generation
- Transaction history
- Balance tracking
- Offline support

**Features:**
- Install as mobile app
- Native-like experience
- Secure local storage

### 5. **API Testing Suite** (`api_tests.py`)

Comprehensive tests for:
- All API endpoints
- Transaction validation
- Mining functionality
- Contract deployment
- Rate limiting

**Usage:**
```bash
# Run all tests
python api_tests.py --url http://localhost:5000

# Generate Postman collection
python api_tests.py --generate-postman
```

### 6. **Monitoring Dashboard** (`monitoring.py`)

Real-time monitoring with:
- System resource tracking
- Blockchain metrics
- Alert system
- Performance graphs
- Metrics export

**Usage:**
```bash
python monitoring.py --node-url http://localhost:5000 --port 8080
# Visit: http://localhost:8080
```

### 7. **Load Testing** (`load_testing.py`)

Performance benchmarking:
- Read/write performance
- Sustained load tests
- Spike testing
- Rate limit verification

**Usage:**
```bash
# Run all tests
python load_testing.py --url http://localhost:5000

# Specific test
python load_testing.py --test spike
```

---

## 📖 Usage Guide

### Creating a Wallet

```bash
# Via CLI
python blockchain.py --create-wallet

# Via API
curl -X POST http://localhost:5000/wallet/new
```

### Sending Transactions

```python
import requests
import time
import secrets
import hashlib
import base64
from ecdsa import SigningKey, SECP256k1

# Sign transaction
timestamp = time.time()
nonce = secrets.token_hex(16)
tx_data = f"{sender}{receiver}{amount}{timestamp}{nonce}"
tx_hash = hashlib.sha256(tx_data.encode()).hexdigest()

private_key = SigningKey.from_string(
    base64.b64decode(private_key_str),
    curve=SECP256k1
)
signature = private_key.sign(tx_hash.encode())
signature_b64 = base64.b64encode(signature).decode()

# Submit
transaction = {
    "sender": sender,
    "receiver": receiver,
    "amount": 10.0,
    "timestamp": timestamp,
    "nonce": nonce,
    "signature": signature_b64,
    "tx_hash": tx_hash,
    "gas_price": 0.001
}

response = requests.post(
    "http://localhost:5000/transaction/new",
    json=transaction
)
```

### Mining Blocks

```bash
# Via CLI
curl -X POST http://localhost:5000/mine \
  -H "Content-Type: application/json" \
  -d '{"miner_address": "0x..."}'

# Via Python client
client.mine_block()
```

### Deploying Smart Contracts

```python
contract_code = """
def transfer(params):
    amount = params['amount']
    if amount > 0:
        state['balance'] = state.get('balance', 0) + amount
        return {'success': True, 'balance': state['balance']}
    return {'success': False}
"""

response = requests.post(
    "http://localhost:5000/contract/deploy",
    json={
        "code": contract_code,
        "owner": wallet_address
    }
)
```

---

## 🔌 API Reference

### Wallet Endpoints

#### Create Wallet
```
POST /wallet/new
Response: {
  "address": "0x...",
  "private_key": "...",
  "warning": "..."
}
```

#### Import Wallet
```
POST /wallet/import
Body: {"private_key": "..."}
Response: {"address": "0x..."}
```

### Transaction Endpoints

#### Submit Transaction
```
POST /transaction/new
Body: {
  "sender": "0x...",
  "receiver": "0x...",
  "amount": 10.0,
  "timestamp": 1234567890,
  "nonce": "...",
  "signature": "...",
  "tx_hash": "...",
  "gas_price": 0.001
}
```

#### Get Transaction
```
GET /transaction/{hash}
Response: {
  "transaction": {...},
  "status": "confirmed",
  "confirmations": 5
}
```

#### Get Pending Transactions
```
GET /transactions/pending
Response: {
  "count": 10,
  "transactions": [...]
}
```

### Blockchain Endpoints

#### Get Chain
```
GET /chain
Response: {
  "length": 100,
  "chain": [...]
}
```

#### Get Balance
```
GET /balance/{address}
Response: {"balance": 123.45}
```

#### Get History
```
GET /history/{address}
Response: {
  "transactions": [...],
  "count": 50
}
```

#### Mine Block
```
POST /mine
Body: {"miner_address": "0x..."}
Response: {
  "message": "Block mined!",
  "block": {...},
  "reward": 50
}
```

### Network Endpoints

#### Get Peers
```
GET /peers
Response: {"peers": ["localhost:5001", ...]}
```

#### Add Peer
```
POST /peers/add
Body: {"peer": "localhost:5001"}
```

#### Sync Chain
```
POST /sync
Body: {"chain": [...]}
```

### Statistics Endpoints

#### Get Stats
```
GET /stats
Response: {
  "blocks": 100,
  "difficulty": 4,
  "pending_transactions": 10,
  "peers": 2,
  "is_valid": true,
  "mining_reward": 50,
  "total_supply": 5000
}
```

#### Validate Chain
```
GET /validate
Response: {
  "valid": true,
  "message": "Blockchain is valid"
}
```

#### Health Check
```
GET /health
Response: {
  "status": "healthy",
  "timestamp": 1234567890
}
```

### Smart Contract Endpoints

#### Deploy Contract
```
POST /contract/deploy
Body: {
  "code": "def transfer(params): ...",
  "owner": "0x..."
}
Response: {
  "address": "0x...",
  "message": "Contract deployed"
}
```

#### Execute Contract
```
POST /contract/execute
Body: {
  "address": "0x...",
  "function": "transfer",
  "params": {"amount": 100},
  "caller": "0x..."
}
Response: {
  "success": true,
  "result": {...}
}
```

#### Get Contract
```
GET /contract/{address}
Response: {
  "address": "0x...",
  "owner": "0x...",
  "code": "...",
  "state": {...}
}
```

---

## 🧪 Testing

### Running API Tests

```bash
# All tests
python api_tests.py

# Specific node
python api_tests.py --url http://localhost:5001

# Generate Postman collection
python api_tests.py --generate-postman
```

### Running Load Tests

```bash
# Comprehensive test
python load_testing.py --url http://localhost:5000

# Read performance only
python load_testing.py --test read

# Sustained load (60 seconds)
python load_testing.py --test sustained --duration 60

# Spike test
python load_testing.py --test spike
```

### Test Coverage

The test suite covers:
- ✅ Health checks
- ✅ Wallet creation/import
- ✅ Transaction validation
- ✅ Balance checks
- ✅ Mining operations
- ✅ Chain synchronization
- ✅ Smart contracts
- ✅ Rate limiting
- ✅ Peer management
- ✅ Chain validation

---

## 📊 Monitoring

### Starting Monitor

```bash
python monitoring.py --node-url http://localhost:5000 --port 8080
```

### Monitored Metrics

- **System:** CPU, Memory, Disk usage
- **Blockchain:** Blocks, Difficulty, Pending TXs
- **Performance:** Block time, Throughput
- **Network:** Peers, Sync status

### Alert Thresholds

Default thresholds:
- CPU > 80%
- Memory > 85%
- Disk > 90%
- Pending TXs > 1000
- Block time > 60s

### Exporting Metrics

```bash
# Export to JSON
python monitoring.py --export
```

---

## 🔒 Security

### Best Practices

1. **Private Key Security**
   - Never share private keys
   - Store encrypted
   - Use hardware wallets in production

2. **Network Security**
   - Use HTTPS in production
   - Configure firewall rules
   - Implement VPN for node communication

3. **Rate Limiting**
   - Default: 200/day, 50/hour
   - Production mode: 100/day, 20/hour
   - Customize per endpoint

4. **Input Validation**
   - All inputs are validated
   - Address format checked
   - Amount limits enforced

5. **Database Security**
   - Regular backups
   - File permissions
   - Encrypted at rest (implement)

### Security Features

- ✅ ECDSA signature verification
- ✅ Replay attack prevention (nonce)
- ✅ Rate limiting on all endpoints
- ✅ Input sanitization
- ✅ Address validation
- ✅ Balance checking
- ✅ Timestamp validation

---

## 🐛 Troubleshooting

### Common Issues

#### Node Won't Start

```bash
# Check if port is in use
lsof -i :5000

# Try different port
python blockchain.py --port 5005
```

#### Database Locked

```bash
# Remove database
rm blockchain.db

# Restart node
python blockchain.py
```

#### Peer Connection Failed

```bash
# Check peer is running
curl http://localhost:5001/health

# Verify firewall
sudo ufw status

# Check network connectivity
ping localhost
```

#### High CPU Usage

```bash
# Lower difficulty
python blockchain.py --difficulty 3

# Increase target block time
python blockchain.py --target-time 20
```

#### Memory Issues

```bash
# Run without database
python blockchain.py --no-db

# Limit transaction pool
# (Edit code: max_tx_per_block = 50)
```

### Debug Mode

```bash
# Enable verbose logging
export FLASK_ENV=development
python blockchain.py --port 5000
```

### Log Analysis

```bash
# View recent logs
tail -f blockchain.log

# Search for errors
grep ERROR blockchain.log

# Filter by component
grep "Mining" blockchain.log
```

---

## 📈 Performance Optimization

### Tips for Better Performance

1. **Adjust Difficulty**
   ```bash
   python blockchain.py --difficulty 3  # Faster mining
   ```

2. **Tune Target Block Time**
   ```bash
   python blockchain.py --target-time 5  # 5 second blocks
   ```

3. **Optimize Database**
   - Use SSD storage
   - Regular VACUUM
   - Index optimization

4. **Network Optimization**
   - Reduce peer count
   - Optimize sync interval
   - Use local peers

5. **Rate Limiting**
   ```bash
   python blockchain.py --production  # Stricter limits
   ```

---

## 🚢 Production Deployment

### Checklist

- [ ] Use production mode (`--production`)
- [ ] Configure HTTPS/SSL
- [ ] Set up firewall rules
- [ ] Configure log rotation
- [ ] Set up monitoring
- [ ] Configure backup system
- [ ] Document recovery procedures
- [ ] Load test before launch
- [ ] Security audit
- [ ] Set up alerts

### Example Production Start

```bash
python blockchain.py \
  --port 5000 \
  --host 0.0.0.0 \
  --difficulty 5 \
  --reward 50 \
  --target-time 10 \
  --db /var/lib/blockchain/data.db \
  --production
```

### Using a Process Manager

```bash
# With systemd
sudo systemctl start blockchain
sudo systemctl enable blockchain

# With supervisor
supervisorctl start blockchain
```

---

## 📚 Additional Resources

- **GitHub Repository:** [Link]
- **API Documentation:** [Link]
- **Community Forum:** [Link]
- **Support:** support@greengiggle.network

---

## 📝 License

MIT License - See LICENSE file

---

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create feature branch
3. Add tests
4. Submit pull request

---

## 🎉 Conclusion

You now have a complete, production-ready blockchain platform! Start by running the tests, exploring the dashboard, and deploying your first smart contract.

**Happy Building! 🚀**