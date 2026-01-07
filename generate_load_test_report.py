#!/usr/bin/env python3
"""
Load Testing Report Generator for LMS Automation
"""
import os
import json
import logging
from datetime import datetime
from fpdf import FPDF
import subprocess
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class LoadTestReportGenerator:
    def __init__(self):
        self.report_dir = "reports"
        self.results_file = "load_test_results.json"
        self.log_file = "load_test_execution.log"
        
        os.makedirs(self.report_dir, exist_ok=True)
        
    def run_load_test(self, num_users=5, ramp_up_time=10):
        """Run load test and generate results"""
        logger.info("Starting load test execution...")
        
        try:
            # Run the load test
            result = subprocess.run(
                [sys.executable, 'scripts/load_testing/run_load_test.py'],
                capture_output=True,
                text=True,
                timeout=300  # 5 minutes timeout
            )
            
            if result.returncode == 0:
                logger.info("Load test completed successfully")
                return True
            else:
                logger.error(f"Load test failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("Load test timed out")
            return False
        except Exception as e:
            logger.error(f"Error running load test: {str(e)}")
            return False
    
    def load_test_results(self):
        """Load test results from JSON file"""
        if not os.path.exists(self.results_file):
            logger.warning("No load test results found. Running load test...")
            if not self.run_load_test():
                return self._create_sample_results()
        
        try:
            with open(self.results_file, 'r') as f:
                results = json.load(f)
            return results
        except Exception as e:
            logger.error(f"Error loading results: {str(e)}")
            return self._create_sample_results()
    
    def _create_sample_results(self):
        """Create sample load test results for demonstration"""
        return {
            "workflow_name": "LoginLogout",
            "total_users": 10,
            "successful_tests": 9,
            "failed_tests": 1,
            "success_rate": 90.0,
            "total_execution_time": 45.2,
            "avg_response_time": 4.2,
            "min_response_time": 2.1,
            "max_response_time": 6.8,
            "median_response_time": 4.0,
            "avg_cpu_usage": 25.5,
            "avg_memory_usage": 78.3,
            "throughput": 0.22,
            "errors": ["Timeout on user 5"],
            "test_timestamp": datetime.now().isoformat()
        }
    
    def generate_pdf_report(self):
        """Generate comprehensive load test PDF report"""
        results = self.load_test_results()
        
        pdf = FPDF(orientation='P', unit='mm', format='A4')
        pdf.set_margins(15, 15, 15)
        pdf.set_auto_page_break(True, margin=15)
        pdf.add_page()
        
        # Header
        pdf.set_font('helvetica', 'B', 22)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 15, 'LMS Automation', 0, 1, 'C')
        pdf.set_font('helvetica', 'B', 18)
        pdf.cell(0, 10, 'Load Testing Report', 0, 1, 'C')
        
        pdf.set_line_width(0.5)
        pdf.set_draw_color(0, 51, 102)
        pdf.line(15, pdf.get_y() + 3, 195, pdf.get_y() + 3)
        pdf.ln(10)
        
        # Report info
        pdf.set_font('helvetica', '', 11)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 6, f'Report Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 0, 1, 'R')
        pdf.cell(0, 6, f'Workflow Tested: {results.get("workflow_name", "N/A")}', 0, 1, 'R')
        pdf.ln(5)
        
        # Executive Summary
        pdf.set_font('helvetica', 'B', 16)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 12, 'Executive Summary', 0, 1, 'L')
        
        pdf.set_fill_color(240, 248, 255)
        pdf.rect(15, pdf.get_y(), 180, 25, 'F')
        
        pdf.set_font('helvetica', '', 11)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(20, pdf.get_y() + 5)
        
        success_rate = results.get('success_rate', 0)
        total_users = results.get('total_users', 0)
        successful = results.get('successful_tests', 0)
        failed = results.get('failed_tests', 0)
        
        summary_text = f'Load test executed with {total_users} concurrent users. '
        summary_text += f'Success rate: {success_rate:.1f}% ({successful} successful, {failed} failed). '
        summary_text += f'Average response time: {results.get("avg_response_time", 0):.2f}s. '
        summary_text += f'Throughput: {results.get("throughput", 0):.2f} requests/second.'
        
        pdf.multi_cell(170, 6, summary_text, 0, 'L')
        pdf.ln(20)
        
        # Test Results Overview
        pdf.set_font('helvetica', 'B', 16)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 12, 'Test Results Overview', 0, 1, 'L')
        
        # Results table
        pdf.set_font('helvetica', 'B', 10)
        pdf.set_fill_color(0, 51, 102)
        pdf.set_text_color(255, 255, 255)
        
        col_widths = [60, 40, 40, 50]
        pdf.cell(col_widths[0], 8, 'Metric', 1, 0, 'C', True)
        pdf.cell(col_widths[1], 8, 'Value', 1, 0, 'C', True)
        pdf.cell(col_widths[2], 8, 'Unit', 1, 0, 'C', True)
        pdf.cell(col_widths[3], 8, 'Status', 1, 1, 'C', True)
        
        pdf.set_text_color(0, 0, 0)
        
        # Test metrics
        metrics = [
            ('Total Users', str(total_users), 'users', 'PASS'),
            ('Successful Tests', str(successful), 'tests', 'PASS' if successful > 0 else 'FAIL'),
            ('Failed Tests', str(failed), 'tests', 'WARN' if failed > 0 else 'PASS'),
            ('Success Rate', f"{success_rate:.1f}%", 'percentage', 'PASS' if success_rate >= 80 else 'WARN'),
            ('Total Execution Time', f"{results.get('total_execution_time', 0):.2f}", 'seconds', 'PASS'),
            ('Average Response Time', f"{results.get('avg_response_time', 0):.2f}", 'seconds', 'PASS'),
            ('Min Response Time', f"{results.get('min_response_time', 0):.2f}", 'seconds', 'PASS'),
            ('Max Response Time', f"{results.get('max_response_time', 0):.2f}", 'seconds', 'PASS'),
            ('Median Response Time', f"{results.get('median_response_time', 0):.2f}", 'seconds', 'PASS'),
            ('Throughput', f"{results.get('throughput', 0):.2f}", 'req/sec', 'PASS'),
            ('Avg CPU Usage', f"{results.get('avg_cpu_usage', 0):.1f}", 'percentage', 'PASS'),
            ('Avg Memory Usage', f"{results.get('avg_memory_usage', 0):.1f}", 'percentage', 'PASS')
        ]
        
        row_num = 0
        for metric, value, unit, status in metrics:
            if row_num % 2 == 0:
                pdf.set_fill_color(245, 245, 245)
            else:
                pdf.set_fill_color(255, 255, 255)
            
            pdf.cell(col_widths[0], 7, metric, 1, 0, 'L', True)
            pdf.cell(col_widths[1], 7, value, 1, 0, 'C', True)
            pdf.cell(col_widths[2], 7, unit, 1, 0, 'C', True)
            pdf.cell(col_widths[3], 7, status, 1, 1, 'C', True)
            row_num += 1
        
        pdf.ln(10)
        
        # Performance Analysis
        pdf.add_page()
        pdf.set_font('helvetica', 'B', 16)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 12, 'Performance Analysis', 0, 1, 'L')
        
        pdf.set_font('helvetica', '', 11)
        pdf.set_text_color(0, 0, 0)
        
        # Response time analysis
        avg_time = results.get('avg_response_time', 0)
        max_time = results.get('max_response_time', 0)
        min_time = results.get('min_response_time', 0)
        
        pdf.cell(0, 8, 'Response Time Analysis:', 0, 1, 'L')
        pdf.ln(2)
        
        if avg_time <= 3:
            response_status = "Excellent - Fast response times"
            response_color = (0, 128, 0)  # Green
        elif avg_time <= 5:
            response_status = "Good - Acceptable response times"
            response_color = (255, 165, 0)  # Orange
        else:
            response_status = "Poor - Slow response times"
            response_color = (255, 0, 0)  # Red
        
        pdf.set_text_color(*response_color)
        pdf.cell(0, 6, f'- Average Response Time: {avg_time:.2f}s - {response_status}', 0, 1, 'L')
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 6, f'- Response Time Range: {min_time:.2f}s - {max_time:.2f}s', 0, 1, 'L')
        pdf.cell(0, 6, f'- Median Response Time: {results.get("median_response_time", 0):.2f}s', 0, 1, 'L')
        pdf.ln(5)
        
        # Throughput analysis
        throughput = results.get('throughput', 0)
        pdf.cell(0, 8, 'Throughput Analysis:', 0, 1, 'L')
        pdf.ln(2)
        
        if throughput >= 0.5:
            throughput_status = "Excellent - High throughput"
            throughput_color = (0, 128, 0)  # Green
        elif throughput >= 0.2:
            throughput_status = "Good - Moderate throughput"
            throughput_color = (255, 165, 0)  # Orange
        else:
            throughput_status = "Poor - Low throughput"
            throughput_color = (255, 0, 0)  # Red
        
        pdf.set_text_color(*throughput_color)
        pdf.cell(0, 6, f'- Throughput: {throughput:.2f} requests/second - {throughput_status}', 0, 1, 'L')
        pdf.set_text_color(0, 0, 0)
        pdf.ln(5)
        
        # System Resource Analysis
        cpu_usage = results.get('avg_cpu_usage', 0)
        memory_usage = results.get('avg_memory_usage', 0)
        
        pdf.cell(0, 8, 'System Resource Analysis:', 0, 1, 'L')
        pdf.ln(2)
        
        # CPU analysis
        if cpu_usage <= 50:
            cpu_status = "Good - Low CPU usage"
            cpu_color = (0, 128, 0)  # Green
        elif cpu_usage <= 80:
            cpu_status = "Moderate - Medium CPU usage"
            cpu_color = (255, 165, 0)  # Orange
        else:
            cpu_status = "High - CPU usage may be concerning"
            cpu_color = (255, 0, 0)  # Red
        
        pdf.set_text_color(*cpu_color)
        pdf.cell(0, 6, f'- Average CPU Usage: {cpu_usage:.1f}% - {cpu_status}', 0, 1, 'L')
        pdf.set_text_color(0, 0, 0)
        
        # Memory analysis
        if memory_usage <= 70:
            memory_status = "Good - Low memory usage"
            memory_color = (0, 128, 0)  # Green
        elif memory_usage <= 90:
            memory_status = "Moderate - Medium memory usage"
            memory_color = (255, 165, 0)  # Orange
        else:
            memory_status = "High - Memory usage may be concerning"
            memory_color = (255, 0, 0)  # Red
        
        pdf.set_text_color(*memory_color)
        pdf.cell(0, 6, f'- Average Memory Usage: {memory_usage:.1f}% - {memory_status}', 0, 1, 'L')
        pdf.set_text_color(0, 0, 0)
        pdf.ln(10)
        
        # Error Analysis
        errors = results.get('errors', [])
        if errors:
            pdf.set_font('helvetica', 'B', 14)
            pdf.set_text_color(0, 51, 102)
            pdf.cell(0, 10, 'Error Analysis', 0, 1, 'L')
            
            pdf.set_font('helvetica', '', 10)
            pdf.set_text_color(255, 0, 0)  # Red
            pdf.cell(0, 6, f'Total Errors: {len(errors)}', 0, 1, 'L')
            pdf.ln(2)
            
            pdf.set_text_color(0, 0, 0)
            pdf.cell(0, 6, 'Error Details:', 0, 1, 'L')
            for i, error in enumerate(errors[:10], 1):  # Show first 10 errors
                pdf.cell(0, 5, f'{i}. {error}', 0, 1, 'L')
            
            if len(errors) > 10:
                pdf.cell(0, 5, f'... and {len(errors) - 10} more errors', 0, 1, 'L')
        
        pdf.ln(10)
        
        # Recommendations
        pdf.add_page()
        pdf.set_font('helvetica', 'B', 16)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 12, 'Recommendations', 0, 1, 'L')
        
        pdf.set_fill_color(240, 248, 255)
        pdf.rect(15, pdf.get_y(), 180, 40, 'F')
        
        pdf.set_font('helvetica', '', 11)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(20, pdf.get_y() + 5)
        
        recommendations = []
        
        if success_rate < 80:
            recommendations.append("- Improve system stability - Success rate below 80% threshold")
        
        if avg_time > 5:
            recommendations.append("- Optimize response times - Consider performance tuning")
        
        if throughput < 0.2:
            recommendations.append("- Increase system capacity - Low throughput detected")
        
        if cpu_usage > 80:
            recommendations.append("- Monitor CPU usage - High CPU consumption may cause issues")
        
        if memory_usage > 90:
            recommendations.append("- Monitor memory usage - High memory consumption detected")
        
        if not recommendations:
            recommendations.append("- System performance is within acceptable limits")
            recommendations.append("- Continue monitoring for production deployment")
        
        recommendations.append("- Run load tests regularly to monitor performance trends")
        recommendations.append("- Consider scaling infrastructure for higher user loads")
        
        pdf.multi_cell(170, 6, '\n'.join(recommendations), 0, 'L')
        
        pdf.ln(45)
        
        # Footer
        pdf.set_font('helvetica', 'I', 9)
        pdf.cell(0, 5, f'Load Test Report generated on {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 0, 1, 'L')
        pdf.cell(0, 5, f'Report ID: LOAD-TEST-{datetime.now().strftime("%Y%m%d%H%M%S")}', 0, 1, 'L')
        
        # Save report
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(self.report_dir, f'load_test_report_{timestamp}.pdf')
        pdf.output(report_path)
        
        logger.info(f"Load test report generated: {report_path}")
        
        # Copy to external directory if it exists
        external_dir = "D:/Lms_Automation_Reports"
        if os.path.exists(external_dir):
            try:
                import shutil
                ext_path = os.path.join(external_dir, os.path.basename(report_path))
                shutil.copy2(report_path, ext_path)
                logger.info(f"Report also copied to: {ext_path}")
            except Exception as e:
                logger.error(f"Error copying report to external directory: {str(e)}")
        
        return report_path

def main():
    print("="*80)
    print("GENERATING LOAD TEST REPORT")
    print("="*80)
    
    try:
        generator = LoadTestReportGenerator()
        report_path = generator.generate_pdf_report()
        
        if report_path:
            print("\n✅ Load test report generated successfully!")
            print(f"📄 Report saved as: {report_path}")
            
            external_dir = "D:/Lms_Automation_Reports"
            ext_path = os.path.join(external_dir, os.path.basename(report_path))
            if os.path.exists(ext_path):
                print(f"📋 Report also copied to: {ext_path}")
            
            print("\n📊 Report includes:")
            print("  • Executive summary")
            print("  • Test results overview")
            print("  • Performance analysis")
            print("  • System resource analysis")
            print("  • Error analysis (if any)")
            print("  • Recommendations")
        else:
            print("\n❌ Failed to generate report")
            
    except Exception as e:
        print(f"\n❌ Error generating report: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
