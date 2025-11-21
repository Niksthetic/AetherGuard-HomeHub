import requests
import sys
import json
from datetime import datetime
import time

class AetherGuardAPITester:
    def __init__(self, base_url="https://smart-hub-control-2.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_data = None
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status, data=None, auth_required=True):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        if auth_required and self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=10)

            success = response.status_code == expected_status
            
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                    return True, response_data
                except:
                    return True, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   Error: {error_data}")
                except:
                    print(f"   Error: {response.text}")
                
                self.failed_tests.append({
                    "test": name,
                    "expected": expected_status,
                    "actual": response.status_code,
                    "endpoint": endpoint
                })
                return False, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.failed_tests.append({
                "test": name,
                "error": str(e),
                "endpoint": endpoint
            })
            return False, {}

    def test_user_registration(self):
        """Test user registration"""
        test_user = f"testuser_{int(time.time())}"
        test_email = f"test_{int(time.time())}@example.com"
        
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data={
                "username": test_user,
                "email": test_email,
                "password": "TestPass123!"
            },
            auth_required=False
        )
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            self.user_data = response['user']
            print(f"   Registered user: {self.user_data['username']}")
            return True
        return False

    def test_user_login(self):
        """Test user login with existing credentials"""
        if not self.user_data:
            return False
            
        success, response = self.run_test(
            "User Login",
            "POST", 
            "auth/login",
            200,
            data={
                "email": self.user_data['email'],
                "password": "TestPass123!"
            },
            auth_required=False
        )
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            return True
        return False

    def test_sensor_endpoints(self):
        """Test sensor data endpoints"""
        # Test current sensor data
        success1, _ = self.run_test(
            "Get Current Sensor Data",
            "GET",
            "sensor/current",
            200
        )
        
        # Test sensor history
        success2, _ = self.run_test(
            "Get Sensor History",
            "GET",
            "sensor/history", 
            200
        )
        
        return success1 and success2

    def test_device_endpoints(self):
        """Test device control endpoints"""
        # Test get device status
        success1, _ = self.run_test(
            "Get Device Status",
            "GET",
            "device/status",
            200
        )
        
        # Test LED control
        success2, _ = self.run_test(
            "Control LED ON",
            "POST",
            "device/control",
            200,
            data={"device": "led", "status": True}
        )
        
        # Test Fan control
        success3, _ = self.run_test(
            "Control Fan ON with Speed",
            "POST", 
            "device/control",
            200,
            data={"device": "fan", "status": True, "speed": 75}
        )
        
        # Test Fan OFF
        success4, _ = self.run_test(
            "Control Fan OFF",
            "POST",
            "device/control", 
            200,
            data={"device": "fan", "status": False}
        )
        
        return success1 and success2 and success3 and success4

    def test_alerts_and_logs(self):
        """Test alerts and logs endpoints"""
        # Test alerts
        success1, _ = self.run_test(
            "Get Alerts",
            "GET",
            "alerts",
            200
        )
        
        # Test activity logs
        success2, _ = self.run_test(
            "Get Activity Logs",
            "GET",
            "logs",
            200
        )
        
        return success1 and success2

    def test_weather_api(self):
        """Test mock weather API"""
        success, response = self.run_test(
            "Get Weather Data",
            "GET",
            "weather",
            200
        )
        
        if success:
            # Verify weather data structure
            required_fields = ['temperature', 'condition', 'humidity', 'wind_speed']
            for field in required_fields:
                if field not in response:
                    print(f"❌ Missing field in weather response: {field}")
                    return False
            print(f"   Weather data complete: {response}")
        
        return success

    def test_websocket_endpoint(self):
        """Test WebSocket endpoint availability"""
        try:
            import websocket
            ws_url = self.base_url.replace('https://', 'wss://').replace('http://', 'ws://') + '/ws'
            print(f"\n🔍 Testing WebSocket Connection...")
            print(f"   URL: {ws_url}")
            
            ws = websocket.create_connection(ws_url, timeout=5)
            ws.close()
            print("✅ WebSocket connection successful")
            self.tests_run += 1
            self.tests_passed += 1
            return True
        except Exception as e:
            print(f"❌ WebSocket connection failed: {str(e)}")
            self.tests_run += 1
            self.failed_tests.append({
                "test": "WebSocket Connection",
                "error": str(e),
                "endpoint": "/ws"
            })
            return False

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting AetherGuard HomeHub Backend API Tests")
        print("=" * 60)
        
        # Test authentication flow
        if not self.test_user_registration():
            print("❌ Registration failed, stopping tests")
            return False
            
        if not self.test_user_login():
            print("❌ Login failed, stopping tests") 
            return False
        
        # Test all endpoints
        self.test_sensor_endpoints()
        self.test_device_endpoints()
        self.test_alerts_and_logs()
        self.test_weather_api()
        self.test_websocket_endpoint()
        
        # Print results
        print("\n" + "=" * 60)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.failed_tests:
            print("\n❌ Failed Tests:")
            for test in self.failed_tests:
                print(f"   - {test}")
        
        success_rate = (self.tests_passed / self.tests_run) * 100 if self.tests_run > 0 else 0
        print(f"📈 Success Rate: {success_rate:.1f}%")
        
        return self.tests_passed == self.tests_run

def main():
    tester = AetherGuardAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())