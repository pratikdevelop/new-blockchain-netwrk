"""
Green Giggle Network - Comprehensive API Testing Suite
Automated tests for all blockchain endpoints
"""

import requests
import json
import time
import unittest
from typing import Dict, Optional
import base64
from ecdsa import SigningKey, SECP256k1
import hashlib
import secrets

class BlockchainAPITester:
    """Main API testing class"""
    
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url
        self.wallet = None
        self.test_results = []
        
    def log_test(self, test_name: str, passed: bool, message: str = ""):
        """Log test result"""
        status = "✅ PASS" if passed else "❌ FAIL"
        result = f"{status} | {test_name}"
        if message:
            result += f" | {message}"
        print(result)
        self.test_results.append({
            'test': test_name,
            'passed': passed,
            'message': message
        })
    
    def test_health_check(self):
        """Test health endpoint"""
        try:
            response = requests.get(f"{self.base_url}/health")
            assert response.status_code == 200
            data = response.json()
            assert 'status' in data
            assert data['status'] == 'healthy'
            self.log_test("Health Check", True, "Node is healthy")
        except Exception as e:
            self.log_test("Health Check", False, str(e))
    
    def test_get_chain(self):
        """Test get blockchain"""
        try:
            response = requests.get(f"{self.base_url}/chain")
            assert response.status_code == 200
            data = response.json()
            assert 'chain' in data
            assert 'length' in data
            assert isinstance(data['chain'], list)
            assert data['length'] > 0
            self.log_test("Get Chain", True, f"Chain has {data['length']} blocks")
        except Exception as e:
            self.log_test("Get Chain", False, str(e))
    
    def test_get_stats(self):
        """Test get statistics"""
        try:
            response = requests.get(f"{self.base_url}/stats")
            assert response.status_code == 200
            data = response.json()
            
            required_fields = ['blocks', 'difficulty', 'pending_transactions', 
                             'is_valid', 'mining_reward', 'total_supply']
            
            for field in required_fields:
                assert field in data, f"Missing field: {field}"
            
            assert isinstance(data['blocks'], int)
            assert isinstance(data['difficulty'], int)
            assert isinstance(data['is_valid'], bool)
            
            self.log_test("Get Stats", True, 
                         f"Blocks: {data['blocks']}, Difficulty: {data['difficulty']}")
        except Exception as e:
            self.log_test("Get Stats", False, str(e))
    
    def test_create_wallet(self):
        """Test wallet creation"""
        try:
            response = requests.post(f"{self.base_url}/wallet/new")
            assert response.status_code == 201
            data = response.json()
            
            assert 'address' in data
            assert 'private_key' in data
            assert data['address'].startswith('0x')
            assert len(data['address']) == 42
            
            self.wallet = data
            self.log_test("Create Wallet", True, f"Address: {data['address'][:16]}...")
        except Exception as e:
            self.log_test("Create Wallet", False, str(e))
    
    def test_import_wallet(self):
        """Test wallet import"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            response = requests.post(
                f"{self.base_url}/wallet/import",
                json={'private_key': self.wallet['private_key']}
            )
            assert response.status_code == 200
            data = response.json()
            assert 'address' in data
            assert data['address'] == self.wallet['address']
            
            self.log_test("Import Wallet", True, "Wallet imported successfully")
        except Exception as e:
            self.log_test("Import Wallet", False, str(e))
    
    def test_get_balance(self):
        """Test balance check"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            response = requests.get(f"{self.base_url}/balance/{self.wallet['address']}")
            assert response.status_code == 200
            data = response.json()
            
            assert 'balance' in data
            assert 'address' in data
            assert isinstance(data['balance'], (int, float))
            
            self.log_test("Get Balance", True, f"Balance: {data['balance']} GGC")
        except Exception as e:
            self.log_test("Get Balance", False, str(e))
    
    def test_invalid_address_balance(self):
        """Test invalid address rejection"""
        try:
            response = requests.get(f"{self.base_url}/balance/invalid_address")
            assert response.status_code == 400
            self.log_test("Invalid Address Rejection", True, "Invalid address rejected")
        except Exception as e:
            self.log_test("Invalid Address Rejection", False, str(e))
    
    def test_mining(self):
        """Test mining functionality"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            print("\n⛏️  Mining block (this may take a moment)...")
            start_time = time.time()
            
            response = requests.post(
                f"{self.base_url}/mine",
                json={'miner_address': self.wallet['address']}
            )
            
            elapsed = time.time() - start_time
            
            assert response.status_code == 200
            data = response.json()
            
            assert 'block' in data
            assert 'reward' in data
            assert 'message' in data
            
            block = data['block']
            assert 'index' in block
            assert 'hash' in block
            assert 'transactions' in block
            
            self.log_test("Mining", True, 
                         f"Block #{block['index']} mined in {elapsed:.2f}s, Reward: {data['reward']}")
        except Exception as e:
            self.log_test("Mining", False, str(e))
    
    def test_transaction_creation(self):
        """Test transaction creation and submission"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            # Create a second wallet as receiver
            response = requests.post(f"{self.base_url}/wallet/new")
            receiver_wallet = response.json()
            
            # Create transaction
            timestamp = time.time()
            nonce = secrets.token_hex(16)
            amount = 10.0
            
            tx_data = f"{self.wallet['address']}{receiver_wallet['address']}{amount}{timestamp}{nonce}"
            tx_hash = hashlib.sha256(tx_data.encode()).hexdigest()
            
            # Sign transaction
            private_key = SigningKey.from_string(
                base64.b64decode(self.wallet['private_key']),
                curve=SECP256k1
            )
            signature = private_key.sign(tx_hash.encode())
            signature_b64 = base64.b64encode(signature).decode()
            
            # Submit transaction
            transaction = {
                "sender": self.wallet['address'],
                "receiver": receiver_wallet['address'],
                "amount": amount,
                "timestamp": timestamp,
                "nonce": nonce,
                "signature": signature_b64,
                "tx_hash": tx_hash,
                "gas_price": 0.001
            }
            
            response = requests.post(
                f"{self.base_url}/transaction/new",
                json=transaction
            )
            
            # Note: This might fail if balance is insufficient
            if response.status_code == 201:
                data = response.json()
                assert 'hash' in data
                self.log_test("Transaction Creation", True, f"TX Hash: {data['hash'][:16]}...")
            else:
                error = response.json().get('error', 'Unknown error')
                self.log_test("Transaction Creation", False, f"Expected failure: {error}")
        except Exception as e:
            self.log_test("Transaction Creation", False, str(e))
    
    def test_pending_transactions(self):
        """Test pending transactions endpoint"""
        try:
            response = requests.get(f"{self.base_url}/transactions/pending")
            assert response.status_code == 200
            data = response.json()
            
            assert 'count' in data
            assert 'transactions' in data
            assert isinstance(data['transactions'], list)
            
            self.log_test("Pending Transactions", True, 
                         f"{data['count']} pending transactions")
        except Exception as e:
            self.log_test("Pending Transactions", False, str(e))
    
    def test_transaction_history(self):
        """Test transaction history"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            response = requests.get(f"{self.base_url}/history/{self.wallet['address']}")
            assert response.status_code == 200
            data = response.json()
            
            assert 'transactions' in data
            assert 'count' in data
            assert isinstance(data['transactions'], list)
            
            self.log_test("Transaction History", True, 
                         f"{data['count']} transactions in history")
        except Exception as e:
            self.log_test("Transaction History", False, str(e))
    
    def test_peers(self):
        """Test peer management"""
        try:
            response = requests.get(f"{self.base_url}/peers")
            assert response.status_code == 200
            data = response.json()
            
            assert 'peers' in data
            assert isinstance(data['peers'], list)
            
            self.log_test("Get Peers", True, f"{len(data['peers'])} connected peers")
        except Exception as e:
            self.log_test("Get Peers", False, str(e))
    
    def test_chain_validation(self):
        """Test chain validation"""
        try:
            response = requests.get(f"{self.base_url}/validate")
            assert response.status_code == 200
            data = response.json()
            
            assert 'valid' in data
            assert 'message' in data
            assert isinstance(data['valid'], bool)
            
            self.log_test("Chain Validation", True, 
                         f"Chain is {'valid' if data['valid'] else 'invalid'}")
        except Exception as e:
            self.log_test("Chain Validation", False, str(e))
    
    def test_contract_deployment(self):
        """Test smart contract deployment"""
        try:
            if not self.wallet:
                self.test_create_wallet()
            
            contract_code = """
def transfer(params):
    if params['amount'] > 0:
        state['balance'] = state.get('balance', 0) + params['amount']
        return {'success': True, 'balance': state['balance']}
    return {'success': False}
"""
            
            response = requests.post(
                f"{self.base_url}/contract/deploy",
                json={
                    'code': contract_code,
                    'owner': self.wallet['address']
                }
            )
            
            assert response.status_code == 201
            data = response.json()
            
            assert 'address' in data
            assert 'message' in data
            assert data['address'].startswith('0x')
            
            self.log_test("Contract Deployment", True, 
                         f"Contract deployed at {data['address'][:16]}...")
            
            return data['address']
        except Exception as e:
            self.log_test("Contract Deployment", False, str(e))
            return None
    
    def test_contract_execution(self):
        """Test smart contract execution"""
        try:
            contract_address = self.test_contract_deployment()
            
            if not contract_address:
                self.log_test("Contract Execution", False, "No contract to test")
                return
            
            response = requests.post(
                f"{self.base_url}/contract/execute",
                json={
                    'address': contract_address,
                    'function': 'transfer',
                    'params': {'amount': 100},
                    'caller': self.wallet['address']
                }
            )
            
            assert response.status_code == 200
            data = response.json()
            
            assert 'success' in data
            
            if data['success']:
                self.log_test("Contract Execution", True, "Contract executed successfully")
            else:
                self.log_test("Contract Execution", False, data.get('error', 'Unknown error'))
        except Exception as e:
            self.log_test("Contract Execution", False, str(e))
    
    def test_rate_limiting(self):
        """Test rate limiting"""
        try:
            print("\n⏱️  Testing rate limiting (making 15 rapid requests)...")
            
            rate_limited = False
            for i in range(15):
                response = requests.get(f"{self.base_url}/stats")
                if response.status_code == 429:
                    rate_limited = True
                    break
            
            if rate_limited:
                self.log_test("Rate Limiting", True, "Rate limiting is working")
            else:
                self.log_test("Rate Limiting", False, "Rate limit not triggered (may need more requests)")
        except Exception as e:
            self.log_test("Rate Limiting", False, str(e))
    
    def run_all_tests(self):
        """Run all tests"""
        print("\n" + "="*70)
        print("🧪 GREEN GIGGLE BLOCKCHAIN - API TEST SUITE")
        print("="*70 + "\n")
        
        tests = [
            self.test_health_check,
            self.test_get_chain,
            self.test_get_stats,
            self.test_create_wallet,
            self.test_import_wallet,
            self.test_get_balance,
            self.test_invalid_address_balance,
            self.test_pending_transactions,
            self.test_peers,
            self.test_chain_validation,
            self.test_mining,
            self.test_transaction_history,
            self.test_transaction_creation,
            self.test_contract_deployment,
            self.test_contract_execution,
            self.test_rate_limiting
        ]
        
        for test in tests:
            try:
                test()
            except Exception as e:
                print(f"❌ Test crashed: {test.__name__} - {str(e)}")
        
        # Summary
        print("\n" + "="*70)
        print("📊 TEST SUMMARY")
        print("="*70)
        
        passed = sum(1 for r in self.test_results if r['passed'])
        total = len(self.test_results)
        percentage = (passed / total * 100) if total > 0 else 0
        
        print(f"\nTotal Tests: {total}")
        print(f"Passed: {passed} ✅")
        print(f"Failed: {total - passed} ❌")
        print(f"Success Rate: {percentage:.1f}%")
        
        if percentage == 100:
            print("\n🎉 All tests passed! Blockchain is functioning perfectly!")
        elif percentage >= 80:
            print("\n✅ Most tests passed! Minor issues detected.")
        elif percentage >= 50:
            print("\n⚠️  Some tests failed. Review the blockchain configuration.")
        else:
            print("\n❌ Critical issues detected. Check blockchain node.")
        
        print("="*70 + "\n")
        
        return self.test_results
    
    def generate_postman_collection(self, filename: str = "blockchain_api.postman.json"):
        """Generate Postman collection"""
        collection = {
            "info": {
                "name": "Green Giggle Blockchain API",
                "description": "Complete API collection for Green Giggle blockchain",
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
            },
            "item": [
                {
                    "name": "Health",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/health",
                            "host": ["{{base_url}}"],
                            "path": ["health"]
                        }
                    }
                },
                {
                    "name": "Get Chain",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/chain",
                            "host": ["{{base_url}}"],
                            "path": ["chain"]
                        }
                    }
                },
                {
                    "name": "Get Stats",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/stats",
                            "host": ["{{base_url}}"],
                            "path": ["stats"]
                        }
                    }
                },
                {
                    "name": "Create Wallet",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {"mode": "raw", "raw": "{}"},
                        "url": {
                            "raw": "{{base_url}}/wallet/new",
                            "host": ["{{base_url}}"],
                            "path": ["wallet", "new"]
                        }
                    }
                },
                {
                    "name": "Get Balance",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/balance/{{address}}",
                            "host": ["{{base_url}}"],
                            "path": ["balance", "{{address}}"]
                        }
                    }
                },
                {
                    "name": "Mine Block",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({"miner_address": "{{address}}"})
                        },
                        "url": {
                            "raw": "{{base_url}}/mine",
                            "host": ["{{base_url}}"],
                            "path": ["mine"]
                        }
                    }
                },
                {
                    "name": "Send Transaction",
                    "request": {
                        "method": "POST",
                        "header": [{"key": "Content-Type", "value": "application/json"}],
                        "body": {
                            "mode": "raw",
                            "raw": json.dumps({
                                "sender": "{{address}}",
                                "receiver": "0x...",
                                "amount": 10.0,
                                "timestamp": time.time(),
                                "nonce": secrets.token_hex(16),
                                "signature": "...",
                                "tx_hash": "...",
                                "gas_price": 0.001
                            })
                        },
                        "url": {
                            "raw": "{{base_url}}/transaction/new",
                            "host": ["{{base_url}}"],
                            "path": ["transaction", "new"]
                        }
                    }
                },
                {
                    "name": "Get Pending Transactions",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/transactions/pending",
                            "host": ["{{base_url}}"],
                            "path": ["transactions", "pending"]
                        }
                    }
                },
                {
                    "name": "Validate Chain",
                    "request": {
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{base_url}}/validate",
                            "host": ["{{base_url}}"],
                            "path": ["validate"]
                        }
                    }
                }
            ],
            "variable": [
                {
                    "key": "base_url",
                    "value": self.base_url,
                    "type": "string"
                },
                {
                    "key": "address",
                    "value": "",
                    "type": "string"
                }
            ]
        }
        
        with open(filename, 'w') as f:
            json.dump(collection, f, indent=2)
        
        print(f"\n📦 Postman collection saved to: {filename}")
        print("   Import this file into Postman to test the API!")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Blockchain API Testing Suite')
    parser.add_argument('--url', type=str, default='http://localhost:5000',
                       help='Blockchain node URL (default: http://localhost:5000)')
    parser.add_argument('--generate-postman', action='store_true',
                       help='Generate Postman collection')
    
    args = parser.parse_args()
    
    tester = BlockchainAPITester(args.url)
    
    if args.generate_postman:
        tester.generate_postman_collection()
    else:
        tester.run_all_tests()


if __name__ == '__main__':
    main()