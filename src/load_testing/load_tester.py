import os
import time
import json
import logging
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import List, Dict, Any
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Try to import psutil for system monitoring
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logging.warning("psutil not available - system resource monitoring disabled")

logger = logging.getLogger(__name__)

@dataclass
class LoadTestResult:
    """Data class for load test results"""
    user_id: int
    execution_time: float
    success: bool
    error_message: str = ""
    cpu_usage: float = 0.0
    memory_usage: float = 0.0

class LoadTester:
    """Load testing implementation for LMS workflows"""

    def __init__(self, workflow_name, json_path, config_path="config.json"):
        self.workflow_name = workflow_name
        self.json_path = json_path
        self.config_path = config_path
        self.results = []
        self.start_time = None

    def _load_config(self):
        """Load configuration from JSON file"""
        try:
            # Try multiple possible config paths
            config_paths = [
                self.config_path,
                "config.json",
                "src/utils/config.json"
            ]
            
            config = {}
            for path in config_paths:
                if os.path.exists(path):
                    with open(path, 'r') as f:
                        config = json.load(f)
                    logger.info(f"Loaded config from: {path}")
                    break
            
            if not config:
                logger.warning("No config file found, using defaults")
                
            return config
        except Exception as e:
            logger.error(f"Error loading config: {str(e)}")
            return {}

    def _create_driver(self, config):
        """Create WebDriver instance"""
        browser_type = config.get("browser", "chrome").lower()
        headless = config.get("headless", True)  # Default to headless for load testing

        if browser_type == "firefox":
            from selenium.webdriver.firefox.options import Options as FirefoxOptions
            options = FirefoxOptions()
            if headless:
                options.add_argument("--headless")
            driver = webdriver.Firefox(options=options)
        else:
            from selenium.webdriver.chrome.options import Options as ChromeOptions
            options = ChromeOptions()
            if headless:
                options.add_argument("--headless=new")
            options.add_argument("--start-maximized")
            options.add_argument("--disable-extensions")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-infobars")

            driver = webdriver.Chrome(options=options)

        # Set timeouts
        driver.set_page_load_timeout(30)
        driver.set_script_timeout(30)
        return driver

    def _run_single_user_test(self, user_id: int, config: Dict[str, Any]) -> LoadTestResult:
        """Run a single user test scenario"""
        start_time = time.time()
        cpu_usage = 0.0
        memory_usage = 0.0

        try:
            # Monitor system resources at start
            if PSUTIL_AVAILABLE:
                process = psutil.Process()
                cpu_start = process.cpu_percent(interval=0.1)
                mem_start = process.memory_info().rss / 1024 / 1024  # MB

            # Create driver instance for this user
            driver = self._create_driver(config)

            # Load and run the workflow
            # _execute_workflow will raise exception on failure
            self._execute_workflow(driver, config)
            
            # If we get here, workflow succeeded
            execution_time = time.time() - start_time

            # Monitor system resources at end
            if PSUTIL_AVAILABLE:
                cpu_end = process.cpu_percent(interval=0.1)
                mem_end = process.memory_info().rss / 1024 / 1024  # MB
                cpu_usage = (cpu_start + cpu_end) / 2
                memory_usage = (mem_start + mem_end) / 2

            return LoadTestResult(
                user_id=user_id,
                execution_time=execution_time,
                success=True,
                cpu_usage=cpu_usage,
                memory_usage=memory_usage
            )

        except Exception as e:
            execution_time = time.time() - start_time
            return LoadTestResult(
                user_id=user_id,
                execution_time=execution_time,
                success=False,
                error_message=str(e),
                cpu_usage=cpu_usage,
                memory_usage=memory_usage
            )
        finally:
            # Ensure driver is closed
            try:
                if 'driver' in locals():
                    driver.quit()
            except:
                pass

    def _execute_workflow(self, driver, config):
        """Execute the workflow using the JSON recording - uses the main runner for full action support"""
        try:
            # Use the existing runner which supports all action types (recaptcha, jsclick, etc.)
            from src.core.runner import run_actions
            
            # Create a browser wrapper for the driver
            class BrowserWrapper:
                def __init__(self, driver):
                    self._driver = driver
                def get_driver(self):
                    return self._driver
                def close(self):
                    pass  # Don't close driver here, it's managed by load tester
            
            browser = BrowserWrapper(driver)
            
            # Load the JSON recording
            with open(self.json_path, 'r') as f:
                actions = json.load(f)
            
            # Run using the main runner which handles all action types (recaptcha, jsclick, etc.)
            success = run_actions(browser, json_path=None, actions_list=actions)
            
            return success if success is not None else True

        except Exception as e:
            # Get detailed error message from Selenium exceptions
            error_msg = str(e)
            if not error_msg or error_msg.strip() == "" or error_msg == "Message: ":
                # Try to get more details from Selenium exception
                error_msg = f"{type(e).__name__}"
                if hasattr(e, 'msg') and e.msg:
                    error_msg += f": {e.msg}"
                elif hasattr(e, 'message') and e.message:
                    error_msg += f": {e.message}"
                elif hasattr(e, 'args') and e.args:
                    error_msg += f": {e.args[0] if e.args else 'Unknown error'}"
                else:
                    error_msg += ": Selenium WebDriver error (no message provided)"
            logger.error(f"Error executing workflow: {error_msg}")
            # Raise the exception so it can be caught and logged properly
            raise

    def run_load_test(self, num_users: int, ramp_up_time: int = 0, max_workers: int = None) -> Dict[str, Any]:
        """
        Run load test with specified number of concurrent users

        Args:
            num_users: Number of concurrent users to simulate
            ramp_up_time: Time in seconds to gradually increase users (0 = all at once)
            max_workers: Maximum number of concurrent threads (default: min(50, num_users))
        """
        self.start_time = time.time()
        self.results = []

        # Limit max_workers to prevent system overload
        if max_workers is None:
            max_workers = min(50, num_users)  # Cap at 50 concurrent threads
        
        logger.info(f"Starting load test: {self.workflow_name} with {num_users} users")
        logger.info(f"Using {max_workers} concurrent worker threads")

        # Load configuration
        config = self._load_config()

        # Monitor system resources before test
        if PSUTIL_AVAILABLE:
            system_cpu_start = psutil.cpu_percent(interval=0.1)
            system_memory = psutil.virtual_memory()
            logger.info(f"System CPU: {system_cpu_start}%, Memory: {system_memory.percent}%")

        if ramp_up_time > 0:
            # Gradual ramp-up
            users_per_second = num_users / ramp_up_time
            logger.info(f"Ramping up {num_users} users over {ramp_up_time} seconds")

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = []

                for user_id in range(num_users):
                    # Calculate delay for gradual ramp-up
                    delay = (user_id / users_per_second) if ramp_up_time > 0 else 0

                    # Schedule user test with delay
                    future = executor.submit(self._run_delayed_user_test, user_id, config, delay)
                    futures.append(future)
                    if (user_id + 1) % 10 == 0 or user_id == 0:
                        logger.info(f"User {user_id + 1}/{num_users} scheduled (delay: {delay:.2f}s)")

                # Collect results with progress tracking
                completed = 0
                for future in as_completed(futures):
                    try:
                        result = future.result()
                        self.results.append(result)
                        completed += 1
                        if completed % 10 == 0 or completed == num_users:
                            logger.info(f"Progress: {completed}/{num_users} users completed")
                    except Exception as e:
                        logger.error(f"Error collecting result: {str(e)}")
        else:
            # All users at once (but limited by max_workers)
            logger.info(f"Running {num_users} users with {max_workers} concurrent workers")

            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = []

                for user_id in range(num_users):
                    future = executor.submit(self._run_single_user_test, user_id, config)
                    futures.append(future)

                # Collect results with progress tracking
                completed = 0
                for future in as_completed(futures):
                    try:
                        result = future.result()
                        self.results.append(result)
                        completed += 1
                        if completed % 10 == 0 or completed == num_users:
                            logger.info(f"Progress: {completed}/{num_users} users completed")
                    except Exception as e:
                        logger.error(f"Error collecting result: {str(e)}")

        # Calculate summary statistics
        return self._generate_report()

    def _run_delayed_user_test(self, user_id: int, config: Dict[str, Any], delay: float) -> LoadTestResult:
        """Run a user test with specified delay"""
        if delay > 0:
            time.sleep(delay)
        return self._run_single_user_test(user_id, config)

    def _calculate_percentile(self, data: List[float], percentile: float) -> float:
        """Calculate percentile value from data"""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        index = int(len(sorted_data) * percentile / 100)
        if index >= len(sorted_data):
            index = len(sorted_data) - 1
        return sorted_data[index]

    def _generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive load test report"""
        total_time = time.time() - self.start_time

        successful_tests = [r for r in self.results if r.success]
        failed_tests = [r for r in self.results if not r.success]

        execution_times = [r.execution_time for r in self.results]
        cpu_usages = [r.cpu_usage for r in self.results if r.cpu_usage > 0]
        memory_usages = [r.memory_usage for r in self.results if r.memory_usage > 0]

        # Calculate percentiles
        p95_time = self._calculate_percentile(execution_times, 95) if execution_times else 0
        p99_time = self._calculate_percentile(execution_times, 99) if execution_times else 0

        report = {
            'workflow_name': self.workflow_name,
            'total_users': len(self.results),
            'successful_tests': len(successful_tests),
            'failed_tests': len(failed_tests),
            'success_rate': (len(successful_tests) / len(self.results)) * 100 if self.results else 0,
            'total_execution_time': total_time,
            'avg_response_time': statistics.mean(execution_times) if execution_times else 0,
            'min_response_time': min(execution_times) if execution_times else 0,
            'max_response_time': max(execution_times) if execution_times else 0,
            'median_response_time': statistics.median(execution_times) if execution_times else 0,
            'p95_response_time': p95_time,
            'p99_response_time': p99_time,
            'throughput': len(self.results) / total_time if total_time > 0 else 0,  # requests per second
            'avg_cpu_usage': statistics.mean(cpu_usages) if cpu_usages else 0.0,
            'avg_memory_usage': statistics.mean(memory_usages) if memory_usages else 0.0,
            'errors': [r.error_message for r in failed_tests],
            'test_timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'detailed_results': [{
                'user_id': r.user_id,
                'execution_time': r.execution_time,
                'success': r.success,
                'error_message': r.error_message
            } for r in self.results]
        }

        return report

def run_load_test(workflow_name: str, json_path: str, num_users: int, ramp_up_time: int = 0, max_workers: int = None) -> Dict[str, Any]:
    """
    Convenience function to run load test

    Args:
        workflow_name: Name of the workflow being tested
        json_path: Path to the JSON recording file
        num_users: Number of concurrent users
        ramp_up_time: Ramp-up time in seconds
        max_workers: Maximum number of concurrent threads (default: min(50, num_users))

    Returns:
        Dictionary containing load test results
    """
    tester = LoadTester(workflow_name, json_path)
    return tester.run_load_test(num_users, ramp_up_time, max_workers)
