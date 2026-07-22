"""
Green Giggle Network - Load Testing & Performance Benchmarks
Comprehensive performance testing suite
"""

import time
import threading
import requests
import statistics
from typing import List, Dict
from dataclasses import dataclass, asdict
from datetime import datetime
import json
import concurrent.futures

@dataclass
class TestResult:
    """Test result data"""
    test_name: str
    total_requests: int
    successful: int
    failed: int
    duration: float
    avg_response_time: float
    min_response_time: float
    max_response_time: float
    requests_per_second: float
    errors: List[str]

class LoadTester:
    """Load testing framework"""
    
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url
        self.results: List[TestResult] = []
        
    def test_endpoint(self, endpoint: str, method: str = "GET", 
                     data: Dict = None, num_requests: int = 100,
                     concurrent: int = 10) -> TestResult:
        """Test an endpoint with concurrent requests"""
        
        print(f"\n🧪 Testing {method} {endpoint}")
        print(f"   Requests: {num_requests}, Concurrency: {concurrent}")
        
        response_times = []
        successful = 0
        failed = 0
        errors = []
        
        start_time = time.time()
        
        def make_request():
            nonlocal successful, failed
            try:
                req_start = time.time()
                
                if method == "GET":
                    response = requests.get(f"{self.base_url}{endpoint}", timeout=10)
                elif method == "POST":
                    response = requests.post(
                        f"{self.base_url}{endpoint}",
                        json=data,
                        timeout=10
                    )
                
                req_time = time.time() - req_start
                response_times.append(req_time)
                
                if response.status_code < 400:
                    successful += 1
                else:
                    failed += 1
                    if len(errors) < 10:  # Limit error collection
                        errors.append(f"Status {response.status_code}")
                        
            except Exception as e:
                failed += 1
                req_time = time.time() - req_start
                response_times.append(req_time)
                if len(errors) < 10:
                    errors.append(str(e))
        
        # Execute concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent) as executor:
            futures = [executor.submit(make_request) for _ in range(num_requests)]
            concurrent.futures.wait(futures)
        
        duration = time.time() - start_time
        
        result = TestResult(
            test_name=f"{method} {endpoint}",
            total_requests=num_requests,
            successful=successful,
            failed=failed,
            duration=duration,
            avg_response_time=statistics.mean(response_times) if response_times else 0,
            min_response_time=min(response_times) if response_times else 0,
            max_response_time=max(response_times) if response_times else 0,
            requests_per_second=num_requests / duration if duration > 0 else 0,
            errors=errors
        )
        
        self.print_result(result)
        self.results.append(result)
        
        return result
    
    def print_result(self, result: TestResult):
        """Print test result"""
        success_rate = (result.successful / result.total_requests * 100) if result.total_requests > 0 else 0
        
        print(f"\n   Results:")
        print(f"   ✅ Successful: {result.successful}/{result.total_requests} ({success_rate:.1f}%)")
        print(f"   ⏱️  Duration: {result.duration:.2f}s")
        print(f"   📊 Avg Response: {result.avg_response_time*1000:.2f}ms")
        print(f"   ⚡ Throughput: {result.requests_per_second:.2f} req/s")
        
        if result.failed > 0:
            print(f"   ❌ Failed: {result.failed}")
            if result.errors:
                print(f"   🐛 Sample Errors: {result.errors[:3]}")
    
    def test_read_performance(self):
        """Test read operations"""
        print("\n" + "="*70)
        print("📖 READ PERFORMANCE TESTS")
        print("="*70)
        
        # Health check - light load
        self.test_endpoint("/health", num_requests=100, concurrent=10)
        
        # Stats - moderate load
        self.test_endpoint("/stats", num_requests=100, concurrent=10)
        
        # Chain - heavy load
        self.test_endpoint("/chain", num_requests=50, concurrent=5)
        
        # Balance check
        self.test_endpoint("/balance/0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb1", 
                          num_requests=100, concurrent=10)
    
    def test_write_performance(self):
        """Test write operations"""
        print("\n" + "="*70)
        print("✍️  WRITE PERFORMANCE TESTS")
        print("="*70)
        
        # Wallet creation
        self.test_endpoint("/wallet/new", method="POST", 
                          num_requests=20, concurrent=5)
        
        # Note: Transaction and mining tests would need valid data
        print("\n⚠️  Skipping transaction/mining tests (require valid wallets)")
    
    def test_sustained_load(self, duration_seconds: int = 60):
        """Sustained load test"""
        print("\n" + "="*70)
        print(f"⏰ SUSTAINED LOAD TEST ({duration_seconds}s)")
        print("="*70)
        
        start_time = time.time()
        request_count = 0
        error_count = 0
        
        endpoints = ["/health", "/stats", "/peers"]
        
        print("Running sustained load...")
        
        while time.time() - start_time < duration_seconds:
            endpoint = endpoints[request_count % len(endpoints)]
            
            try:
                response = requests.get(f"{self.base_url}{endpoint}", timeout=5)
                if response.status_code >= 400:
                    error_count += 1
                request_count += 1
            except:
                error_count += 1
            
            # Small delay to simulate real usage
            time.sleep(0.1)
        
        duration = time.time() - start_time
        
        print(f"\n   Total Requests: {request_count}")
        print(f"   Errors: {error_count}")
        print(f"   Success Rate: {(request_count-error_count)/request_count*100:.1f}%")
        print(f"   Avg Throughput: {request_count/duration:.2f} req/s")
    
    def test_spike_load(self):
        """Spike load test"""
        print("\n" + "="*70)
        print("📈 SPIKE LOAD TEST")
        print("="*70)
        
        print("Testing normal load (10 concurrent)...")
        self.test_endpoint("/stats", num_requests=50, concurrent=10)
        
        time.sleep(2)
        
        print("\n🔥 Applying SPIKE (50 concurrent)...")
        self.test_endpoint("/stats", num_requests=100, concurrent=50)
        
        time.sleep(2)
        
        print("\n📉 Back to normal load...")
        self.test_endpoint("/stats", num_requests=50, concurrent=10)
    
    def test_rate_limiting(self):
        """Test rate limiting"""
        print("\n" + "="*70)
        print("🚦 RATE LIMITING TEST")
        print("="*70)
        
        print("Making rapid requests to trigger rate limit...")
        
        rate_limited = False
        for i in range(100):
            try:
                response = requests.get(f"{self.base_url}/stats", timeout=5)
                if response.status_code == 429:
                    rate_limited = True
                    print(f"   ✅ Rate limit triggered after {i+1} requests")
                    break
            except:
                pass
        
        if not rate_limited:
            print("   ⚠️  Rate limit not triggered (may need more requests)")
    
    def run_comprehensive_test(self):
        """Run all performance tests"""
        print("\n" + "="*70)
        print("🚀 GREEN GIGGLE BLOCKCHAIN - PERFORMANCE BENCHMARK")
        print("="*70)
        print(f"Target: {self.base_url}")
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*70)
        
        # Check node is accessible
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            if response.status_code != 200:
                print("\n❌ Node is not accessible!")
                return
        except:
            print("\n❌ Cannot connect to node!")
            return
        
        # Run tests
        self.test_read_performance()
        self.test_write_performance()
        self.test_spike_load()
        self.test_rate_limiting()
        self.test_sustained_load(duration_seconds=30)
        
        # Generate report
        self.generate_report()
    
    def generate_report(self):
        """Generate performance report"""
        print("\n" + "="*70)
        print("📊 PERFORMANCE SUMMARY")
        print("="*70)
        
        if not self.results:
            print("No results to report")
            return
        
        total_requests = sum(r.total_requests for r in self.results)
        total_successful = sum(r.successful for r in self.results)
        total_failed = sum(r.failed for r in self.results)
        
        avg_response_times = [r.avg_response_time for r in self.results]
        overall_avg_response = statistics.mean(avg_response_times)
        
        throughputs = [r.requests_per_second for r in self.results]
        avg_throughput = statistics.mean(throughputs)
        max_throughput = max(throughputs)
        
        print(f"\n📈 Overall Statistics:")
        print(f"   Total Requests: {total_requests}")
        print(f"   Successful: {total_successful} ({total_successful/total_requests*100:.1f}%)")
        print(f"   Failed: {total_failed} ({total_failed/total_requests*100:.1f}%)")
        print(f"   Avg Response Time: {overall_avg_response*1000:.2f}ms")
        print(f"   Avg Throughput: {avg_throughput:.2f} req/s")
        print(f"   Peak Throughput: {max_throughput:.2f} req/s")
        
        # Performance rating
        print(f"\n⭐ Performance Rating:")
        
        if overall_avg_response < 0.1:
            rating = "Excellent 🚀"
        elif overall_avg_response < 0.5:
            rating = "Good ✅"
        elif overall_avg_response < 1.0:
            rating = "Fair ⚠️"
        else:
            rating = "Needs Improvement ❌"
        
        print(f"   Response Time: {rating}")
        
        if total_successful / total_requests > 0.99:
            rating = "Excellent 🚀"
        elif total_successful / total_requests > 0.95:
            rating = "Good ✅"
        elif total_successful / total_requests > 0.90:
            rating = "Fair ⚠️"
        else:
            rating = "Needs Improvement ❌"
        
        print(f"   Reliability: {rating}")
        
        # Bottleneck analysis
        print(f"\n🔍 Bottleneck Analysis:")
        slowest = max(self.results, key=lambda r: r.avg_response_time)
        print(f"   Slowest Endpoint: {slowest.test_name}")
        print(f"   Avg Response: {slowest.avg_response_time*1000:.2f}ms")
        
        if slowest.avg_response_time > 1.0:
            print(f"   ⚠️  Consider optimization")
        
        # Recommendations
        print(f"\n💡 Recommendations:")
        
        if overall_avg_response > 0.5:
            print("   • Consider adding caching")
            print("   • Optimize database queries")
            print("   • Consider horizontal scaling")
        
        if total_failed / total_requests > 0.05:
            print("   • Investigate error causes")
            print("   • Improve error handling")
            print("   • Consider retry mechanisms")
        
        if avg_throughput < 50:
            print("   • Optimize request processing")
            print("   • Consider async operations")
            print("   • Review rate limiting settings")
        
        print("="*70)
        
        # Export results
        self.export_results()
    
    def export_results(self, filename: str = None):
        """Export results to JSON"""
        if not filename:
            filename = f"load_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        data = {
            'timestamp': datetime.now().isoformat(),
            'target_url': self.base_url,
            'results': [asdict(r) for r in self.results]
        }
        
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"\n💾 Results exported to: {filename}")


class StressTest:
    """Stress testing scenarios"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
    
    def memory_leak_test(self, duration: int = 60):
        """Test for memory leaks"""
        print("\n🧠 Memory Leak Test")
        print(f"Duration: {duration}s")
        
        import psutil
        import os
        
        # Get process (would need PID of blockchain node)
        print("⚠️  Note: This requires monitoring the blockchain node process")
        print("   Use tools like 'top' or 'htop' to monitor memory usage")
    
    def database_stress_test(self):
        """Stress test database operations"""
        print("\n💾 Database Stress Test")
        print("Performing rapid read/write operations...")
        
        # This would test database performance
        print("⚠️  Implement with actual database operations")
    
    def network_partition_test(self):
        """Test network partition scenarios"""
        print("\n🌐 Network Partition Test")
        print("Testing node behavior during network issues...")
        
        # Simulate network delays
        print("⚠️  Requires network simulation tools")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Blockchain Load Testing')
    parser.add_argument('--url', type=str, default='http://localhost:5000',
                       help='Blockchain node URL')
    parser.add_argument('--test', type=str, choices=['read', 'write', 'spike', 'sustained', 'rate', 'all'],
                       default='all', help='Test type to run')
    parser.add_argument('--duration', type=int, default=30,
                       help='Duration for sustained test (seconds)')
    
    args = parser.parse_args()
    
    tester = LoadTester(args.url)
    
    if args.test == 'read':
        tester.test_read_performance()
    elif args.test == 'write':
        tester.test_write_performance()
    elif args.test == 'spike':
        tester.test_spike_load()
    elif args.test == 'sustained':
        tester.test_sustained_load(args.duration)
    elif args.test == 'rate':
        tester.test_rate_limiting()
    else:
        tester.run_comprehensive_test()


if __name__ == '__main__':
    main()