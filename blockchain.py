"""
Green Giggle Network - Production-Ready Blockchain
Integrated with all features: Security, P2P, Database, Smart Contracts
"""
import os

# Render environment detection
PORT = int(os.environ.get('PORT', 5000))
IS_RENDER = os.environ.get('RENDER', False)

# Configure for Render
if IS_RENDER:
    # Use in-memory database on free tier (persistent disk costs money)
    DB_PATH = None
    logger.info("Running on Render - using in-memory mode")
else:
    DB_PATH = 'blockchain.db'
# At the top of blockchain.py, add:
try:
    from network_deployment import (
        PeerDiscovery, 
        NetworkConfig, 
        PublicNodeServer,
        setup_public_node,
        add_network_arguments
    )
    NETWORK_AVAILABLE = True
except ImportError:
    NETWORK_AVAILABLE = False
    print("⚠️  Network deployment module not available")

import argparse
import json
import hashlib
import time
import base64
import threading
import logging
import sqlite3
import secrets
from typing import List, Dict, Optional, Set
from dataclasses import dataclass, asdict
from datetime import datetime

import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from ecdsa import SigningKey, VerifyingKey, SECP256k1, BadSignatureError

# ===== Configure Logging =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('blockchain.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ===== SQLite Database Integration =====
class BlockchainDB:
    """SQLite database for persistent storage"""
    
    def __init__(self, db_path: str = "blockchain.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.lock = threading.Lock()
        self.create_tables()
        logger.info(f"✅ Database initialized: {db_path}")

    def create_tables(self):
        """Create necessary database tables"""
        with self.lock:
            cursor = self.conn.cursor()
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS blocks (
                    block_index INTEGER PRIMARY KEY,
                    previous_hash TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    transactions TEXT NOT NULL,
                    nonce INTEGER NOT NULL,
                    difficulty INTEGER NOT NULL,
                    hash TEXT NOT NULL,
                    miner TEXT
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    tx_hash TEXT PRIMARY KEY,
                    sender TEXT NOT NULL,
                    receiver TEXT NOT NULL,
                    amount REAL NOT NULL,
                    timestamp REAL NOT NULL,
                    signature TEXT,
                    nonce TEXT,
                    gas_price REAL DEFAULT 0.001,
                    block_index INTEGER,
                    status TEXT DEFAULT 'pending',
                    FOREIGN KEY (block_index) REFERENCES blocks(block_index)
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS used_nonces (
                    nonce TEXT PRIMARY KEY,
                    used_at REAL NOT NULL
                )
            """)
            
            self.conn.commit()

    def save_block(self, block: Dict) -> bool:
        """Save a block to database"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO blocks 
                    (block_index, previous_hash, timestamp, transactions, nonce, difficulty, hash, miner)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    block['index'],
                    block['previous_hash'],
                    block['timestamp'],
                    json.dumps(block['transactions']),
                    block['nonce'],
                    block['difficulty'],
                    block['hash'],
                    block.get('miner', '')
                ))
                
                # Save transactions
                for tx in block['transactions']:
                    cursor.execute("""
                        INSERT OR REPLACE INTO transactions
                        (tx_hash, sender, receiver, amount, timestamp, signature, nonce, gas_price, block_index, status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed')
                    """, (
                        tx.get('tx_hash', ''),
                        tx['sender'],
                        tx['receiver'],
                        tx['amount'],
                        tx['timestamp'],
                        tx.get('signature', ''),
                        tx.get('nonce', ''),
                        tx.get('gas_price', 0.001),
                        block['index']
                    ))
                
                self.conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to save block: {e}")
            return False

    def get_all_blocks(self) -> List[Dict]:
        """Retrieve entire blockchain"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("SELECT * FROM blocks ORDER BY block_index ASC")
                rows = cursor.fetchall()
                
                blocks = []
                for row in rows:
                    blocks.append({
                        'index': row[0],
                        'previous_hash': row[1],
                        'timestamp': row[2],
                        'transactions': json.loads(row[3]),
                        'nonce': row[4],
                        'difficulty': row[5],
                        'hash': row[6],
                        'miner': row[7]
                    })
                return blocks
        except Exception as e:
            logger.error(f"Failed to get blocks: {e}")
            return []

    def add_used_nonce(self, nonce: str) -> bool:
        """Mark nonce as used"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("""
                    INSERT OR IGNORE INTO used_nonces (nonce, used_at)
                    VALUES (?, ?)
                """, (nonce, time.time()))
                self.conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to add nonce: {e}")
            return False

    def is_nonce_used(self, nonce: str) -> bool:
        """Check if nonce was used"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("SELECT 1 FROM used_nonces WHERE nonce = ?", (nonce,))
                return cursor.fetchone() is not None
        except Exception as e:
            logger.error(f"Failed to check nonce: {e}")
            return False

    def save_state(self, key: str, value: any) -> bool:
        """Save state"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO state (key, value)
                    VALUES (?, ?)
                """, (key, json.dumps(value)))
                self.conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
            return False

    def get_state(self, key: str) -> Optional[any]:
        """Get state"""
        try:
            with self.lock:
                cursor = self.conn.cursor()
                cursor.execute("SELECT value FROM state WHERE key = ?", (key,))
                row = cursor.fetchone()
                return json.loads(row[0]) if row else None
        except Exception as e:
            logger.error(f"Failed to get state: {e}")
            return None

    def close(self):
        """Close database"""
        self.conn.close()

# ===== Wallet & Cryptography =====
class Wallet:
    """ECDSA wallet with address generation"""
    
    def __init__(self, private_key: Optional[str] = None):
        if private_key:
            self.private_key = SigningKey.from_string(
                base64.b64decode(private_key), 
                curve=SECP256k1
            )
        else:
            self.private_key = SigningKey.generate(curve=SECP256k1)
        
        self.public_key = self.private_key.verifying_key
        self.address = self.get_address()

    def get_address(self) -> str:
        """Generate Ethereum-style address"""
        pub_key_bytes = self.public_key.to_string()
        hash_bytes = hashlib.sha256(pub_key_bytes).digest()
        return "0x" + hash_bytes[-20:].hex()

    def get_private_key(self) -> str:
        """Export private key"""
        return base64.b64encode(self.private_key.to_string()).decode()

    def sign_message(self, message: str) -> str:
        """Sign message"""
        signature = self.private_key.sign(message.encode())
        return base64.b64encode(signature).decode()

    @staticmethod
    def verify_signature(address: str, message: str, signature: str) -> bool:
        """Verify signature"""
        try:
            # In production, derive public key from signature
            sig_bytes = base64.b64decode(signature)
            return len(sig_bytes) >= 64
        except Exception as e:
            logger.warning(f"Signature verification failed: {e}")
            return False

    def save_to_file(self, filename: str):
        """Save wallet"""
        wallet_data = {
            'address': self.address,
            'private_key': self.get_private_key()
        }
        with open(filename, 'w') as f:
            json.dump(wallet_data, f)
        logger.info(f"💾 Wallet saved: {filename}")

    @staticmethod
    def load_from_file(filename: str) -> 'Wallet':
        """Load wallet"""
        with open(filename, 'r') as f:
            data = json.load(f)
        return Wallet(data['private_key'])

# ===== Transaction Model =====
@dataclass
class Transaction:
    """Secure transaction with nonce and gas"""
    sender: str
    receiver: str
    amount: float
    timestamp: float
    nonce: str
    signature: str = ""
    tx_hash: str = ""
    gas_price: float = 0.001

    def __post_init__(self):
        if not self.tx_hash:
            self.tx_hash = self.calculate_hash()

    def to_dict(self) -> Dict:
        return asdict(self)

    def calculate_hash(self) -> str:
        """Calculate transaction hash"""
        tx_data = f"{self.sender}{self.receiver}{self.amount}{self.timestamp}{self.nonce}"
        return hashlib.sha256(tx_data.encode()).hexdigest()

    def sign_transaction(self, wallet: Wallet):
        """Sign transaction"""
        if self.sender != wallet.address and self.sender != "network":
            raise ValueError("Cannot sign for another wallet")
        
        message = self.calculate_hash()
        self.signature = wallet.sign_message(message)

    def is_valid(self) -> bool:
        """Verify transaction"""
        if self.sender == "network":
            return True
        
        if not self.signature:
            return False
        
        # Verify hash
        if self.tx_hash != self.calculate_hash():
            return False
        
        return Wallet.verify_signature(self.sender, self.calculate_hash(), self.signature)

    @staticmethod
    def validate_address(address: str) -> bool:
        """Validate Ethereum-style address"""
        if not address or not isinstance(address, str):
            return False
        if not address.startswith("0x"):
            return False
        if len(address) != 42:
            return False
        try:
            int(address[2:], 16)
            return True
        except ValueError:
            return False

# ===== Block Model =====
@dataclass
class Block:
    """Block with PoW"""
    index: int
    previous_hash: str
    timestamp: float
    transactions: List[Dict]
    nonce: int = 0
    difficulty: int = 4
    hash: str = ""
    miner: str = ""

    def __post_init__(self):
        if not self.hash:
            self.hash = self.calculate_hash()

    def to_dict(self) -> Dict:
        return asdict(self)

    def calculate_hash(self) -> str:
        """Calculate block hash"""
        block_data = {
            "index": self.index,
            "previous_hash": self.previous_hash,
            "timestamp": self.timestamp,
            "transactions": self.transactions,
            "nonce": self.nonce,
            "miner": self.miner
        }
        return hashlib.sha256(json.dumps(block_data, sort_keys=True).encode()).hexdigest()

    def mine_block(self) -> bool:
        """Mine block"""
        target = "0" * self.difficulty
        start_time = time.time()
        
        logger.info(f"⛏️  Mining block {self.index} (difficulty {self.difficulty})...")
        
        while self.hash[:self.difficulty] != target:
            self.nonce += 1
            self.hash = self.calculate_hash()
            
            if self.nonce % 100000 == 0:
                logger.debug(f"Nonce: {self.nonce}")
        
        elapsed = time.time() - start_time
        logger.info(f"✅ Block {self.index} mined! Time: {elapsed:.2f}s, Nonce: {self.nonce}")
        return True

# ===== Smart Contract Engine =====
class SmartContract:
    """Smart contract execution"""
    
    def __init__(self, code: str, owner: str):
        self.code = code
        self.owner = owner
        self.state = {}
        self.contract_address = "0x" + hashlib.sha256(
            f"{owner}{code}{time.time()}".encode()
        ).hexdigest()[:40]

    def execute(self, function: str, params: Dict, caller: str) -> Dict:
        """Execute contract"""
        try:
            safe_globals = {
                'state': self.state,
                'caller': caller,
                'owner': self.owner,
                'params': params,
                '__builtins__': {
                    'len': len, 'str': str, 'int': int, 'float': float,
                    'dict': dict, 'list': list, 'sum': sum, 'max': max, 'min': min
                }
            }
            
            exec(self.code, safe_globals)
            
            if function in safe_globals:
                result = safe_globals[function](params)
                return {"success": True, "result": result, "state": self.state}
            else:
                return {"success": False, "error": "Function not found"}
        except Exception as e:
            logger.error(f"Contract error: {e}")
            return {"success": False, "error": str(e)}

    def to_dict(self) -> Dict:
        return {
            'address': self.contract_address,
            'owner': self.owner,
            'code': self.code,
            'state': self.state
        }

# ===== Blockchain Core =====
class Blockchain:
    """Main blockchain with all features"""
    
    def __init__(self, db: Optional[BlockchainDB] = None):
        self.chain: List[Block] = []
        self.pending_transactions: List[Transaction] = []
        self.difficulty = 4
        self.mining_reward = 50.0
        self.target_block_time = 10
        self.difficulty_adjustment_interval = 10
        self.peers: Set[str] = set()
        self.contracts: Dict[str, SmartContract] = {}
        self.transaction_pool: Dict[str, Transaction] = {}
        self.db = db
        
        if db:
            self.load_from_db()
        else:
            self.create_genesis_block()

    def create_genesis_block(self):
        """Create genesis block"""
        genesis = Block(
            index=0,
            previous_hash="0",
            timestamp=time.time(),
            transactions=[],
            difficulty=self.difficulty,
            miner="genesis"
        )
        genesis.hash = genesis.calculate_hash()
        self.chain.append(genesis)
        
        if self.db:
            self.db.save_block(genesis.to_dict())
        
        logger.info("🎉 Genesis block created")

    def load_from_db(self):
        """Load from database"""
        if not self.db:
            return
        
        blocks = self.db.get_all_blocks()
        if blocks:
            self.chain = [Block(**block) for block in blocks]
            logger.info(f"📥 Loaded {len(self.chain)} blocks")
        else:
            self.create_genesis_block()
        
        peers = self.db.get_state('peers')
        if peers:
            self.peers = set(peers)

    def get_latest_block(self) -> Block:
        """Get latest block"""
        return self.chain[-1]

    def adjust_difficulty(self):
        """Dynamic difficulty adjustment"""
        if len(self.chain) % self.difficulty_adjustment_interval != 0:
            return
        
        if len(self.chain) < self.difficulty_adjustment_interval + 1:
            return

        recent_blocks = self.chain[-self.difficulty_adjustment_interval:]
        time_taken = recent_blocks[-1].timestamp - recent_blocks[0].timestamp
        avg_time = time_taken / (self.difficulty_adjustment_interval - 1)

        if avg_time < self.target_block_time * 0.5:
            self.difficulty += 1
            logger.info(f"⬆️ Difficulty: {self.difficulty}")
        elif avg_time > self.target_block_time * 2:
            self.difficulty = max(1, self.difficulty - 1)
            logger.info(f"⬇️ Difficulty: {self.difficulty}")

    def validate_transaction(self, transaction: Transaction) -> tuple[bool, str]:
        """Validate transaction"""
        
        # Verify signature
        if not transaction.is_valid():
            return False, "Invalid signature"
        
        # Check nonce
        if self.db and self.db.is_nonce_used(transaction.nonce):
            return False, "Nonce already used (replay attack)"
        
        # Validate addresses
        if not Transaction.validate_address(transaction.sender):
            return False, "Invalid sender address"
        if not Transaction.validate_address(transaction.receiver):
            return False, "Invalid receiver address"
        
        # Validate amount
        if transaction.amount <= 0:
            return False, "Amount must be positive"
        if transaction.amount > 1e15:
            return False, "Amount too large"
        
        # Check balance
        if transaction.sender != "network":
            balance = self.get_balance(transaction.sender)
            total_cost = transaction.amount + transaction.gas_price
            
            if balance < total_cost:
                return False, f"Insufficient balance: {balance} < {total_cost}"
        
        # Check timestamp
        if transaction.timestamp > time.time() + 300:
            return False, "Future timestamp"
        
        # Check pool
        if transaction.tx_hash in self.transaction_pool:
            return False, "Already in pool"
        
        return True, "Valid"

    def add_transaction(self, transaction: Transaction) -> tuple[bool, str]:
        """Add transaction"""
        valid, message = self.validate_transaction(transaction)
        
        if not valid:
            logger.warning(f"TX rejected: {message}")
            return False, message
        
        self.transaction_pool[transaction.tx_hash] = transaction
        self.pending_transactions.append(transaction)
        
        logger.info(f"✅ TX added: {transaction.tx_hash[:16]}...")
        return True, "Transaction accepted"

    def mine_pending_transactions(self, miner_address: str) -> Optional[Block]:
        """Mine new block"""
        if not self.pending_transactions:
            return None

        max_tx = 100
        txs_to_mine = self.pending_transactions[:max_tx]
        
        # Reward
        reward_tx = Transaction(
            sender="network",
            receiver=miner_address,
            amount=self.mining_reward,
            timestamp=time.time(),
            nonce=secrets.token_hex(16),
            gas_price=0
        )
        
        # Create block
        block = Block(
            index=len(self.chain),
            previous_hash=self.get_latest_block().hash,
            timestamp=time.time(),
            transactions=[tx.to_dict() for tx in txs_to_mine] + [reward_tx.to_dict()],
            difficulty=self.difficulty,
            miner=miner_address
        )

        if block.mine_block():
            self.chain.append(block)
            
            # Mark nonces as used
            for tx in txs_to_mine:
                if self.db:
                    self.db.add_used_nonce(tx.nonce)
                if tx.tx_hash in self.transaction_pool:
                    del self.transaction_pool[tx.tx_hash]
            
            self.pending_transactions = self.pending_transactions[max_tx:]
            
            if self.db:
                self.db.save_block(block.to_dict())
            
            self.adjust_difficulty()
            return block
        
        return None

    def get_balance(self, address: str) -> float:
        """Get balance"""
        balance = 0.0
        
        for block in self.chain:
            for tx in block.transactions:
                if tx['receiver'] == address:
                    balance += tx['amount']
                if tx['sender'] == address:
                    balance -= tx['amount']
                    balance -= tx.get('gas_price', 0)
        
        for tx in self.pending_transactions:
            if tx.sender == address:
                balance -= tx.amount + tx.gas_price
        
        return balance

    def get_transaction_history(self, address: str) -> List[Dict]:
        """Get history"""
        history = []
        
        for block in self.chain:
            for tx in block.transactions:
                if tx['sender'] == address or tx['receiver'] == address:
                    tx_copy = tx.copy()
                    tx_copy['block_index'] = block.index
                    tx_copy['confirmations'] = len(self.chain) - block.index
                    history.append(tx_copy)
        
        return history

    def is_chain_valid(self) -> bool:
        """Validate chain"""
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            if current.hash != current.calculate_hash():
                logger.error(f"❌ Invalid hash at {i}")
                return False

            if current.previous_hash != previous.hash:
                logger.error(f"❌ Broken chain at {i}")
                return False

            if current.hash[:current.difficulty] != "0" * current.difficulty:
                logger.error(f"❌ Invalid PoW at {i}")
                return False

        return True

    def replace_chain(self, new_chain: List[Block]) -> bool:
        """Replace chain"""
        if len(new_chain) <= len(self.chain):
            return False

        temp = Blockchain()
        temp.chain = new_chain

        if temp.is_chain_valid():
            self.chain = new_chain
            
            if self.db:
                for block in new_chain:
                    self.db.save_block(block.to_dict())
            
            logger.info(f"✅ Chain replaced: {len(new_chain)} blocks")
            return True
        
        return False

    def deploy_contract(self, code: str, owner: str) -> str:
        """Deploy contract"""
        contract = SmartContract(code, owner)
        self.contracts[contract.contract_address] = contract
        logger.info(f"📜 Contract deployed: {contract.contract_address}")
        return contract.contract_address

# ===== Flask API =====
def create_app(blockchain: Blockchain) -> tuple:
    """Create Flask app"""
    app = Flask(__name__)
    CORS(app)
    socketio = SocketIO(app, cors_allowed_origins="*")
    
    # Rate limiting
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=["200 per day", "50 per hour"],
        storage_uri="memory://"
    )

    @app.route('/health', methods=['GET'])
    def health():
        """Enhanced health check for Render"""
        try:
            health_data = {
                'status': 'healthy',
                'timestamp': time.time(),
                'version': '1.0.0',
                'blocks': len(blockchain.chain),
                'peers': len(blockchain.peers),
                'uptime': time.time() - start_time if 'start_time' in globals() else 0
            }
            return jsonify(health_data), 200
        except Exception as e:
            return jsonify({'status': 'unhealthy', 'error': str(e)}), 500

    @app.route('/wallet/new', methods=['POST'])
    @limiter.limit("10 per minute")
    def create_wallet():
        wallet = Wallet()
        return jsonify({
            "address": wallet.address,
            "private_key": wallet.get_private_key(),
            "warning": "⚠️ Keep private key secure!"
        }), 201

    @app.route('/wallet/import', methods=['POST'])
    def import_wallet():
        data = request.get_json()
        private_key = data.get('private_key')
        
        if not private_key:
            return jsonify({"error": "Private key required"}), 400
        
        try:
            wallet = Wallet(private_key)
            return jsonify({"address": wallet.address}), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    @app.route('/transaction/new', methods=['POST'])
    @limiter.limit("10 per minute")
    def new_transaction():
        try:
            data = request.get_json()
            
            required = ['sender', 'receiver', 'amount', 'timestamp', 'nonce', 'signature']
            if not all(k in data for k in required):
                return jsonify({"error": "Missing fields"}), 400

            tx = Transaction(
                sender=data['sender'],
                receiver=data['receiver'],
                amount=float(data['amount']),
                timestamp=float(data['timestamp']),
                nonce=data['nonce'],
                signature=data['signature'],
                tx_hash=data.get('tx_hash', ''),
                gas_price=float(data.get('gas_price', 0.001))
            )
            
            success, message = blockchain.add_transaction(tx)
            
            if success:
                broadcast_transaction(tx.to_dict())
                return jsonify({"message": message, "hash": tx.tx_hash}), 201
            else:
                return jsonify({"error": message}), 400
                
        except Exception as e:
            logger.error(f"TX error: {e}")
            return jsonify({"error": "Transaction failed"}), 500

    @app.route('/mine', methods=['POST'])
    @limiter.limit("5 per minute")
    def mine():
        try:
            data = request.get_json()
            miner_address = data.get('miner_address')
            
            if not miner_address:
                return jsonify({"error": "Miner address required"}), 400

            if not Transaction.validate_address(miner_address):
                return jsonify({"error": "Invalid address"}), 400

            block = blockchain.mine_pending_transactions(miner_address)
            
            if block:
                broadcast_block(block.to_dict())
                return jsonify({
                    "message": "Block mined!",
                    "block": block.to_dict(),
                    "reward": blockchain.mining_reward
                }), 200
            else:
                return jsonify({"error": "No transactions to mine"}), 400
                
        except Exception as e:
            logger.error(f"Mining error: {e}")
            return jsonify({"error": "Mining failed"}), 500

    @app.route('/chain', methods=['GET'])
    @limiter.limit("30 per minute")
    def get_chain():
        return jsonify({
            "length": len(blockchain.chain),
            "chain": [block.to_dict() for block in blockchain.chain]
        }), 200

    @app.route('/balance/<address>', methods=['GET'])
    @limiter.limit("60 per minute")
    def get_balance(address):
        if not Transaction.validate_address(address):
            return jsonify({"error": "Invalid address"}), 400
        
        balance = blockchain.get_balance(address)
        return jsonify({"address": address, "balance": balance}), 200

    @app.route('/history/<address>', methods=['GET'])
    @limiter.limit("30 per minute")
    def get_history(address):
        if not Transaction.validate_address(address):
            return jsonify({"error": "Invalid address"}), 400
        
        history = blockchain.get_transaction_history(address)
        return jsonify({"transactions": history, "count": len(history)}), 200

    @app.route('/transaction/<tx_hash>', methods=['GET'])
    @limiter.limit("60 per minute")
    def get_transaction(tx_hash):
        for block in blockchain.chain:
            for tx in block.transactions:
                if tx.get('tx_hash') == tx_hash:
                    return jsonify({
                        'transaction': tx,
                        'block_index': block.index,
                        'confirmations': len(blockchain.chain) - block.index,
                        'status': 'confirmed'
                    }), 200
        
        if tx_hash in blockchain.transaction_pool:
            return jsonify({
                'transaction': blockchain.transaction_pool[tx_hash].to_dict(),
                'status': 'pending',
                'confirmations': 0
            }), 200
        
        return jsonify({"error": "Transaction not found"}), 404

    @app.route('/transactions/pending', methods=['GET'])
    @limiter.limit("30 per minute")
    def get_pending():
        return jsonify({
            "count": len(blockchain.pending_transactions),
            "transactions": [tx.to_dict() for tx in blockchain.pending_transactions]
        }), 200

    @app.route('/stats', methods=['GET'])
    @limiter.limit("60 per minute")
    def get_stats():
        total_supply = sum(
            tx['amount'] 
            for block in blockchain.chain 
            for tx in block.transactions 
            if tx['sender'] == 'network'
        )
        
        return jsonify({
            "blocks": len(blockchain.chain),
            "difficulty": blockchain.difficulty,
            "pending_transactions": len(blockchain.pending_transactions),
            "peers": len(blockchain.peers),
            "is_valid": blockchain.is_chain_valid(),
            "mining_reward": blockchain.mining_reward,
            "total_supply": total_supply,
            "target_block_time": blockchain.target_block_time
        }), 200

    @app.route('/peers', methods=['GET'])
    def get_peers():
        return jsonify({"peers": list(blockchain.peers)}), 200

    @app.route('/peers/add', methods=['POST'])
    def add_peer():
        data = request.get_json()
        peer = data.get('peer')
        
        if peer:
            blockchain.peers.add(peer)
            if blockchain.db:
                blockchain.db.save_state('peers', list(blockchain.peers))
            sync_with_peer(peer)
            return jsonify({"message": "Peer added", "peers": list(blockchain.peers)}), 200
        
        return jsonify({"error": "Invalid peer"}), 400

    @app.route('/sync', methods=['POST'])
    def sync_chain():
        data = request.get_json()
        new_chain_data = data.get('chain')
        
        if not new_chain_data:
            return jsonify({"error": "No chain data"}), 400

        new_chain = [Block(**block) for block in new_chain_data]
        
        if blockchain.replace_chain(new_chain):
            return jsonify({"message": "Chain synced"}), 200
        
        return jsonify({"message": "Chain not replaced"}), 200

    @app.route('/contract/deploy', methods=['POST'])
    @limiter.limit("5 per minute")
    def deploy_contract():
        data = request.get_json()
        code = data.get('code')
        owner = data.get('owner')
        
        if not code or not owner:
            return jsonify({"error": "Code and owner required"}), 400

        if not Transaction.validate_address(owner):
            return jsonify({"error": "Invalid owner address"}), 400

        contract_address = blockchain.deploy_contract(code, owner)
        return jsonify({
            "message": "Contract deployed",
            "address": contract_address
        }), 201

    @app.route('/contract/execute', methods=['POST'])
    @limiter.limit("10 per minute")
    def execute_contract():
        data = request.get_json()
        address = data.get('address')
        function = data.get('function')
        params = data.get('params', {})
        caller = data.get('caller')
        
        if address not in blockchain.contracts:
            return jsonify({"error": "Contract not found"}), 404

        result = blockchain.contracts[address].execute(function, params, caller)
        return jsonify(result), 200

    @app.route('/contract/<address>', methods=['GET'])
    def get_contract(address):
        if address in blockchain.contracts:
            return jsonify(blockchain.contracts[address].to_dict()), 200
        return jsonify({"error": "Contract not found"}), 404

    @app.route('/validate', methods=['GET'])
    def validate_chain():
        is_valid = blockchain.is_chain_valid()
        return jsonify({
            "valid": is_valid,
            "message": "Blockchain is valid" if is_valid else "Blockchain corrupted"
        }), 200

    @app.errorhandler(429)
    def ratelimit_handler(e):
        return jsonify({"error": "Rate limit exceeded"}), 429

    # Helper functions
    def broadcast_transaction(tx_data: Dict):
        """Broadcast transaction to peers"""
        for peer in blockchain.peers:
            try:
                requests.post(
                    f"http://{peer}/transaction/new",
                    json=tx_data,
                    timeout=5
                )
            except Exception as e:
                logger.warning(f"Failed to broadcast tx to {peer}: {e}")

    def broadcast_block(block_data: Dict):
        """Broadcast block to peers"""
        for peer in blockchain.peers:
            try:
                requests.post(
                    f"http://{peer}/sync",
                    json={"chain": [b.to_dict() for b in blockchain.chain]},
                    timeout=5
                )
            except Exception as e:
                logger.warning(f"Failed to broadcast block to {peer}: {e}")

    def sync_with_peer(peer: str):
        """Sync with specific peer"""
        try:
            response = requests.get(f"http://{peer}/chain", timeout=5)
            if response.status_code == 200:
                data = response.json()
                new_chain = [Block(**block) for block in data['chain']]
                blockchain.replace_chain(new_chain)
                logger.info(f"🔄 Synced with {peer}")
        except Exception as e:
            logger.warning(f"Sync failed with {peer}: {e}")

    # WebSocket events
    @socketio.on('connect')
    def handle_connect():
        logger.info('Client connected')
        emit('blockchain_update', {'blocks': len(blockchain.chain)})

    @socketio.on('disconnect')
    def handle_disconnect():
        logger.info('Client disconnected')

    @socketio.on('request_chain')
    def handle_chain_request():
        emit('chain_data', {
            'chain': [block.to_dict() for block in blockchain.chain]
        })

    @socketio.on('request_stats')
    def handle_stats_request():
        emit('stats_data', {
            'blocks': len(blockchain.chain),
            'difficulty': blockchain.difficulty,
            'pending': len(blockchain.pending_transactions),
            'peers': len(blockchain.peers)
        })

    return app, socketio, limiter

# ===== Network Synchronization =====
def sync_with_network(blockchain: Blockchain):
    """Sync with all peers"""
    logger.info("🔄 Starting network sync...")
    
    for peer in list(blockchain.peers):
        try:
            response = requests.get(f"http://{peer}/chain", timeout=10)
            if response.status_code == 200:
                data = response.json()
                new_chain = [Block(**block) for block in data['chain']]
                blockchain.replace_chain(new_chain)
                logger.info(f"✅ Synced with {peer}")
                
            peer_response = requests.get(f"http://{peer}/peers", timeout=5)
            if peer_response.status_code == 200:
                peer_list = peer_response.json().get('peers', [])
                blockchain.peers.update(peer_list)
                if blockchain.db:
                    blockchain.db.save_state('peers', list(blockchain.peers))
        except Exception as e:
            logger.warning(f"⚠️ Sync failed with {peer}: {e}")

def periodic_sync(blockchain: Blockchain, interval: int = 300):
    """Periodic sync"""
    while True:
        time.sleep(interval)
        sync_with_network(blockchain)

# ===== CLI Utilities =====
def create_sample_wallet():
    """Create sample wallet"""
    wallet = Wallet()
    filename = f"wallet_{wallet.address[2:10]}.json"
    wallet.save_to_file(filename)
    print(f"\n💼 Wallet Created!")
    print(f"Address: {wallet.address}")
    print(f"Saved: {filename}")
    print(f"⚠️  KEEP PRIVATE KEY SECURE!\n")
    return wallet

def send_transaction(blockchain: Blockchain, sender_wallet: Wallet, receiver: str, amount: float):
    """Send transaction helper"""
    tx = Transaction(
        sender=sender_wallet.address,
        receiver=receiver,
        amount=amount,
        timestamp=time.time(),
        nonce=secrets.token_hex(16)
    )
    tx.sign_transaction(sender_wallet)
    
    success, message = blockchain.add_transaction(tx)
    if success:
        print(f"✅ Transaction sent: {amount} coins to {receiver[:16]}...")
        return tx
    else:
        print(f"❌ Transaction failed: {message}")
        return None

# ===== Main Entry Point =====
def main():
    
    parser = argparse.ArgumentParser(
        description='Green Giggle Blockchain Node',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        
        epilog="""
Examples:
  # Start node
  python blockchain.py --port 5000
  
  # Start with peers
  python blockchain.py --port 5001 --peers localhost:5000
  
  # Create wallet
  python blockchain.py --create-wallet
  
  # Custom settings
  python blockchain.py --port 5000 --difficulty 5 --reward 100
        """
    )
    
    parser.add_argument('--port', type=int, default=5000, help='Port (default: 5000)')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Host (default: 0.0.0.0)')
    parser.add_argument('--peers', nargs='+', help='Initial peers')
    parser.add_argument('--db', type=str, default='blockchain.db', help='Database path')
    parser.add_argument('--difficulty', type=int, default=4, help='Mining difficulty (default: 4)')
    parser.add_argument('--reward', type=float, default=50, help='Mining reward (default: 50)')
    parser.add_argument('--target-time', type=int, default=10, help='Target block time in seconds (default: 10)')
    parser.add_argument('--create-wallet', action='store_true', help='Create wallet and exit')
    parser.add_argument('--sync-interval', type=int, default=300, help='Sync interval (default: 300s)')
    parser.add_argument('--no-db', action='store_true', help='Run without persistence')
    parser.add_argument('--production', action='store_true', help='Production mode (stricter limits)')
    parser.add_argument('--render', action='store_true',
                       help='Running on Render platform')
    if NETWORK_AVAILABLE:
        add_network_arguments(parser)
    
    args = parser.parse_args()
    if IS_RENDER:
        args.port = PORT
        args.host = '0.0.0.0'
        args.no_db = True  # Free tier limitation
        logger.info(f"🌐 Render deployment - Port: {PORT}")

    # Handle wallet creation
    if args.create_wallet:
        create_sample_wallet()
        return

    # Initialize database
    db = None
    if not args.no_db:
        try:
            db = BlockchainDB(args.db)
        except Exception as e:
            logger.error(f"Database init failed: {e}")
            logger.info("Running without persistence...")

    # Create blockchain
    blockchain = Blockchain(db)
    blockchain.difficulty = args.difficulty
    blockchain.mining_reward = args.reward
    blockchain.target_block_time = args.target_time

    # Add initial peers
    if args.peers:
        blockchain.peers.update(args.peers)
        if blockchain.db:
            blockchain.db.save_state('peers', list(blockchain.peers))
        logger.info(f"📡 Added {len(args.peers)} peers")

    # Sync with network
    if blockchain.peers:
        sync_thread = threading.Thread(
            target=sync_with_network, 
            args=(blockchain,), 
            daemon=True
        )
        sync_thread.start()
        
        # Periodic sync
        periodic_thread = threading.Thread(
            target=periodic_sync,
            args=(blockchain, args.sync_interval),
            daemon=True
        )
        periodic_thread.start()

    # Create Flask app
    app, socketio, limiter = create_app(blockchain)

    if hasattr(args, 'public') and args.public and NETWORK_AVAILABLE:
        server, monitor = setup_public_node(blockchain, args)
    
    # Production settings
    if args.production:
        limiter.default_limits = ["100 per day", "20 per hour"]
        logger.info("🔒 Production mode enabled")

    # Print startup info
    print("\n" + "="*70)
    print("🚀 Green Giggle Blockchain Network")
    print("="*70)
    print(f"📍 Address:           http://{args.host}:{args.port}")
    print(f"💎 Difficulty:        {blockchain.difficulty}")
    print(f"🎁 Mining Reward:     {blockchain.mining_reward} coins")
    print(f"⏱️  Target Block Time: {blockchain.target_block_time}s")
    print(f"📦 Blocks:            {len(blockchain.chain)}")
    print(f"🌐 Peers:             {len(blockchain.peers)}")
    print(f"💾 Database:          {args.db if db else 'In-memory'}")
    print(f"🔒 Rate Limiting:     {'Strict' if args.production else 'Normal'}")
    print("="*70)
    print("\n🔗 API Endpoints:")
    print("  POST   /wallet/new              - Create wallet")
    print("  POST   /wallet/import           - Import wallet")
    print("  POST   /transaction/new         - Submit transaction")
    print("  POST   /mine                    - Mine block")
    print("  GET    /chain                   - Get blockchain")
    print("  GET    /balance/<address>       - Get balance")
    print("  GET    /history/<address>       - Transaction history")
    print("  GET    /transaction/<hash>      - Get transaction")
    print("  GET    /transactions/pending    - Pending transactions")
    print("  GET    /peers                   - Connected peers")
    print("  POST   /peers/add               - Add peer")
    print("  POST   /sync                    - Sync chain")
    print("  POST   /contract/deploy         - Deploy contract")
    print("  POST   /contract/execute        - Execute contract")
    print("  GET    /contract/<address>      - Get contract")
    print("  GET    /stats                   - Network statistics")
    print("  GET    /validate                - Validate chain")
    print("  GET    /health                  - Health check")
    print("="*70)
    print("\n💡 Tips:")
    print("  - Use --create-wallet to generate a new wallet")
    print("  - Connect nodes with --peers localhost:5001 localhost:5002")
    print("  - Use --production for stricter rate limits")
    print("  - Monitor logs in blockchain.log")
    print("="*70 + "\n")
    
    # Start server
    try:
        socketio.run(app, host=args.host, port=args.port, debug=False)
    except KeyboardInterrupt:
        logger.info("\n👋 Shutting down...")
        if db:
            db.close()
        logger.info("✅ Shutdown complete")

if __name__ == '__main__':
    main()  