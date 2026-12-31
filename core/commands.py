# core/commands.py
import subprocess
import datetime
import difflib
import os
import re
import sys
from openai import Client, audio
import spacy
import wikipedia
from winotify import Notification
from services.calendar_service import add_events_to_calendar
from services.email_processor import extract_events_from_emails
from utils.screen_interaction import ScreenInteraction
from services.email_service import send_email_cmd, send_formatted_email_cmd
from utils import file_manager, system_actions, notifier
from core import scheduler
import threading
from win10toast_click import ToastNotifier
from models.model import GeminiModel
from core.intent_router import answer_general_query

toaster = ToastNotifier()

def _close_match(word, possibilities, cutoff=0.7):
    matches = difflib.get_close_matches(word, possibilities, n=1, cutoff=cutoff)
    return matches[0] if matches else None

def get_time():
    return f"The time is {datetime.datetime.now().strftime('%H:%M:%S')}"

def get_date():
    return f"Today's date is {datetime.date.today().strftime('%B %d, %Y')}"

def open_app_cmd(app_name):
    return system_actions.open_app(app_name)

def search_cmd(query):
    system_actions.search_web(query)
    return f"Searching for {query}"

def play_cmd(query):
    system_actions.play_youtube(query)
    return f"Playing {query} on YouTube"

def weather_cmd(location=None):
    try:
        data = system_actions.get_weather(location)
        if isinstance(data, str):
            return data
        # data contains a dict with weather info
        return f"Weather in {data['name']}: {data['weather_desc']}, temperature {data['temp_c']}°C"
    except Exception as e:
        return f"Could not fetch weather: {e}"

def screenshot_cmd():
    try:
        result = system_actions.take_screenshot()
        return result
    except Exception as e:
        return f"Could not take screenshot: {e}"

def set_brightness_cmd(command_text):
    m = re.search(r"(\d{1,3})", command_text)
    if m:
        level = int(m.group(1))
        if 0 <= level <= 100:
            return system_actions.set_brightness(level)
        else:
            return "Brightness level must be between 0 and 100."
    return "Could not parse brightness level. Please say: 'Set brightness to N' where N is between 0 and 100."
    # return system_actions.set_brightness(100)

def toggle_airplane_mode_cmd():
    try:
        result = system_actions.toggle_airplane_mode()
        return result
    except Exception as e:
        return f"Could not toggle Airplane Mode: {e}"
    
def sys_stats_cmd():
    cpu, mem = system_actions.get_system_stats()
    return f"CPU usage: {cpu}% | RAM usage: {mem}%"

def get_battery_cmd():
    try:
        battery = system_actions.get_battery_status()
        return battery
    except Exception as e:
        return f"Could not get battery status: {e}"

def set_reminder_cmd(command_text):
    """
    Expected forms:
      - remind me to <task> at HH:MM
      - remind me to <task> in N minutes
      - list reminders
    """
    # try "remind me to X at HH:MM"
    m_at = re.search(r"remind me to (.+?) at (\d{1,2}:\d{2})", command_text, re.I)
    if m_at:
        task = m_at.group(1).strip()
        time_str = m_at.group(2).strip()
        job = scheduler.schedule_reminder_at(task, time_str)
        return f"Reminder set for {time_str}: {task}"

    m_in = re.search(r"remind me to (.+?) in (\d+)\s*minutes?", command_text, re.I)
    if m_in:
        task = m_in.group(1).strip()
        minutes = int(m_in.group(2))
        job = scheduler.schedule_reminder_in(task, minutes)
        return f"Reminder set in {minutes} minutes: {task}"

    
    return "Could not parse reminder. Please say: 'Remind me to <task> at HH:MM' or 'Remind me to <task> in N minutes'."
    
def list_reminders(command_text):    
    ls_rm = re.search(r"list reminders", command_text, re.I)
    if ls_rm:
        return scheduler.list_reminders()
    
def sys_action_cmd(action):
   system_actions.run_actions(action)
   return f"Running system command: {action}"

def wiki_cmd(query):
    try:
        q = query.replace("who is", "").replace("what is", "").strip()
        summary = wikipedia.summary(q, sentences=2, auto_suggest=True, redirect=True)
        return summary
    except Exception as e:
        return f"Could not find summary: {e}"
    
def send_email_cmd(to_email, subject, body):
    """Wrapper for sending email as a command."""
    print(f"Sending email to {to_email}...")
    response = send_email_cmd(to_email, subject, body)
    return response

def process_and_add_events_cmd():
    """
    Combines email processing and calendar integration.
    """
    events = extract_events_from_emails()
    #print("Extracted events from email sending to add the event to calendar")
    if isinstance(events, str):  
        return events
    
    if not events:
        return "No new events found in unread emails."
        
    # voice_output.speak(f"Found {len(events)} new events. Adding them to your calendar now.")
    #print("response from calendar is:")
    response = add_events_to_calendar(events)
    return response

# def run_background_task(command, title="Jarvis Task", message="Running in background..."):
#     """
#     Runs a given command as a background thread and shows a toast notification.
#     """
#     def task():
#         notifier.show_status_toast(title, f"{message}", threaded=True)
#         try:
#             subprocess.run(command, creationflags=subprocess.CREATE_NEW_CONSOLE)
#             notifier.show_status_toast(title, "✅ Task completed successfully.", threaded=True)
#         except Exception as e:
#             notifier.show_status_toast(title, f"❌ Task failed: {e}", threaded=True)

#     thread = threading.Thread(target=task, daemon=True)
#     thread.start()

def run_background_task(command, title="Jarvis Task", message="Running in background..."):
    
    # 🚨 Initial Status Toast: Send immediately from the main thread
    # Removed 'duration' and 'threaded' from the call, relying on notifier's internal threading
    notifier.show_status_toast(title, message) 

    def task():
        try:
            # 1. Run the subprocess (Scraper)
            # Use CREATE_NEW_CONSOLE to ensure the scraper runs visually in its own window
            subprocess.run(command, creationflags=subprocess.CREATE_NEW_CONSOLE) 
            
            # 2. Success Toast (Removed duration and threaded)
            notifier.show_status_toast(title, "✅ Task completed successfully.")
            
        except Exception as e:
            # 3. Failure Toast (Removed duration and threaded)
            notifier.show_status_toast(title, f"❌ Task failed: {e}")
            print(f"--- BACKGROUND TASK ERROR ---: {e}") 

    thread = threading.Thread(target=task, daemon=True)
    thread.start()

def placement_automation_cmd():
    try:
        # Get the path to the project root (D:\jarvis)
        # This assumes commands.py is inside core/
        project_root = os.path.join(os.path.dirname(__file__), "..")
        
        # Define the scraper path relative to the project root
        scraper_path_relative = os.path.join("utils", "live_scraper.py")
        
        # Determine the user data directory 
        user_data_dir = r"C:\Users\reddy\AppData\Local\Google\Chrome\User Data\Default"
        profile_dir = "Default"
        
        cmd = [
            sys.executable,  
            scraper_path_relative, 
            "--drives-url", "https://ums.lpu.in/Placements/HomePlacementStudent.aspx",
            "--user-data-dir", user_data_dir,
            "--profile-dir", profile_dir
        ]

        print(f"[DEBUG] Executing scraper from CWD: {project_root}")
        
        # 🚨 KEY FIX: Set the cwd to the project root
        result = subprocess.run(
            cmd, 
            cwd=project_root # <--- THIS is the fix
        )
        
        # ... (logging and return success message) ...
        print("\n--- SCRAPER OUTPUT ---")
        print(result.stdout)
        print("----------------------\n")
        
        return "The placement drive check and Notion update have been completed."

    except subprocess.CalledProcessError as e:
        # ... (error handling) ...
        print(f"\n--- SCRAPER ERROR ---: {e.stderr}")
        return f"❌ Placement automation failed! Error: {e.stderr[:200]}..."
    except Exception as e:
        return f"❌ Failed to start placement automation: {e}"
    
nlp=spacy.load("en_core_web_sm")

# Place this at the bottom of core/commands.py

def handle_command_intent(routing_data):
    """
    Dispatches commands using structured router payloads.
    Falls back to legacy NLP string parsing if legacy string input is provided.
    """
    # 1. Backward compatibility wrapper (if string is passed)
    if isinstance(routing_data, str):
        return handle_command(routing_data)
        
    # 2. Extract Intent and Parameters from the structured router dictionary
    intent = routing_data.get("intent")
    params = routing_data.get("extracted_parameters", {})
    
    print(f"[DISPATCHER] Routing intent: {intent} with params: {params}")
    
    # 3. Direct route maps matching RoutingSchema exactly
    if intent == "GET_TIME":
        return get_time()
        
    elif intent == "GET_DATE":
        return get_date()
        
    elif intent == "OPEN_APP":
        return open_app_cmd(params.get("app_name"))
        
    elif intent == "WEB_SEARCH":
        return search_cmd(params.get("query"))
        
    elif intent == "PLAY_YOUTUBE":
        return play_cmd(params.get("query"))
        
    elif intent == "GET_WEATHER":
        return weather_cmd(params.get("location"))
        
    elif intent == "TAKE_SCREENSHOT":
        return screenshot_cmd()
        
    elif intent == "SET_BRIGHTNESS":
        return system_actions.set_brightness(params.get("level", 50))
        
    elif intent == "TOGGLE_AIRPLANE_MODE":
        return toggle_airplane_mode_cmd()
        
    elif intent == "SYSTEM_STATS":
        return sys_stats_cmd()
        
    elif intent == "GET_BATTERY":
        return get_battery_cmd()
        
    elif intent == "SET_REMINDER":
        # Uses your scheduler library
        task = params.get("task", "Reminder")
        time_val = params.get("time", "10 minutes")
        # Route to your schedule helper dynamically
        if "minute" in time_val or "hour" in time_val:
            # Parse minutes out
            import re
            m = re.search(r"(\d+)", time_val)
            minutes = int(m.group(1)) if m else 10
            return scheduler.schedule_reminder_in(task, minutes)
        else:
            return scheduler.schedule_reminder_at(task, time_val)
            
    elif intent == "LIST_REMINDERS":
        return scheduler.list_reminders()
        
    elif intent == "SYSTEM_ACTION":
        return sys_action_cmd(params.get("action"))
        
    elif intent == "WIKIPEDIA_SEARCH":
        return wiki_cmd(params.get("query"))
        
    elif intent == "PROCESS_EMAIL_EVENTS":
        return process_and_add_events_cmd()
        
    elif intent == "PLACEMENT_AUTOMATION":
        return placement_automation_cmd()
        
    elif intent == "SEND_EMAIL":
        to_emails = params.get("to_emails", ["preethamreddyyelamancha@gmail.com"])
        subject = params.get("subject", "Automated Email from Jarvis")
        body = params.get("body", "")
        return send_formatted_email_cmd(to_emails, subject, body)
        
    elif intent == "MINIMIZE_WINDOW":
        return ScreenInteraction.minimize_window(title=params.get("window_name"))
        
    elif intent == "CLOSE_WINDOW":
        return ScreenInteraction.close_window(params.get("window_name"))
        
    elif intent == "TYPE_TEXT":
        return ScreenInteraction.type_in_textbox(params.get("target"), params.get("text"))
        
    elif intent == "CLICK_BUTTON":
        return ScreenInteraction.click_button(params.get("target"), params.get("button_name"))
        
    elif intent == "EXIT":
        return "Goodbye!"
        
    elif intent == "CONVERSATIONAL_CHAT":
        # Use our grounded search capability to respond without hallucinating
        raw_query = params.get("raw_command", routing_data.get("raw_command", ""))
        if not raw_query:
            # If routed here but query parameter extraction was raw
            raw_query = routing_data.get("extracted_parameters", {}).get("raw_command", "")
        return answer_general_query(raw_query)
        
    return "Sorry, I am not programmed to handle this action yet."




def handle_command(command: str ):
    doc = nlp(command.strip().lower())
    c = command.strip().lower()
    action = None
    time = None
    
    
    
    # reminder
    if any(token.lemma_ in ["remind", "reminder", "remember"] for token in doc):
        
        # --- Time/Duration Extraction (Your updated logic) ---
        
        # A. First, try to extract a formal Time/Duration entity (e.g., "10 minutes", "tomorrow")
        for ent in doc.ents:
            # Added 'CARDINAL' check for isolated numbers that *are* part of a larger time entity
            if ent.label_ in ["TIME", "DATE", "DURATION", "CARDINAL"]:
                # Only use CARDINAL if it looks like a time (e.g., not just 'a' or 'one')
                if ent.label_ == "CARDINAL" and ent.text in ["a", "one", "some", "the"]:
                    continue
                time = ent.text
                break
        
        # B. If no formal time entity is found, look for an isolated number near a time preposition
        if not time:
            for token in doc:
                if token.pos_ == "NUM" or token.text.isdigit():
                    if token.i > 0:
                        prev_token = doc[token.i - 1]
                        if prev_token.lemma_ in ["after", "in", "for"]: 
                            # Case: "at 10 am"
                            if token.i < len(doc) - 1 and doc[token.i + 1].lemma_ in ["o'clock", "am", "pm"]:
                                time = token.text + " " + doc[token.i + 1].text
                                break
                            
                            # Case: "after 10" -> Infer "minutes"
                            elif prev_token.lemma_ in ["after", "in", "for"]:
                                time = token.text + " minutes"
                                break


        for token in doc:
            # Target the main verbs that trigger the reminder (e.g., 'remind', 'set')
            if token.lemma_ in ["remind", "set", "tell"]:
                # Look for the complement (what the user is being reminded *to do*)
                for child in token.children:
                    # Common dependencies for the main action are xcomp (open clausal complement) or ccomp (clausal complement)
                    if child.dep_ in ["xcomp", "ccomp"]:
                        action = "".join([t.text_with_ws for t in child.subtree]).strip()
                        break
                if action:
                    break
            
            # Look for the action directly after 'reminder to'
            if token.lemma_ == "reminder" and token.i < len(doc) - 1 and doc[token.i + 1].lemma_ == "to":
                # Find the start of the action phrase (after 'to')
                start_index = token.i + 2
                
                # Exclude the time phrase from the action
                action_tokens = []
                for t in doc[start_index:]:
                    # Stop if we hit a known time preposition or a common filler
                    if t.lemma_ in ["after", "in", "for", "at"]:
                        break
                    # Ensure we don't include the time value itself
                    if time and t.text in time.split():
                        break
                    
                    action_tokens.append(t.text)
                
                action = " ".join(action_tokens).strip()
                if action:
                    break

        
        if not action:
            
            relevant_tokens = []
            
            ignore_lemmas = {"remind", "reminder", "remember", "me", "after", "in", "to", "for", "set", "a", "my"}
            
            for token in doc:
                if time and token.text in time.split():
                    continue
                
                if token.lemma_ not in ignore_lemmas and token.pos_ in ["VERB", "NOUN", "PROPN"]:
                    relevant_tokens.append(token.text)
            
            if relevant_tokens:
                action = " ".join(relevant_tokens).strip()

       
        if action == "drink" and time:  
            action = "drink water"
            
        if action and time:
            
            return f"Reminder set for: '{action}' in {time}"
        elif action:
            return f"Reminder set for: '{action}' - please specify the time."
        elif time:
            return f"Reminder time: {time} - but what should I remind you about?"
        else:
            return "I need more information to set a reminder. Please specify what and when."

    # Assuming nlp is loaded (nlp = spacy.load("en_core_web_sm"))
    # from utils import file_manager 

    # File Management Intents (Add this block in commands.py)
    # --- Find/List Files ---
    if any(kw in c for kw in ["list files", "show contents", "what's in"]):
        # Use regex to extract the target directory name, if specified
        m = re.search(r"(?:list|show contents of|what's in) (.+)", c)
        target_dir = m.group(1).strip() if m else "."
        
        # Simple cleanup to remove leading articles like 'the'
        if target_dir.lower().startswith("the "):
            target_dir = target_dir[4:]
            
        return file_manager.list_directory_contents(target_dir)

    # --- Create Directory ---
    if any(kw in c for kw in ["create folder", "make directory"]):
        m = re.search(r"(?:create folder|make directory) called (.+)", c)
        if m:
            dir_name = m.group(1).strip()
            return file_manager.create_directory(dir_name)
        return "Please specify the name of the folder you want to create."

    # --- Move/Rename File ---
    if any(kw in c for kw in ["move", "rename"]):
        # Example: "move fileA to folderB" OR "rename oldName to newName"
        m = re.search(r"move (.+) to (.+)", c)
        if m:
            source = m.group(1).strip()
            destination = m.group(2).strip()
            return file_manager.move_file_or_dir(source, destination)
            
        m = re.search(r"rename (.+) to (.+)", c)
        if m:
            source = m.group(1).strip()
            destination = m.group(2).strip()
            return file_manager.move_file_or_dir(source, destination)
        
        # If the user just says "move" or "rename", prompt for full command
        return "Please specify the source and destination for the move/rename operation."

    # --- Delete File/Folder ---
    if any(kw in c for kw in ["delete file", "remove folder", "erase"]):
        # Example: "delete the file named documents/report.txt"
        m = re.search(r"(?:delete|remove|erase) (?:file|folder)? (.+)", c)
        if m:
            target = m.group(1).strip()
            return file_manager.delete_file_or_dir(target)
        return "Please specify the file or folder you want to delete."
    
    # Placement drive automation
    if any(kw in command for kw in [
        "placement drive", "placement portal", "update placements notion", "check jobs", "summarize drives"
    ]):
        try:
            base_path = os.path.dirname(__file__)
            scraper_path = os.path.join(base_path, "live_scraper.py")

            cmd = [
                "python",
                scraper_path,
                "--mode", "attach",
                "--drives-url", "https://ums.lpu.in/Placements/HomePlacementStudent.aspx"
            ]

            run_background_task(
                cmd,
                title="Placement Automation",
                message="Summarizing latest placement drives and updating Notion..."
            )

            return "I'm checking the latest placement drives and updating your Notion page in the background."

        except Exception as e:
            return f"❌ Failed to start placement automation: {e}"


    # Check for events from emails
    if "check for events" in c or "process my unread emails" in c:
        return run_background_task(
            process_and_add_events_cmd,
            title="Email Event Extraction",
            message="Processing unread emails to extract events..."
        )
        # return process_and_add_events_cmd()
        
    # Quit
    if c in ("exit", "quit", "bye"):
        return "Goodbye!"

    # Open app
    if c.startswith("open "):
        app = c.split("open ", 1)[1].strip()
        return open_app_cmd(app)

    # Search
    if c.startswith("search "):
        q = command.split("search ", 1)[1].strip()
        return search_cmd(q)

    # Play
    if c.startswith("play "):
        q = command.split("play ", 1)[1].strip()
        return play_cmd(q)

    # Weather
    if "weather" in c:
        # try to extract location after 'in'
        m = re.search(r"weather(?: in)? (.+)", command, re.I)
        loc = m.group(1).strip() if m else None
        return weather_cmd(loc)

    # System stats
    if "cpu" in c or "ram" in c or "system status" in c or "system stats" in c:
        return sys_stats_cmd()

    # Reminder
    # if "remind me" in c:
    #     return set_reminder_cmd(command)
    
    if "list reminders" in c:
        return scheduler.list_reminders()

    # Wikipedia quick queries
    if c.startswith("who is ") or c.startswith("what is ") or c.startswith("tell me about "):
        return wiki_cmd(command)

    # System actions
    sys_actions = ["shutdown", "restart", "log off", "lock","sleep"]
    for action in sys_actions:
        if action in c:
            return sys_action_cmd(action)

    if "screenshot" in c or "screen shot" in c or "capture screen" in c:
        return screenshot_cmd()
    
    if "battery" in c or "battery status" in c or "battery percentage" in c:
        return get_battery_cmd()
    
    if "set brightness to" in c or "set screen brightness to" in c or "adjust brightness to" in c or "change brightness to" in c or "brightness" in c:
        return set_brightness_cmd(c)
    
    if "airplane mode" in c or "flight mode" in c or "toggle airplane mode" in c or "toggle flight mode" in c or "turn on airplane mode" in c or "turn off airplane mode" in c:
        return toggle_airplane_mode_cmd()
    
    if "send email" in command:
    # Example pattern: "send email to a@gmail.com,b@gmail.com about Meeting tomorrow"
        m = re.search(r"send email to ([\w@.,]+) about (.+)", command, re.I)
        if m:
            to_emails = [email.strip() for email in m.group(1).split(",")]
            subject = "Automated Email from jarvis virtual assistant of reddypreetham20004@gmail.com"
            body = m.group(2)
        else:
            # fallback values
            to_emails = ["preethamreddyyelamancha@gmail.com"]
            subject = "Test Email"
            body = "This is a test email sent from Jarvis."

        # return send_email_cmd(to_emails, subject, body)
        return send_formatted_email_cmd(to_emails, subject, body)

    if "minimize" in c:
        m = re.search(r"minimize (.+)", c)
        return ScreenInteraction.minimize_window(m.group(1))

    if "close" in c:
        m = re.search(r"close (.+)", c)
        return ScreenInteraction.close_window(m.group(1))

    if "type" in c:
        m = re.search(r"type (.+) in (.+)", c)
        return ScreenInteraction.type_in_textbox(m.group(2), m.group(1))

    if "click" in c:
        m = re.search(r"click (.+) in (.+)", c)
        return ScreenInteraction.click_button(m.group(2), m.group(1))

     # Time/Date
    if "time" in c:
        return get_time()
    if "date" in c:
        return get_date()
    
    # fallback
    return "Sorry, I didn't understand that."
