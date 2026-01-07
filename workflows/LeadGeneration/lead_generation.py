import logging
import json
import time
import os
import re
from src.core.browser import Browser
from src.core.runner import run_actions

logger = logging.getLogger(__name__)

def convert_playwright_to_selenium(playwright_json):
    """
    Convert Playwright recording format to Selenium action format
    
    Args:
        playwright_json: Dictionary containing Playwright recording with 'steps' array
        
    Returns:
        List of Selenium actions in the format expected by run_actions
    """
    selenium_actions = []
    steps = playwright_json.get("steps", [])
    
    for i, step in enumerate(steps):
        step_type = step.get("type")
        
        if step_type == "setViewport":
            # Skip viewport settings - browser handles this
            logger.debug(f"Step {i+1}: Skipping setViewport")
            continue
            
        elif step_type == "navigate":
            # Convert navigate to goto
            url = step.get("url")
            if url:
                # Skip navigation to external sites (like MSN, Google, etc.)
                if any(skip_domain in url.lower() for skip_domain in ["ntp.msn.com", "google.com", "bing.com"]):
                    logger.debug(f"Step {i+1}: Skipping navigation to external site: {url}")
                    continue
                
                # Use CONFIG_URL for the application URL to allow config-based URL management
                # Check if this is the application URL (matches common patterns)
                if "ec2" in url.lower() or "localhost" in url.lower() or "127.0.0.1" in url.lower():
                    selenium_actions.append({
                        "type": "goto",
                        "url": "CONFIG_URL"
                    })
                    logger.debug(f"Step {i+1}: Converted navigate to goto with CONFIG_URL")
                else:
                    selenium_actions.append({
                        "type": "goto",
                        "url": url
                    })
                    logger.debug(f"Step {i+1}: Converted navigate to goto: {url}")
            
        elif step_type == "click":
            # Check if this is a recaptcha click
            target = step.get("target", "")
            selectors = step.get("selectors", [])
            
            # Check if this is a recaptcha iframe click
            if "recaptcha" in str(target).lower() or any("rc-anchor" in str(s) for s in selectors):
                selenium_actions.append({
                    "type": "recaptcha"
                })
                logger.debug(f"Step {i+1}: Detected recaptcha click")
            else:
                # Extract XPath from selectors array
                xpath = extract_xpath_from_selectors(selectors)
                if xpath:
                    # Check if this is a dropdown option click - add wait before it
                    is_dropdown_option = any("li" in str(s).lower() or "menu-" in str(s).lower() for s in selectors)
                    if is_dropdown_option:
                        # Add a small wait before clicking dropdown options
                        selenium_actions.append({
                            "type": "wait",
                            "seconds": 1
                        })
                        logger.debug(f"Step {i+1}: Added wait before dropdown option click")
                    
                    selenium_actions.append({
                        "type": "click",
                        "xpath": xpath
                    })
                    logger.debug(f"Step {i+1}: Converted click to XPath: {xpath}")
                else:
                    logger.warning(f"Step {i+1}: Could not extract XPath from click selectors")
                
        elif step_type == "change":
            # Convert change to input
            value = step.get("value", "")
            xpath = extract_xpath_from_selectors(step.get("selectors", []))
            if xpath:
                selenium_actions.append({
                    "type": "input",
                    "xpath": xpath,
                    "value": value
                })
                logger.debug(f"Step {i+1}: Converted change to input: {xpath} = {value}")
            else:
                logger.warning(f"Step {i+1}: Could not extract XPath from change selectors")
                
        elif step_type in ["keyDown", "keyUp"]:
            # Skip individual key events - they're usually part of typing
            logger.debug(f"Step {i+1}: Skipping {step_type}")
            continue
            
        else:
            logger.warning(f"Step {i+1}: Unknown step type: {step_type}")
    
    return selenium_actions

def extract_xpath_from_selectors(selectors):
    """
    Extract XPath from Playwright selectors array
    
    Playwright selectors can be:
    - ["xpath///*[@id='...']"] -> extract the XPath part
    - ["aria/..."] -> convert to XPath if possible
    - ["#id"] -> convert to XPath
    - ["text/..."] -> convert to XPath
    
    Args:
        selectors: List of selector arrays from Playwright
        
    Returns:
        XPath string or None if extraction fails
    """
    if not selectors:
        return None
    
    # Check if this is a dropdown option (li element in a menu)
    is_dropdown_option = False
    for selector_array in selectors:
        if not selector_array:
            continue
        for sel in selector_array if isinstance(selector_array, list) else [selector_array]:
            if isinstance(sel, str) and ("li" in sel.lower() or "menu-" in sel.lower() or "aria/" in sel.lower()):
                is_dropdown_option = True
                break
        if is_dropdown_option:
            break
    
    # For dropdown options, prioritize text/aria selectors as they're more reliable
    if is_dropdown_option:
        for selector_array in selectors:
            if not selector_array:
                continue
            selector = selector_array[0] if isinstance(selector_array, list) else selector_array
            
            if selector.startswith("text/"):
                text = selector.replace("text/", "").strip()
                text = text.replace("'", "\\'")
                return f"//li[contains(text(), '{text}')]"
            elif selector.startswith("aria/"):
                aria_label = selector.replace("aria/", "").strip()
                # Remove role attributes from aria label
                if "[role=" in aria_label:
                    aria_label = aria_label.split("[role=")[0].strip()
                aria_label = aria_label.replace("'", "\\'")
                return f"//li[@aria-label='{aria_label}' or contains(text(), '{aria_label}')]"
    
    # Try to find XPath selector first (most reliable)
    for selector_array in selectors:
        if not selector_array:
            continue
            
        selector = selector_array[0] if isinstance(selector_array, list) else selector_array
        
        # Check if it's already an XPath
        if selector.startswith("xpath//"):
            # Remove "xpath//" prefix and return the XPath
            xpath = selector.replace("xpath//", "")
            # Clean up any escaping - handle escaped quotes and colons
            xpath = xpath.replace("\\:", ":")
            xpath = xpath.replace('\\"', '"')
            xpath = xpath.replace("\\'", "'")
            # Ensure xpath begins with '//' for Selenium
            if xpath.startswith("/*"):
                xpath = "/" + xpath
            if not xpath.startswith("//"):
                xpath = "//" + xpath.lstrip("/")
            return xpath
        elif selector.startswith("xpath="):
            xpath = selector.replace("xpath=", "")
            xpath = xpath.replace("\\:", ":")
            xpath = xpath.replace('\\"', '"')
            if xpath.startswith("/*"):
                xpath = "/" + xpath
            if not xpath.startswith("//"):
                xpath = "//" + xpath.lstrip("/")
            return xpath
        elif selector.startswith("/") or selector.startswith("//"):
            # Already looks like XPath
            return selector
    
    # If no XPath found, try to convert other selectors
    for selector_array in selectors:
        if not selector_array:
            continue
            
        selector = selector_array[0] if isinstance(selector_array, list) else selector_array
        
        # Convert CSS selector to XPath
        if selector.startswith("#"):
            # ID selector - handle escaped colons
            element_id = selector[1:].replace("\\:", ":")
            # Escape single quotes in ID for XPath
            element_id = element_id.replace("'", "\\'")
            return f"//*[@id='{element_id}']"
        elif selector.startswith("."):
            # Class selector (simplified)
            class_name = selector[1:].replace("\\:", ":")
            class_name = class_name.replace("'", "\\'")
            return f"//*[@class='{class_name}']"
        elif selector.startswith("aria/"):
            # ARIA selector - try to extract label
            aria_label = selector.replace("aria/", "")
            # Escape quotes in aria label
            aria_label = aria_label.replace("'", "\\'")
            # Try to find by aria-label or text
            return f"//*[@aria-label='{aria_label}' or contains(text(), '{aria_label}')]"
        elif selector.startswith("text/"):
            # Text selector
            text = selector.replace("text/", "")
            text = text.replace("'", "\\'")
            return f"//*[contains(text(), '{text}')]"
        elif selector.startswith("button") or selector == "button":
            # Button tag
            return "//button"
        elif selector.startswith("input") or selector == "input":
            # Input tag
            return "//input"
        elif ">" in selector or "nth-of-type" in selector:
            # Complex CSS selector - try to convert basic parts
            # This is a simplified conversion - may need refinement
            if selector.startswith("div"):
                return "//div"
            elif selector.startswith("li"):
                return "//li"
            elif selector.startswith("span"):
                return "//span"
            elif selector.startswith("p"):
                return "//p"
    
    # Last resort: return the first selector as-is (might work)
    if selectors and selectors[0]:
        first_selector = selectors[0][0] if isinstance(selectors[0], list) else selectors[0]
        logger.warning(f"Using raw selector as XPath: {first_selector}")
        return first_selector
    
    return None

def execute(context):
    """
    Execute the Lead Generation workflow
    
    This test verifies the complete lead generation process:
    1. Login to the system
    2. Navigate to Lead Generation module
    3. Switch role to Screen Configuration
    4. Fill out lead generation form with product details
    5. Enter customer information
    6. Calculate premium
    
    Args:
        context: Dictionary containing execution context
        
    Returns:
        bool: True if workflow completes successfully, False otherwise
    """
    logger.info("=== Starting Lead Generation Workflow ===")
    start_time = time.time()
    
    browser = Browser(context)
    
    try:
        # Load the Playwright recording
        logger.info("Loading Lead Generation workflow recording...")
        
        # Try recordings folder first, then reports folder as fallback
        playwright_json_path = os.path.join("recordings", "Lead Generation", "LeadGeneration.json")
        if not os.path.exists(playwright_json_path):
            playwright_json_path = os.path.join("reports", "Lead Generation", "LeadGeneration.json")
        
        # Check if file exists
        if not os.path.exists(playwright_json_path):
            raise FileNotFoundError(f"JSON file not found. Tried: recordings/Lead Generation/LeadGeneration.json and reports/Lead Generation/LeadGeneration.json")
        
        logger.info(f"Reading JSON file from: {playwright_json_path}")
        logger.info(f"File exists: {os.path.exists(playwright_json_path)}")
        if os.path.exists(playwright_json_path):
            logger.info(f"File size: {os.path.getsize(playwright_json_path)} bytes")
        
        with open(playwright_json_path, 'r', encoding='utf-8') as f:
            file_content = f.read()
            logger.info(f"Read {len(file_content)} characters from file")
            if not file_content or not file_content.strip():
                raise ValueError(f"JSON file is empty or contains only whitespace: {playwright_json_path} (read {len(file_content)} chars)")
            try:
                playwright_json = json.loads(file_content)
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error: {str(e)}")
                logger.error(f"First 500 chars of file: {file_content[:500]}")
                raise
        
        logger.info(f"Loaded Playwright recording with {len(playwright_json.get('steps', []))} steps")
        
        # Convert Playwright format to Selenium format
        logger.info("Converting Playwright format to Selenium actions...")
        selenium_actions = convert_playwright_to_selenium(playwright_json)
        
        logger.info(f"Converted to {len(selenium_actions)} Selenium actions")
        
        # Run the complete workflow
        logger.info("Running Lead Generation workflow...")
        success = run_actions(browser, json_path=None, actions_list=selenium_actions)
        
        # Calculate execution time
        execution_time = time.time() - start_time
        
        if success:
            logger.info("TEST PASSED: Lead Generation workflow completed successfully")
            logger.info(f"Execution time: {execution_time:.2f}s")
            # Log the success message that the report generator looks for
            print("Workflow LeadGeneration/lead_generation completed successfully")
            return True
        else:
            logger.error("TEST FAILED: Lead Generation workflow failed")
            logger.error(f"Execution time: {execution_time:.2f}s")
            # Log the failure message that the report generator looks for
            print("Workflow LeadGeneration/lead_generation failed")
            return False
            
    except Exception as e:
        execution_time = time.time() - start_time
        logger.error(f"TEST ERROR: Unexpected exception occurred - {str(e)}")
        logger.error(f"Execution time: {execution_time:.2f}s")
        import traceback
        logger.error(traceback.format_exc())

        # Take error screenshot for debugging
        try:
            browser.get_driver().save_screenshot("screenshots/lead_generation_critical_error.png")
            logger.info("Critical error screenshot saved")
        except:
            logger.warning("Failed to save error screenshot")

        raise

    finally:
        logger.info("Closing browser...")
        browser.close()

