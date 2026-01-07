#!/usr/bin/env python3
"""
Run all 10 workflows (4 positive + 6 negative) and generate comprehensive report
"""
import subprocess
import sys
import os
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Add project root to Python path
project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, project_root)

print("="*80)
print(" RUNNING ALL 10 WORKFLOWS (4 POSITIVE + 6 NEGATIVE)")
print("="*80)

# Define all workflows
all_workflows = [
    # Positive workflows
    'LoginLogout/login_logout',
    'ForgetPassword/forget_password',
    'ChangeUser/change_user',
    'Resend_OTP/resend_otp',
    # Negative workflows
    'LoginLogout/login_invalid_negative',
    'ForgetPassword/forget_password_invalid_username_negative',
    'ForgetPassword/forget_password_mismatch_negative',
    'ForgetPassword/forget_password_wrong_otp_negative',
    'ChangeUser/change_user_invalid_negative',
    'Resend_OTP/resend_otp_rate_limit_negative'
]

print(f"\n📋 All workflows to execute: {len(all_workflows)}")
print("\n✅ Positive workflows (4):")
for i, workflow in enumerate(all_workflows[:4], 1):
    print(f"   {i}. {workflow}")

print("\n❌ Negative workflows (6):")
for i, workflow in enumerate(all_workflows[4:], 5):
    print(f"   {i}. {workflow}")

print("\n" + "="*80)
print(" EXECUTING ALL WORKFLOWS...")
print("="*80)

successful_workflows = []
failed_workflows = []

for i, workflow in enumerate(all_workflows, 1):
    print(f"\n[{i}/{len(all_workflows)}] Running: {workflow}")
    
    # Determine if it's positive or negative
    workflow_type = "✅ POSITIVE" if i <= 4 else "❌ NEGATIVE"
    print(f"   Type: {workflow_type}")

    try:
        # Run workflow in headless mode
        result = subprocess.run(
            [sys.executable, 'run.py', workflow, '--headless'],
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout per workflow
        )

        if result.returncode == 0:
            print(f"   ✅ PASSED")
            successful_workflows.append(workflow)
        else:
            print(f"   ❌ FAILED")
            failed_workflows.append(workflow)
            if result.stderr:
                print(f"   Error: {result.stderr[:200]}")

    except subprocess.TimeoutExpired:
        print(f"   ⏱️  TIMEOUT")
        failed_workflows.append(workflow)
    except Exception as e:
        print(f"   ❌ ERROR: {str(e)}")
        failed_workflows.append(workflow)

    # Small delay between workflows
    time.sleep(2)

# Summary
print("\n" + "="*80)
print(" WORKFLOW EXECUTION SUMMARY")
print("="*80)
print(f"✅ Successful: {len(successful_workflows)}")
print(f"❌ Failed: {len(failed_workflows)}")

if successful_workflows:
    print("\nSuccessful workflows:")
    for wf in successful_workflows:
        workflow_type = "✅ POS" if any(pos in wf for pos in ['login_logout', 'forget_password', 'change_user', 'resend_otp']) else "❌ NEG"
        print(f"   {workflow_type} {wf}")

if failed_workflows:
    print("\nFailed workflows:")
    for wf in failed_workflows:
        workflow_type = "✅ POS" if any(pos in wf for pos in ['login_logout', 'forget_password', 'change_user', 'resend_otp']) else "❌ NEG"
        print(f"   {workflow_type} {wf}")

# Generate comprehensive report
print("\n" + "="*80)
print(" GENERATING COMPREHENSIVE REPORT FOR ALL WORKFLOWS")
print("="*80)

try:
    print("\n📊 Generating comprehensive report with all execution data...")
    result = subprocess.run(
        [sys.executable, 'comprehensive_fpdf2_report.py'],
        capture_output=True,
        text=True,
        timeout=120
    )

    if result.returncode == 0:
        print("✅ Comprehensive report generated successfully!")
        print(f"\n📁 Check the 'reports/' folder for the latest PDF report")
        print(f"📁 Check the 'D:/Lms_Automation_Reports/' folder for the external copy")
        print(f"📊 Report includes data from {len(successful_workflows)} successful workflows")
        
        # Show breakdown
        positive_success = len([w for w in successful_workflows if any(pos in w for pos in ['login_logout', 'forget_password', 'change_user', 'resend_otp'])])
        negative_success = len(successful_workflows) - positive_success
        
        print(f"   ✅ Positive workflows: {positive_success}/4")
        print(f"   ❌ Negative workflows: {negative_success}/6")
    else:
        print("⚠️  Report generation had issues")
        if result.stderr:
            print(f"Error: {result.stderr}")

except Exception as e:
    print(f"❌ Error generating report: {str(e)}")

print("\n" + "="*80)
print(" COMPLETE!")
print("="*80)

# Final status
if len(successful_workflows) == len(all_workflows):
    print("🎉 ALL 10 WORKFLOWS COMPLETED SUCCESSFULLY!")
    sys.exit(0)
else:
    print(f"⚠️  {len(failed_workflows)} workflows failed. Check logs for details.")
    sys.exit(1)



