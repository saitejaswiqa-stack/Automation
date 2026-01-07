#!/usr/bin/env python3
"""
Performance Testing Script for 100 Users
Runs comprehensive load testing with 100 concurrent users and generates detailed report
"""
import sys
import os
import json
import logging
from datetime import datetime

# Add the project root to Python path
project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, project_root)

from src.load_testing.load_tester import run_load_test

# Setup logging
log_file = f"load_test_execution_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

# Static configuration for this run
NUM_USERS = 100
RAMP_UP_TIME = 120  # seconds
MAX_WORKERS = 50
WORKFLOW_NAME = "LoginLogout"
JSON_RECORDING = "recordings/LoginLogout/login_logout.json"
RESULTS_FILE = "load_test_results.json"
WAIT_FOR_CONFIRMATION = False


def print_banner():
    """Print startup banner"""
    print("=" * 80)
    print("PERFORMANCE TESTING - 100 USERS".center(80))
    print("=" * 80)
    print()
    print("This script will:")
    print("  - Simulate 100 concurrent users")
    print(f"  - Execute the {WORKFLOW_NAME} workflow for each user")
    print("  - Monitor system resources (CPU/Memory)")
    print("  - Generate comprehensive performance report")
    print()
    print("=" * 80)
    print()


def main():
    """Run performance test with fixed configuration"""
    print_banner()

    logger.info("=== Starting Performance Test: 100 Users ===")
    logger.info("Test Configuration:")
    logger.info("  - Total Users: %s", NUM_USERS)
    logger.info("  - Ramp-up Time: %s seconds", RAMP_UP_TIME)
    logger.info("  - Max Concurrent Workers: %s", MAX_WORKERS)
    logger.info("  - Workflow: %s", WORKFLOW_NAME)
    logger.info("  - JSON Recording: %s", JSON_RECORDING)
    logger.info("  - Log File: %s", log_file)

    try:
        estimated_time = (RAMP_UP_TIME + (NUM_USERS / MAX_WORKERS * 30)) / 60.0
        print("WARNING: Estimated test duration ~{0:.1f} minutes".format(estimated_time))
        print("   This may take longer depending on system performance.")
        print()
        if WAIT_FOR_CONFIRMATION:
            input("Press Enter to start the test (Ctrl+C to cancel)...")
            print()

        logger.info("Starting load test execution...")
        start_time = datetime.now()

        results = run_load_test(
            workflow_name=WORKFLOW_NAME,
            json_path=JSON_RECORDING,
            num_users=NUM_USERS,
            ramp_up_time=RAMP_UP_TIME,
            max_workers=MAX_WORKERS
        )

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        print()
        print("=" * 80)
        print("TEST RESULTS".center(80))
        print("=" * 80)
        print()

        logger.info("=== Performance Test Results ===")
        logger.info("Test Duration: %.2f seconds (%.2f minutes)", duration, duration / 60.0)
        logger.info("Total Users: %s", results['total_users'])
        logger.info("Successful Tests: %s", results['successful_tests'])
        logger.info("Failed Tests: %s", results['failed_tests'])
        logger.info("Success Rate: %.2f%%", results['success_rate'])
        logger.info("Total Execution Time: %.2fs", results['total_execution_time'])
        print()

        logger.info("=== Response Time Metrics ===")
        logger.info("Average Response Time: %.2fs", results['avg_response_time'])
        logger.info("Min Response Time: %.2fs", results['min_response_time'])
        logger.info("Max Response Time: %.2fs", results['max_response_time'])
        logger.info("Median Response Time: %.2fs", results['median_response_time'])
        logger.info("95th Percentile: %.2fs", results.get('p95_response_time', 0))
        logger.info("99th Percentile: %.2fs", results.get('p99_response_time', 0))
        print()

        logger.info("=== Performance Metrics ===")
        logger.info("Throughput: %.2f requests/second", results['throughput'])
        logger.info("Average CPU Usage: %.2f%%", results.get('avg_cpu_usage', 0))
        logger.info("Average Memory Usage: %.2f MB", results.get('avg_memory_usage', 0))
        print()

        if results['errors']:
            logger.warning("=== Errors Encountered (%s) ===", len(results['errors']))
            unique_errors = {}
            for error in results['errors']:
                key = str(error)[:200]
                unique_errors[key] = unique_errors.get(key, 0) + 1

            for index, (error_text, count) in enumerate(list(unique_errors.items())[:10], start=1):
                logger.warning("  %d. %s (occurred %d times)", index, error_text, count)

            if len(unique_errors) > 10:
                logger.warning("  ... and %d more unique error types", len(unique_errors) - 10)
            print()

        with open(RESULTS_FILE, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        logger.info("Results saved to: %s", RESULTS_FILE)
        logger.info("Execution log saved to: %s", log_file)

        print()
        print("=" * 80)
        print("GENERATING PERFORMANCE TEST REPORT...".center(80))
        print("=" * 80)
        print()

        try:
            from generate_performance_test_report import PerformanceTestReportGenerator

            generator = PerformanceTestReportGenerator()
            report_path = generator.generate_pdf_report()

            if report_path:
                logger.info("Performance test report generated: %s", report_path)
                print("Report saved as: {0}".format(report_path))
            else:
                logger.warning("Failed to generate PDF report")
        except Exception as exc:
            logger.error("Error generating PDF report: %s", str(exc))
            import traceback
            traceback.print_exc()

        print()
        print("=" * 80)
        if results['success_rate'] >= 80:
            print("PERFORMANCE TEST PASSED")
            print("Success rate: {0:.2f}% (threshold: 80%)".format(results['success_rate']))
            return True
        else:
            print("PERFORMANCE TEST FAILED")
            print("Success rate: {0:.2f}% (threshold: 80%)".format(results['success_rate']))
            print("Review errors and system resources before production deployment.")
            return False

    except KeyboardInterrupt:
        logger.warning("Test interrupted by user")
        print("\nTest was cancelled. Partial results may be available in the log file.")
        return False
    except Exception as exc:
        logger.error("Performance test execution failed: %s", str(exc))
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    print()
    print("=" * 80)
    sys.exit(0 if success else 1)



