import os
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
import time
import threading
from models.model import GeminiModel
from utils.meeting_automation import meeting_scribe
from utils.notion_interaction import NotionInteraction # Your scribe module

load_dotenv()
NOTION_TOKEN = os.getenv("NOTION_API_KEY") 
PARENT_PAGE_ID = os.getenv("NOTION_MEETING_PARENT_PAGE_ID")

try:
    notion = NotionInteraction(token=NOTION_TOKEN, parent_page_id=PARENT_PAGE_ID)
except ValueError as e:
    print(e)
    exit()

class SmartMeetingDetector:
    def __init__(self):
        self.driver = None
        self.is_meeting_active = False
        
        # 🎯 The "Truth Source": Specific buttons that ONLY exist inside a live call
        self.indicators = {
            # Method A: Look for the specific 'Leave' icon path
            "meet.google.com": "//button[contains(@aria-label, 'Leave call') or contains(@aria-label, 'End')]",
            
            # Method B: Zoom Web Client
            "zoom.us": "//button[contains(@class, 'end-meeting') or contains(text(), 'End')]",
            
            # Method C: Microsoft Teams
            "teams.microsoft.com": "//button[@id='hangup-button']"
        }

    def connect_to_existing_chrome(self):
        """Attaches to the manually opened Chrome instance."""
        print("[Detector] Attempting to attach to Chrome on port 9222...")
        opts = Options()
        opts.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
        
        try:
            self.driver = webdriver.Chrome(options=opts)
            print("✅ Successfully attached to your main Chrome!")
            return True
        except Exception as e:
            print(f"❌ Failed to attach. Is Chrome running with '--remote-debugging-port=9222'?\nError: {e}")
            return False

    def scan_active_tab(self):
        """Checks the active tab for 'Live Meeting' indicators using your exact HTML."""
        try:
            current_url = self.driver.current_url
            #print(f"[Detector] Current tab URL: {current_url}")
            if "meet.google.com" in current_url:
                #print("[Detector] Scanning Google Meet tab for live meeting indicators...")
                try:
                    # Target the button using the exact jsname and aria-label you found
                    # This is the most reliable way to hit that specific button in the 2025 UI
                    self.driver.find_element(By.CSS_SELECTOR, "button[jsname='CQylAd'][aria-label='Leave call']")
                    return True
                except NoSuchElementException:
                    # Fallback: Look for the 'call_end' icon text if the attributes shift
                    try:
                        self.driver.find_element(By.XPATH, "//i[text()='call_end']")
                        return True
                    except:
                        return False
            return False
        except Exception:
            return False

    def start_watch(self):
        if not self.connect_to_existing_chrome():
            return

        print("[Detector] Jarvis is watching for live meetings...")
        while True:
            is_live = self.scan_active_tab()

            if is_live and not self.is_meeting_active:
                print("🚨 Live Meeting Confirmed! (Red Button Detected)")
                self.is_meeting_active = True
                
                # 🚀 TRIGGER: Start your Whisper transcriber here
                t = threading.Thread(
                    target=meeting_scribe.start_meeting_transcription,
                    args=(self.driver, notion), # <--- Pass the required arguments here as a tuple
                    daemon=True
                )
                t.start()

            elif not is_live and self.is_meeting_active:
                print("Meeting ended or tab switched. Stopping Scribe.")
                self.is_meeting_active = False
                # You would add logic here to stop the scribe thread if you want

            time.sleep(3) # Poll every 3 seconds

    
        
    def get_meeting_summary(full_transcript):
        prompt = f"""
        You are an expert executive assistant. Below is a meeting transcript with speaker names.
        Please provide a structured summary including:
        1. Key Discussion Points
        2. Decisions Made
        3. Action Items (assigned to specific speakers if possible)
        
        Transcript:
        {full_transcript}
        """
        
        # Use your existing GeminiModel class
        gemini = GeminiModel()
        summary = gemini.generate_text(prompt)
        return summary
# Usage
# detector = SmartMeetingDetector()
# detector.start_watch()