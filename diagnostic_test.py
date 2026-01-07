#!/usr/bin/env python3
"""
Diagnostic test to identify why load tests are failing
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from src.load_testing.load_tester import run_load_test

print("="*80)
print("DIAGNOSTIC TEST - 2 Users")
print("="*80)
print()

print("Running diagnostic test with 2 users to identify failures...")
print()

results = run_load_test(
    workflow_name="LoginLogout",
    json_path="recordings/LoginLogout/login_logout.json",
    num_users=2,
    ramp_up_time=5,
    max_workers=2
)

print()
print("="*80)
print("DIAGNOSTIC RESULTS")
print("="*80)
print(f"Total Users: {results['total_users']}")
print(f"Successful: {results['successful_tests']}")
print(f"Failed: {results['failed_tests']}")
print(f"Success Rate: {results['success_rate']:.2f}%")
print()

if results['errors']:
    print("ERROR MESSAGES:")
    print("-" * 80)
    unique_errors = {}
    for error in results['errors']:
        if error and error.strip():
            error_key = error[:150]  # Truncate for grouping
            unique_errors[error_key] = unique_errors.get(error_key, 0) + 1
    
    if unique_errors:
        for i, (error, count) in enumerate(unique_errors.items(), 1):
            print(f"{i}. [{count} times] {error}")
    else:
        print("All errors have empty messages - checking detailed results...")
        print()
        print("DETAILED RESULTS:")
        for result in results.get('detailed_results', [])[:5]:
            if not result.get('success'):
                print(f"  User {result['user_id']}: success={result['success']}, error='{result.get('error_message', '')}'")
else:
    print("No errors recorded")

print()
print("="*80)






