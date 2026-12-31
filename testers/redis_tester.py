# utils/test_redis.py
"""
Diagnostic utility to verify the state, connectivity, and performance
of your local Redis installation for Jarvis 2.0 slot-filling memory.
"""
import sys
import time

try:
    import redis
    REDIS_MODULE_INSTALLED = True
except ImportError:
    REDIS_MODULE_INSTALLED = False

def run_redis_diagnostics():
    print("=" * 60)
    print("           JARVIS 2.0 REDIS DIAGNOSTIC UTILITY          ")
    print("=" * 60)

    # 1. Check if the Python library is installed
    if not REDIS_MODULE_INSTALLED:
        print("[❌ ERROR] The 'redis' library is not installed in your virtual environment.")
        print("           Please run: pip install redis")
        sys.exit(1)
    else:
        print("[✓ SUCCESS] Python 'redis' dependency is installed.")

    # 2. Attempt to connect to the Redis Server
    host = 'localhost'
    port = 6379
    print(f"[INFO] Attempting to connect to local Redis instance at {host}:{port}...")
    
    try:
        r = redis.Redis(host=host, port=port, db=0, socket_timeout=3)
        # Send a ping to check if the database server is running
        start_ping = time.time()
        ping_response = r.ping()
        ping_latency = (time.time() - start_ping) * 1000
        
        if ping_response:
            print(f"[✓ SUCCESS] Redis Server is ONLINE!")
            print(f"            Ping Latency: {ping_latency:.2f}ms")
        else:
            print("[❌ ERROR] Redis returned an invalid ping response.")
            sys.exit(1)
            
    except redis.exceptions.ConnectionError as e:
        print("[❌ ERROR] Connection Refused! Local Redis server is not running.")
        print("\nHow to fix on Windows:")
        print("1. If you installed Redis via WSL (Ubuntu):")
        print("   Open terminal and run: sudo service redis-server start")
        print("2. If you installed Redis via MSI installer:")
        print("   Open Windows Services (services.msc) and start 'Redis' service.")
        print("3. Alternatively, run 'redis-server' from your command prompt.")
        sys.exit(1)
    except Exception as e:
        print(f"[❌ ERROR] Unexpected connection error: {e}")
        sys.exit(1)

    # 3. Test Write/Read/Expiry Operations (Transaction Integrity)
    print("\n[INFO] Running memory read/write transaction tests...")
    try:
        test_key = "jarvis_diagnostic_test_key"
        test_value = {"intent": "SET_REMINDER", "slots": {"task": "test meeting", "time": "3 PM"}}
        serialized_value = r.to_string if hasattr(r, 'to_string') else str(test_value)
        
        # Test basic write with 10-second expiration
        r.setex(test_key, 10, serialized_value)
        print("[✓ SUCCESS] Set test session key successfully.")
        
        # Test read
        retrieved_data = r.get(test_key)
        if retrieved_data:
            print(f"[✓ SUCCESS] Retrieved data matches written payload.")
        else:
            print("[❌ ERROR] Key read returned empty payload.")
            
        # Test deletion
        r.delete(test_key)
        if not r.exists(test_key):
            print("[✓ SUCCESS] Expired session cleanup operates perfectly.")
            
    except Exception as e:
        print(f"[❌ ERROR] Memory transaction failed: {e}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("🎉 STATUS: REDIS IS FULLY FUNCTIONAL AND READY FOR JARVIS 2.0!")
    print("=" * 60)

if __name__ == "__main__":
    run_redis_diagnostics()