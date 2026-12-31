import time
from selenium.webdriver.common.by import By

def start_meeting_transcription(driver, notion_client):
    # Create the new Notion page first
    page_id = notion_client.create_meeting_page(f"Meeting: {time.strftime('%Y-%m-%d %H:%M')}")
    
    full_transcript = []
    last_captured_line = ""
    print("[Scribe] Attempting to enable captions...")
    try:
        # 1. Look for the 'CC' button using its common jsname 'rS9pW'
        # Or look for the button with the 'aria-label'
        cc_button = driver.find_element(By.CSS_SELECTOR, "button[aria-label='Turn on captions'], button[jsname='rS9pW']")
        
        # 2. Check if it's already on. If not, click it.
        # Google Meet toggles the aria-label to 'Turn off captions' when active
        if "Turn on" in cc_button.get_attribute("aria-label"):
            cc_button.click()
            print("✅ Captions enabled automatically.")
            time.sleep(2) # Wait for DOM to generate caption containers
    except Exception as e:
        print(f"[WARN] Could not auto-enable captions: {e}. Please turn them on manually.")
        
    while True:
        try:
            # 1. Locate all caption blocks currently on screen
            # These are the containers that hold both the NAME and the TEXT
            caption_blocks = driver.find_elements(By.CSS_SELECTOR, "div[aria-label='Captions'] div.GvP98").copy()
            
            for block in caption_blocks:
                try:
                    # Scrape Name and Text from inside the block
                    speaker = block.find_element(By.CSS_SELECTOR, "div.GvP98").text
                    text_content = block.find_element(By.CSS_SELECTOR, "div.iT36F").text
                    
                    current_line = f"{speaker}: {text_content}"
                    
                    # Only save if it's new text
                    if current_line != last_captured_line:
                        print(f"[{speaker}] {text_content}")
                        notion_client.append_text_to_page(page_id, current_line)
                        full_transcript.append(current_line)
                        last_captured_line = current_line
                except:
                    continue
            
            time.sleep(1) # Check every second
            
            # If the Leave button is gone, the meeting has ended
            if not driver.find_elements(By.CSS_SELECTOR, "button[jsname='CQylAd']"):
                break
        except:
            break

    # Once finished, send everything to Gemini for the final summary
    finalize_meeting(page_id, "\n".join(full_transcript), notion_client)
    
def finalize_meeting(page_id, transcript, notion_client):
    from models.model import GeminiModel
    model = GeminiModel()
    
    prompt = f"Summarize this meeting transcript into key decisions and action items:\n\n{transcript}"
    summary = model.generate_text(prompt)
    
    notion_client.append_text_to_page(page_id, "---")
    notion_client.append_text_to_page(page_id, "**AI SUMMARY**")
    notion_client.append_text_to_page(page_id, summary)