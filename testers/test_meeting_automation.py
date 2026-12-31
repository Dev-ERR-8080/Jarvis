from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

opts = Options()
opts.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
driver = webdriver.Chrome(options=opts)

# Test the specific selector
try:
    btn = driver.find_element(By.CSS_SELECTOR, "button[aria-label='Leave call']")
    print("✅ Success! Jarvis found the Leave button.")
except:
    print("❌ Failed. Still can't see the button. Check if you are in the actual call.")