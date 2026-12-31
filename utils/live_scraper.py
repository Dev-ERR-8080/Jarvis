# --- Imports ---
import argparse
import os
import json
import sys
import tempfile
import time
from urllib.parse import urljoin
from xml.etree.ElementTree import SubElement
from bs4 import BeautifulSoup
from httpx import TimeoutException
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webelement import WebElement
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import TimeoutException, StaleElementReferenceException
from dotenv import load_dotenv
import pytesseract
import cv2
import numpy as np
from PIL import Image
import io
import base64


project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
# --- Your other modules ---
# Assuming these are in your project
from models.model import GeminiModel
from utils.JD_parser import PARENT_PAGE_ID
from utils.notion_interaction import NotionInteraction
from utils.system_actions import run_shell

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
# --- Environment Setup ---
load_dotenv()
NOTION_TOKEN = os.getenv("NOTION_API_KEY") 
PARENT_PAGE_ID = os.getenv("NOTION_PARENT_PAGE_ID")

try:
    notion = NotionInteraction(token=NOTION_TOKEN, parent_page_id=PARENT_PAGE_ID)
except ValueError as e:
    print(e)
    exit()

# --- Notion Interaction Class ---
# This class remains the same as your corrected version
#print(run_shell('"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port=9222 --user-data-dir=C:\\tmp\\chrome_dev_test'))
def js_clear_field(driver: WebDriver, element: WebElement):
    """Uses JavaScript to forcefully clear the value of a web element."""
    driver.execute_script("arguments[0].value = '';", element)
    
def attach_to_chrome(debug_address="127.0.0.1:9222"):
    opts = Options()
    opts.debugger_address = debug_address
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    return driver



# --- The Revised Function ---
def solve_captcha_gemini_direct(driver: WebDriver, captcha_element: WebElement) -> str:
    """
    Solves CAPTCHA by directly downloading the image source and sending it 
    to the Gemini Vision API.
    """
    
    # 1. Get the image source URL
    try:
        # Get the 'src' attribute of the CAPTCHA image element
        captcha_src = captcha_element.get_attribute("src")
        
        if not captcha_src:
            print("[GEMINI ERROR] CAPTCHA image element has no source (src attribute).")
            return None
        
        # Check if the source is base64 data (embedded) or a URL
        if "data:image" in captcha_src:
            # Handle Base64 Embedded Image (decode and save)
            import base64
            base64_data = captcha_src.split(",")[1]
            image_bytes = base64.b64decode(base64_data)
            
        else:
            # Handle Image URL (most common scenario)
            # 2. Download the image data directly
            # Use requests to fetch the image content
            response = requests.get(captcha_src)
            response.raise_for_status() # Raise exception for bad status codes (4xx or 5xx)
            image_bytes = response.content
            
    except Exception as e:
        print(f"[GEMINI ERROR] Failed to retrieve image data from source: {e}")
        return None
        
    # 3. Save the image bytes to a temporary file for the Gemini SDK
    temp_dir = tempfile.gettempdir()
    temp_file = os.path.join(temp_dir, f"captcha_{int(time.time())}.png")
    
    try:
        # Save the raw image bytes to a file
        with open(temp_file, 'wb') as f:
            f.write(image_bytes)
        print(f"[GEMINI] Saved CAPTCHA image temporarily to: {temp_file}")
        
    except Exception as e:
        print(f"[GEMINI ERROR] Could not save image to temporary file: {e}")
        return None
        
    # 4. Call the Gemini API
    try:
        gemini_model = GeminiModel()
        
        prompt = "Read the text shown in this image. Only return the text, with no extra description, explanation, or punctuation. If the text is ambiguous, only output the most likely letters."
        
        gemini_response_text = gemini_model.generate_text_from_image(
            prompt=prompt, 
            image_path=temp_file
        )
        
        # 5. Clean up and return
        os.remove(temp_file)
        
        cleaned_text = gemini_response_text.strip().replace(" ", "").upper()
        
        if cleaned_text.isalnum():
            print(f"✅ [GEMINI] Solved CAPTCHA: {cleaned_text}")
            return cleaned_text
        else:
            print(f"[-] [GEMINI] Low confidence or non-alphanumeric result: {cleaned_text}")
            return None
            
    except Exception as e:
        if os.path.exists(temp_file):
            os.remove(temp_file)
        print(f"[GEMINI API ERROR] {e}")
        return None

def preprocess_captcha(image_bytes):
    """Enhance CAPTCHA by rescaling and aggressive thresholding for OCR accuracy."""
    
    # 1. Load image and convert to a numpy array for OpenCV
    img = Image.open(io.BytesIO(image_bytes))
    
    # 🚨 RESCALING (New/Crucial Step)
    # Resize the image by 200% to improve character definition
    width, height = img.size
    img = img.resize((width * 2, height * 2), Image.Resampling.LANCZOS)
    
    img = np.array(img.convert("L"))  # Convert to grayscale NumPy array
    
    # 2. Aggressive Thresholding
    # Use a binary inverse threshold to make the characters white and background black
    # The threshold value (150) may need tuning (try 120-180)
    _, th = cv2.threshold(img, 150, 255, cv2.THRESH_BINARY_INV)
    
    # 3. Noise Removal (Optional but helpful)
    # Apply a median filter to remove small specks of noise while preserving edges
    th = cv2.medianBlur(th, 3) 

    # 4. Morphological Closing (Helps close gaps in broken characters like 'A' or 'E')
    kernel = np.ones((3, 3), np.uint8)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, kernel)
    
    return th # Returns the cleaned OpenCV image array

def solve_captcha(driver):
    """
    Downloads, preprocesses, and OCRs the CAPTCHA image.
    Returns text or None if failed.
    """

    try:
        # CAPTCHA image element
        captcha_img = driver.find_element(By.ID, "c_loginnew_examplecaptcha_CaptchaImage")

        # Get image as base64
        captcha_src = captcha_img.get_attribute("src")

        if "data:image" in captcha_src:
            base64_data = captcha_src.split(",")[1]
            image_bytes = base64.b64decode(base64_data)
        else:
            # If src is URL, fetch it
            image_bytes = requests.get(captcha_src).content

        processed = preprocess_captcha(image_bytes)

        # OCR read
        text = pytesseract.image_to_string(processed, config="--psm 8 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")

        # Clean OCR output
        text = text.strip().replace(" ", "").replace("\n", "")

        if len(text) >= 4:  # CAPTCHA usually 4–5 chars
            print(f"[CAPTCHA] Solved: {text}")
            return text
        
        print("[CAPTCHA] Low confidence result:", text)
        return None

    except Exception as e:
        print(f"[CAPTCHA] Error: {e}")
        return None

def ums_login(driver, username, password):
    print("[LOGIN] Checking login state...")

    # --- Element Locators (Constants) ---
    USERNAME_FIELD_ID = "txtU"
    PASSWORD_FIELD_ID = "TxtpwdAutoId_8767" 
    CAPTCHA_FIELD_ID = "CaptchaCodeTextBox"
    CAPTCHA_IMG_ID = "c_loginnew_examplecaptcha_CaptchaImage"
    LOGIN_BUTTON_ID = "iBtnLogins150203125"

    try:
        # Initial check for login form presence
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, USERNAME_FIELD_ID))
        )
        print("[LOGIN] Login page detected.")
    except TimeoutException:
        # Assume logged in if login elements aren't present after wait
        if "Placement" in driver.page_source or "Dashboard" in driver.title:
            print("✅ [LOGIN] Already logged in.")
            return True
        return False

    # --- CAPTCHA Solving and Submission Loop ---
    for attempt in range(5):
        print(f"\n[CAPTCHA] Attempt {attempt+1}/5")
        
        # 🚨 PHASE 1: FILL USERNAME
        try:
            # 1. Re-find immediately before interacting
            username_field = driver.find_element(By.ID, USERNAME_FIELD_ID) 
            
            # 2. Aggressive Clear
            username_field.clear()
            
            
            # 3. Send keys (triggers re-render)
            username_field.send_keys(username)
            # Use explicit wait here if the re-render is slow, but a short sleep is often enough
            time.sleep(0.5) 
            
        except StaleElementReferenceException as e:
            print(f"[ERROR] Username stale/re-render, restarting attempt.")
            continue # Restart loop to re-find everything
        except Exception as e:
            print(f"[ERROR] Failed to fill Username: {e}")
            return False 
            
        # 🚨 PHASE 2: FILL PASSWORD (Must re-find AFTER username interaction)
        try:
            # 1. Re-find immediately before interacting
            password_field = driver.find_element(By.ID, PASSWORD_FIELD_ID) # RE-FIND HERE
            
            # 2. Aggressive Clear
            password_field.clear()
            
            # 3. Send keys (triggers re-render)
            password_field.send_keys(password)
            time.sleep(0.5)
            
        except StaleElementReferenceException as e:
            print(f"[ERROR] Password stale/re-render, restarting attempt.")
            continue
        except Exception as e:
            print(f"[ERROR] Failed to fill Password: {e}")
            return False

        # 🚨 PHASE 3: SOLVE CAPTCHA AND SUBMIT
        try:
            # 1. Re-find all final elements (CAPTCHA changes on login failure/refresh)
            captcha_img_element = driver.find_element(By.ID, CAPTCHA_IMG_ID) 
            captcha_field = driver.find_element(By.ID, CAPTCHA_FIELD_ID) 
            login_button = driver.find_element(By.ID, LOGIN_BUTTON_ID) 
            
            # 2. Solve CAPTCHA
            # Assuming you use the Gemini Vision direct solver
            solved_captcha_text = solve_captcha_gemini_direct(driver, captcha_img_element)

            if not solved_captcha_text:
                print("[-] CAPTCHA solve failed. Refreshing image...")
                captcha_img_element.click() 
                time.sleep(1.5)
                continue

            # 3. Fill and Submit
            captcha_field.clear()
            captcha_field.send_keys(solved_captcha_text)
            login_button.click()

            # 4. Success/Failure Check
            # Wait for a success element (NavBarLink is a good proxy for dashboard)
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "NavBarLink"))
            )
            
            print("✅ Login successful")
            return True
        
        except TimeoutException:
            # If the wait times out, the login likely failed (page didn't change)
            print("[LOGIN] Login attempt failed (Timeout on dashboard element). Retrying...")
            # Click image to refresh CAPTCHA for the next loop run
            try:
                driver.find_element(By.ID, CAPTCHA_IMG_ID).click()
                time.sleep(1.5)
            except:
                pass # Ignore errors if the element is already destroyed
            continue
        except StaleElementReferenceException as e:
            print(f"[ERROR] CAPTCHA element stale during submission, restarting attempt.")
            continue
        except Exception as e:
            print(f"[LOGIN] Critical submission error: {e}. Retrying loop.")
            time.sleep(1.5)
            continue


    print("❌ All login attempts failed after 5 retries.")
    return False
# def launch_with_profile(user_data_dir, profile_dir="Default", headless=False):
#     opts = Options()
#     if headless:
#         opts.add_argument("--headless=new")
#     opts.add_argument(f"--user-data-dir={user_data_dir}")
#     opts.add_argument(f"--profile-directory={profile_dir}")
#     driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
#     return driver

def launch_with_profile(user_data_dir, profile_dir="Default", headless=False):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
        
    # --- 🚨 KEY FIX: Disable Autofill Pop-ups and Management ---
    
    # 1. Define preferences to disable saving/filling common autofill data
    prefs = {
        # Disables Chrome's "Save password?" prompt and autofill
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False,
        
        # Disables "Save address?" prompt and autofill
        "autofill.profile_enabled": False,
        
        # Disables "Save card?" prompt and autofill
        "autofill.credit_card_enabled": False,
        "profile.password_manager_leak_detection": False,
        # Optional: Disable pop-ups that might interfere (e.g., location, notifications)
        "profile.default_content_settings.popups": 0,
    }
    
    # 2. Add the preferences to the ChromeOptions object
    opts.add_experimental_option("prefs", prefs)
    
    # --- Existing User Profile Arguments ---
    opts.add_argument(f"--user-data-dir={user_data_dir}")
    opts.add_argument(f"--profile-directory={profile_dir}")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=opts)
    return driver

def navigate_to_placement_portal(driver: webdriver.Chrome) -> str:
    """
    Finds the 'Placement Portal' link's URL from the page source and navigates 
    the driver directly to it, bypassing menu clicks.
    """
    time.sleep(20)  # Wait for initial page load
    
    print("[+] Attempting direct URL extraction for Placement Portal...")
    
    # 1. Wait until the entire navigation menu is loaded
    WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "NavBarLink"))
    )
    
    # 2. Get the current page source for BeautifulSoup parsing
    html_content = driver.page_source
    soup = BeautifulSoup(html_content, "html.parser")
    
    # 3. Find the 'Placement Portal' link using its text and expected URL structure
    # We look for an <a> tag inside the 'Placement Services' section that contains 'frmPlacementHome.aspx'
    
    placement_link_tag = soup.find(
        'a', 
        href=lambda href: href and 'frmPlacementHome.aspx' in href,
        string=lambda text: text and 'Placement Portal' in text
    )

    if placement_link_tag and placement_link_tag.get('href'):
        relative_url = placement_link_tag['href']
        
        # 4. Construct the absolute URL
        # We assume the base URL of the UMS dashboard is the correct base
        absolute_url = urljoin(driver.current_url, relative_url)
        
        print(f"✅ Found Placement Portal URL: {absolute_url}")
        
        # 5. Navigate the browser directly to the final destination
        driver.get(absolute_url)
        
        # Optional: Wait for a key element on the drives page to confirm success
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "ctl00_ContentPlaceHolder1_gdvPlacement"))
            )
            print("✅ Successfully navigated to the Placement Drives page.")
            return absolute_url
        except TimeoutException:
            print("[-] Timed out waiting for drives table after navigation.")
            return absolute_url

    else:
        print("❌ Failed to find the Placement Portal link in the HTML source.")
        # Re-raise the exception or handle failure gracefully if the link is critical
        raise TimeoutException("Could not find the 'Placement Portal' link in the main navigation HTML.")

def parse_drives_from_html(html, base_url=None):
    # This is the corrected function you already have
    soup = BeautifulSoup(html, "html.parser")
    drives = []
    # ... (rest of your drive parsing logic here) ...
    main_table = soup.find("table", {"id": "ctl00_ContentPlaceHolder1_gdvPlacement"})
    if not main_table:
        print("[-] Could not find the main placement drives table.")
        return []
    rows = main_table.find_all("tr", class_=["tabel_grid_white", "tabel_grid_gray"])
    for row in rows:
        cols = row.find_all("td")
        if len(cols) < 5:
            continue
        drive_date = cols[0].get_text(strip=True)
        register_by = cols[1].get_text(strip=True)
        company = cols[2].get_text(strip=True)
        status = cols[4].get_text(strip=True).lower()
        registered = cols[5].get_text(strip=True).lower()
        job_link = None
        a_tag = cols[3].find("a", href=True)
        if a_tag:
            job_link = a_tag["href"]
            if base_url:
                print(f"[+] Resolving job link for {company}: {base_url} {job_link}")
                corrected_url = "https://ums.lpu.in/Placements/"
                print(f"    -> Resolved URL: {corrected_url}")
                job_link = urljoin(corrected_url, job_link)
        if status == "open" and registered != "click to cancel registration":
            drives.append({
                "drive_date": drive_date,
                "register_by": register_by,
                "company": company,
                "job_link": job_link,
                "status": status
            })
    return drives

# --- Your `JD_parser` Functions (adapted to take HTML string) ---
# This is a key part: The function no longer takes a file path
def parse_jd_from_html(html_content: str):
    soup = BeautifulSoup(html_content, "lxml")
    data = {}
    
    # ... (your parsing logic from parse_jd_from_file goes here) ...
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) >= 2 and 'colspan' not in tds[0].attrs:
            label = tds[0].get_text(strip=True)
            value = tds[1].get_text(" ", strip=True)
            label_lower = label.lower()
            if "name of company" in label_lower:
                data["company_name"] = value
            elif "name & type of event" in label_lower:
                data["event_type"] = value
            elif "year (passing out)" in label_lower:
                data["passing_out_year"] = value
            elif "venue" in label_lower:
                data["venue"] = value
            elif "drive date" in label_lower:
                data["drive_date"] = value
            elif "last date of registration" in label_lower:
                data["last_date_of_registration"] = value
            elif "eligible gender" in label_lower:
                data["eligible_gender"] = value
            elif "bond details" in label_lower:
                data["bond_details"] = value
            elif "skills required" in label_lower:
                data["skills_required"] = value
            elif "about company" in label_lower:
                data["about_company"] = value
            elif "website" in label_lower:
                link = tds[1].find('a')
                if link:
                    data["company_website"] = link['href']
            elif "job profile" in label_lower:
                data["job_profile"] = value
            elif "pre-requirements" in label_lower:
                data["pre_requirements"] = value
            elif "tentative date of joining" in label_lower:
                data["tentative_date_of_joining"] = value

    job_details_table = soup.find("table", {"id": "tblStreamData"})
    if job_details_table:
        data_row = job_details_table.find_all("tr")[1]
        details_tds = data_row.find_all("td")
        if len(details_tds) >= 5:
            data["designation"] = details_tds[1].get_text(strip=True)
            data["eligibility_details"] = details_tds[2].get_text(strip=True)
            data["salary_package"] = details_tds[3].get_text(strip=True)
            data["job_location"] = details_tds[4].get_text(strip=True)
    return data

def summarize_and_save(jd_data: dict):
    gemini_model = GeminiModel()
    prompt = f"""
    You are an assistant helping a student with placement preparation.
    Summarize the following job description in a clean, structured way.
    
    {json.dumps(jd_data, indent=2)}
    
    Format the summary as a JSON object with the following keys:
    "Company", "type of event","Role", "Eligibility", "Package_Stipend", "Important_Dates", "Job Location", "Key_Notes", "LinkedIn", "What Company Do", "Size of the Company".
    Ensure the response is only the JSON object, with no introductory text or markdown.
    """
    
    gemini_response_text = gemini_model.generate_text(prompt)
    cleaned_response = gemini_response_text.strip().lstrip("```json").rstrip("```")
    
    try:
        gemini_response_json = json.loads(cleaned_response)
        if not isinstance(gemini_response_json, dict):
            raise TypeError("Gemini response is not a valid JSON object.")
        company_data = gemini_response_json.get("Company", "Job Profile")
        if isinstance(company_data, dict):
            page_title = company_data.get("Name", "Job Profile")
        else:
            # If it's not a dict, treat it as a simple string
            page_title = company_data
        print(notion.add_parsed_jd_to_page(
            gemini_response_json,
            page_title=page_title
        ))
    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse Gemini's JSON response: {e}")
        print("Raw response:", cleaned_response)
        notion.add_parsed_jd_to_page({"Summary": cleaned_response})
    except Exception as e:
        print(f"❌ An error occurred while adding to Notion: {e}")


# --- The Main Orchestration Logic ---
def main_pipeline(drives_url, selenium_mode="attach", **kwargs):
    driver = None
    try:
        if selenium_mode == "attach":
            print(f"[+] Attaching to Chrome at {kwargs.get('debug_address')} ...")
            driver = attach_to_chrome(kwargs.get('debug_address'))
        else:
            launch_args = {
                'user_data_dir': kwargs.get('user_data_dir'),
                'profile_dir': kwargs.get('profile_dir', 'Default'),
                'headless': kwargs.get('headless', False)
            }
            # Remove None values
            launch_args = {k: v for k, v in launch_args.items() if v is not None}
            
            if not kwargs.get("user_data_dir"):
                raise ValueError("user_data_dir is required in launch mode")
            print(f"[+] Launching Chrome with profile {kwargs.get('profile_dir')} (user_data_dir={kwargs.get('user_data_dir')}) ...")
            
            driver = launch_with_profile(**launch_args)
        
        print(f"[+] Starting on UMS page: {drives_url}")
        driver.get(drives_url)
        
        # UMS_USERNAME = os.getenv("UMS_USERNAME")
        # UMS_PASSWORD = os.getenv("UMS_PASSWORD")
        # print("[+] Logging into UMS... with provided credentials."+UMS_USERNAME+" "+UMS_PASSWORD)
        # ums_login(driver, UMS_USERNAME, UMS_PASSWORD)
        
        final_drives_url = navigate_to_placement_portal(driver)
        # --- AUTO LOGIN CHECK ---

        print(f"[+] Opening drives URL: {drives_url}")
        try:
            WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "tr.tabel_grid_white, tr.tabel_grid_gray")))
        except:
            print("[-] Timed out waiting for table data. Parsing what's available...")

        drives_html = driver.page_source
        drives_list = parse_drives_from_html(drives_html, final_drives_url)
        print(f"✅ Found {len(drives_list)} open drives.")

        for drive in drives_list:
            
            print(f"[+] Processing JD for {drive['company']}...")
            if drive['job_link']:
                try:
                    driver.get(drive['job_link'])
                    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.ID, "tblStreamData")))
                    jd_html = driver.page_source
                    parsed_data = parse_jd_from_html(jd_html)
                    if parsed_data:
                        summarize_and_save(parsed_data)
                    else:
                        print(f"❌ Failed to parse JD for {drive['company']}.")
                except Exception as e:
                    print(f"❌ An error occurred while processing {drive['company']}'s JD: {e}")
            else:
                print(f"❌ No job link found for {drive['company']}.")
    
    finally:
        if driver and selenium_mode == "launch":
            driver.quit()

if __name__ == "__main__":
    # You must have your .env file with NOTION_API_KEY and NOTION_PARENT_PAGE_ID
    if not NOTION_TOKEN or not PARENT_PAGE_ID:
        print("❌ Please set NOTION_API_KEY and NOTION_PARENT_PAGE_ID in your .env file.")
        exit()

    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["attach", "launch"], default="attach")
    parser.add_argument("--debug-address", default="127.0.0.1:9222")
    parser.add_argument("--drives-url", required=True)
    parser.add_argument("--user-data-dir", help="Path to Chrome User Data directory")
    parser.add_argument("--profile-dir", default="Default")
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    # The shell command is outside the main function, so it runs when the script starts
    # This is useful for 'attach' mode to ensure the browser is open
    # run_shell(f'"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --remote-debugging-port={args.debug_address} --user-data-dir={args.user_data_dir}')
    
    # # Wait for the browser to open before starting the pipeline
    # time.sleep(5) 
    
    main_pipeline(
        drives_url=args.drives_url,
        selenium_mode=args.mode,
        debug_address=args.debug_address,
        user_data_dir=args.user_data_dir,
        profile_dir=args.profile_dir,
        headless=args.headless
    )