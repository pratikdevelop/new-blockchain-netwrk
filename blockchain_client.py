"""
Green Giggle Network - Client & Testing Suite
Easy-to-use client for interacting with the blockchain
"""

import requests
import json
import time
from typing import Optional, List, Dict
from dataclasses import dataclass
import base64
from ecdsa import SigningKey, VerifyingKey, SECP256k1

class BlockchainClient:
    """Client for interacting with Green Giggle blockchain nodes"""
    
    def __init__(self, node_url: str = "http://localhost:5000"):
        self.node_url = node_url.rstrip('/')
        self.wallet = None
        
    def create_wallet(self) -> Dict:
        """Create a new wallet"""
        response = requests.post(f"{self.node_url}/wallet/new")
        data = response.json()
        
        if response.status_code == 201:
            print(f"\n💼 Wallet Created Successfully!")
            print(f"Address: {data['address']}")
            print(f"⚠️  Save your private key securely!")
            
            # Save to file
            filename = f"wallet_{data['address'][:8]}.json"
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)
            print(f"💾 Saved to: {filename}\n")
            
            self.wallet = data
            return data
        else:
            print(f"❌ Error: {data}")
            return {}
    
    def import_wallet(self, private_key: str) -> Dict:
        """Import wallet from private key"""
        response = requests.post(
            f"{self.node_url}/wallet/import",
            json={"private_key": private_key}
        )
        data = response.json()
        
        if response.status_code == 200:
            print(f"✅ Wallet imported: {data['address']}")
            self.wallet = {"address": data['address'], "private_key": private_key}
            return data
        else:
            print(f"❌ Error: {data}")
            return {}
    
    def load_wallet_from_file(self, filename: str) -> Dict:
        """Load wallet from JSON file"""
        try:
            with open(filename, 'r') as f:
                wallet_data = json.load(f)
            self.wallet = wallet_data
            print(f"✅ Wallet loaded from {filename}")
            print(f"Address: {wallet_data['address']}")
            return wallet_data
        except Exception as e:
            print(f"❌ Failed to load wallet: {e}")
            return {}
    
    def get_balance(self, address: Optional[str] = None) -> float:
        """Get balance for an address"""
        if not address and self.wallet:
            address = self.wallet['address']
        
        if not address:
            print("❌ No address provided")
            return 0.0
        
        response = requests.get(f"{self.node_url}/balance/{address}")
        data = response.json()
        
        if response.status_code == 200:
            balance = data['balance']
            print(f"💰 Balance: {balance} coins")
            return balance
        else:
            print(f"❌ Error: {data}")
            return 0.0
    
    def send_transaction(self, receiver: str, amount: float) -> Dict:
        """Send coins to another address"""
        if not self.wallet:
            print("❌ No wallet loaded. Create or import a wallet first.")
            return {}
        
        # Create transaction
        timestamp = time.time()
        
        # Sign transaction
        private_key = SigningKey.from_string(
            base64.b64decode(self.wallet['private_key']),
            curve=SECP256k1
        )
        
        # Calculate hash
        tx_data = f"{self.wallet['address']}{receiver}{amount}{timestamp}"
        tx_hash = __import__('hashlib').sha256(tx_data.encode()).hexdigest()
        
        # Sign
        signature = private_key.sign(tx_hash.encode())
        signature_b64 = base64.b64encode(signature).decode()
        
        # Submit transaction
        transaction = {
            "sender": self.wallet['address'],
            "receiver": receiver,
            "amount": amount,
            "timestamp": timestamp,
            "signature": signature_b64,
            "tx_hash": tx_hash
        }
        
        response = requests.post(
            f"{self.node_url}/transaction/new",
            json=transaction
        )
        data = response.json()
        
        if response.status_code == 201:
            print(f"✅ Transaction submitted!")
            print(f"Hash: {data['hash']}")
            print(f"From: {self.wallet['address'][:16]}...")
            print(f"To: {receiver[:16]}...")
            print(f"Amount: {amount} coins")
            return data
        else:
            print(f"❌ Transaction failed: {data}")
            return {}
    
    def mine_block(self) -> Dict:
        """Mine a new block"""
        if not self.wallet:
            print("❌ No wallet loaded. Mining rewards need a destination address.")
            return {}
        
        print("⛏️  Starting mining...")
        start_time = time.time()
        
        response = requests.post(
            f"{self.node_url}/mine",
            json={"miner_address": self.wallet['address']}
        )
        data = response.json()
        
        if response.status_code == 200:
            elapsed = time.time() - start_time
            print(f"✅ Block mined in {elapsed:.2f}s!")
            print(f"Block: {data['block']['index']}")
            print(f"Hash: {data['block']['hash'][:32]}...")
            print(f"Reward: {data['reward']} coins")
            return data
        else:
            print(f"❌ Mining failed: {data}")
            return {}
    
    def get_chain(self) -> List[Dict]:
        """Get the entire blockchain"""
        response = requests.get(f"{self.node_url}/chain")
        data = response.json()
        
        if response.status_code == 200:
            print(f"📦 Blockchain has {data['length']} blocks")
            return data['chain']
        else:
            print(f"❌ Error: {data}")
            return []
    
    def get_pending_transactions(self) -> List[Dict]:
        """Get pending transactions"""
        response = requests.get(f"{self.node_url}/transactions/pending")
        data = response.json()
        
        if response.status_code == 200:
            print(f"📋 {data['count']} pending transactions")
            return data['transactions']
        else:
            print(f"❌ Error: {data}")
            return []
    
    def get_transaction_history(self, address: Optional[str] = None) -> List[Dict]:
        """Get transaction history"""
        if not address and self.wallet:
            address = self.wallet['address']
        
        if not address:
            print("❌ No address provided")
            return []
        
        response = requests.get(f"{self.node_url}/history/{address}")
        data = response.json()
        
        if response.status_code == 200:
            print(f"📜 Transaction History ({data['count']} transactions)")
            for tx in data['transactions']:
                direction = "←" if tx['receiver'] == address else "→"
                print(f"  {direction} {tx['amount']} coins | Block {tx['block_index']} | {tx['confirmations']} confirmations")
            return data['transactions']
        else:
            print(f"❌ Error: {data}")
            return []
    
    def get_stats(self) -> Dict:
        """Get blockchain statistics"""
        response = requests.get(f"{self.node_url}/stats")
        data = response.json()
        
        if response.status_code == 200:
            print("\n📊 Blockchain Statistics")
            print(f"  Blocks: {data['blocks']}")
            print(f"  Difficulty: {data['difficulty']}")
            print(f"  Pending TX: {data['pending_transactions']}")
            print(f"  Peers: {data['peers']}")
            print(f"  Valid: {'✅' if data['is_valid'] else '❌'}")
            print(f"  Mining Reward: {data['mining_reward']} coins")
            print(f"  Total Supply: {data.get('total_supply', 0)} coins\n")
            return data
        else:
            print(f"❌ Error: {data}")
            return {}
    
    def add_peer(self, peer_url: str) -> Dict:
        """Add a peer node"""
        response = requests.post(
            f"{self.node_url}/peers/add",
            json={"peer": peer_url}
        )
        data = response.json()
        
        if response.status_code == 200:
            print(f"✅ Peer added: {peer_url}")
            print(f"Total peers: {len(data['peers'])}")
            return data
        else:
            print(f"❌ Error: {data}")
            return {}
    
    def get_peers(self) -> List[str]:
        """Get connected peers"""
        response = requests.get(f"{self.node_url}/peers")
        data = response.json()
        
        if response.status_code == 200:
            print(f"🌐 Connected Peers ({len(data['peers'])})")
            for peer in data['peers']:
                print(f"  • {peer}")
            return data['peers']
        else:
            print(f"❌ Error: {data}")
            return []
    
    def deploy_contract(self, code: str) -> str:
        """Deploy a smart contract"""
        if not self.wallet:
            print("❌ No wallet loaded")
            return ""
        
        response = requests.post(
            f"{self.node_url}/contract/deploy",
            json={"code": code, "owner": self.wallet['address']}
        )
        data = response.json()
        
        if response.status_code == 201:
            print(f"📜 Contract deployed!")
            print(f"Address: {data['address']}")
            return data['address']
        else:
            print(f"❌ Error: {data}")
            return ""
    
    def execute_contract(self, contract_address: str, function: str, params: Dict) -> Dict:
        """Execute a smart contract function"""
        if not self.wallet:
            print("❌ No wallet loaded")
            return {}
        
        response = requests.post(
            f"{self.node_url}/contract/execute",
            json={
                "address": contract_address,
                "function": function,
                "params": params,
                "caller": self.wallet['address']
            }
        )
        data = response.json()
        
        if response.status_code == 200:
            if data.get('success'):
                print(f"✅ Contract executed successfully")
                print(f"Result: {data.get('result')}")
            else:
                print(f"❌ Contract execution failed: {data.get('error')}")
            return data
        else:
            print(f"❌ Error: {data}")
            return {}


def interactive_menu():
    """Interactive CLI menu"""
    print("\n" + "="*60)
    print("🚀 Green Giggle Blockchain Client")
    print("="*60)
    
    node_url = input("\nEnter node URL (default: http://localhost:5000): ").strip()
    if not node_url:
        node_url = "http://localhost:5000"
    
    client = BlockchainClient(node_url)
    
    while True:
        print("\n" + "="*60)
        print("📋 MENU")
        print("="*60)
        print("1.  Create New Wallet")
        print("2.  Import Wallet")
        print("3.  Load Wallet from File")
        print("4.  Check Balance")
        print("5.  Send Transaction")
        print("6.  Mine Block")
        print("7.  View Blockchain")
        print("8.  View Pending Transactions")
        print("9.  Transaction History")
        print("10. Network Stats")
        print("11. View Peers")
        print("12. Add Peer")
        print("13. Deploy Smart Contract")
        print("14. Execute Smart Contract")
        print("0.  Exit")
        print("="*60)
        
        choice = input("\nEnter your choice: ").strip()
        
        try:
            if choice == "1":
                client.create_wallet()
            
            elif choice == "2":
                private_key = input("Enter private key: ").strip()
                client.import_wallet(private_key)
            
            elif choice == "3":
                filename = input("Enter wallet filename: ").strip()
                client.load_wallet_from_file(filename)
            
            elif choice == "4":
                address = input("Enter address (blank for current wallet): ").strip()
                client.get_balance(address if address else None)
            
            elif choice == "5":
                receiver = input("Receiver address: ").strip()
                amount = float(input("Amount: ").strip())
                client.send_transaction(receiver, amount)
            
            elif choice == "6":
                client.mine_block()
            
            elif choice == "7":
                chain = client.get_chain()
                print(f"\n📦 Latest blocks:")
                for block in chain[-5:]:
                    print(f"  Block {block['index']}: {len(block['transactions'])} txs | {block['hash'][:32]}...")
            
            elif choice == "8":
                client.get_pending_transactions()
            
            elif choice == "9":
                address = input("Enter address (blank for current wallet): ").strip()
                client.get_transaction_history(address if address else None)
            
            elif choice == "10":
                client.get_stats()
            
            elif choice == "11":
                client.get_peers()
            
            elif choice == "12":
                peer_url = input("Enter peer URL (e.g., localhost:5001): ").strip()
                client.add_peer(peer_url)
            
            elif choice == "13":
                print("\nEnter contract code (Python). Type 'END' on a new line to finish:")
                lines = []
                while True:
                    line = input()
                    if line.strip() == "END":
                        break
                    lines.append(line)
                code = "\n".join(lines)
                client.deploy_contract(code)
            
            elif choice == "14":
                contract_address = input("Contract address: ").strip()
                function = input("Function name: ").strip()
                params_str = input("Parameters (JSON): ").strip()
                params = json.loads(params_str) if params_str else {}
                client.execute_contract(contract_address, function, params)
            
            elif choice == "0":
                print("\n👋 Goodbye!")
                break
            
            else:
                print("❌ Invalid choice")
        
        except Exception as e:
            print(f"❌ Error: {e}")
        
        input("\nPress Enter to continue...")


def run_test_scenario():
    """Run automated test scenario"""
    print("\n" + "="*60)
    print("🧪 Running Test Scenario")
    print("="*60)
    
    client = BlockchainClient("http://localhost:5000")
    
    # Step 1: Create wallets
    print("\n📝 Step 1: Creating wallets...")
    wallet1 = client.create_wallet()
    
    client2 = BlockchainClient("http://localhost:5000")
    wallet2 = client2.create_wallet()
    
    # Step 2: Mine initial blocks for wallet1
    print("\n📝 Step 2: Mining blocks for initial funds...")
    for i in range(3):
        print(f"\nMining block {i+1}/3...")
        client.mine_block()
        time.sleep(1)
    
    # Step 3: Check balances
    print("\n📝 Step 3: Checking balances...")
    balance1 = client.get_balance()
    balance2 = client2.get_balance()
    
    # Step 4: Send transaction
    print("\n📝 Step 4: Sending transaction...")
    if balance1 > 0:
        client.send_transaction(wallet2['address'], 25.0)
    
    # Step 5: Mine transaction
    print("\n📝 Step 5: Mining transaction...")
    client.mine_block()
    
    # Step 6: Check final balances
    print("\n📝 Step 6: Final balances...")
    client.get_balance()
    client2.get_balance()
    
    # Step 7: View stats
    print("\n📝 Step 7: Network statistics...")
    client.get_stats()
    
    print("\n" + "="*60)
    print("✅ Test Scenario Complete!")
    print("="*60)


def main():
    """Main entry point"""
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        run_test_scenario()
    else:
        interactive_menu()

if __name__ == "__main__":
    main()