# """
# Jarvis 2.0 Local MCP Server
# Exposes local hardware, screen interaction, and OS tools via the Model Context Protocol.
# """
# import os
# import sys
# import datetime
# import re
# import subprocess
# import threading
# from typing import List, Optional

# # Append project root to sys.path to allow execution from any directory
# PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# if PROJECT_ROOT not in sys.path:
#     sys.path.insert(0, PROJECT_ROOT)

# # Import the official FastMCP SDK
# from mcp.server.fastmcp import FastMCP

# # Import your existing Jarvis 2.0 system libraries
# from utils.screen_interaction import ScreenInteraction
# from services.email_service import send_formatted_email_cmd
# from services.calendar_service import add_events_to_calendar
# from services.email_processor import extract_events_from_emails
# from utils import file_manager, system_actions, notifier
# from core import scheduler

# # Initialize the FastMCP instance
# mcp = FastMCP("Jarvis 2.0 Local Engine")

# # =====================================================================
# # 1. Hardware & System Telemetry Tools
# # =====================================================================

# @mcp.tool()
# def get_system_time() -> str:
#     """
#     Retrieves the current local system time on the host machine.
#     """
#     return f"The current local time is {datetime.datetime.now().strftime('%H:%M:%S')}"


# @mcp.tool()
# def get_system_date() -> str:
#     """
#     Retrieves today's local system date on the host machine.
#     """
#     return f"Today's date is {datetime.date.today().strftime('%B %d, %Y')}"


# @mcp.tool()
# def get_system_stats() -> str:
#     """
#     Queries current hardware performance metrics (CPU usage % and RAM utilization %).
#     """
#     cpu, mem = system_actions.get_system_stats()
#     return f"CPU utilization: {cpu}% | RAM utilization: {mem}%"


# @mcp.tool()
# def get_battery_status() -> str:
#     """
#     Retrieves the system battery charge percentage and plug-in status.
#     """
#     try:
#         return system_actions.get_battery_status()
#     except Exception as e:
#         return f"Could not query battery status: {e}"


# @mcp.tool()
# def set_screen_brightness(level: int) -> str:
#     """
#     Adjusts the host laptop monitor brightness.

#     :param level: Brightness level percentage strictly between 0 and 100.
#     """
#     if not (0 <= level <= 100):
#         return "Error: Brightness level must be integer between 0 and 100."
#     try:
#         return system_actions.set_brightness(level)
#     except Exception as e:
#         return f"Failed to set brightness: {e}"


# @mcp.tool()
# def toggle_airplane_mode() -> str:
#     """
#     Toggles Windows Airplane/Flight Mode state.
#     """
#     try:
#         return system_actions.toggle_airplane_mode()
#     except Exception as e:
#         return f"Could not toggle airplane mode: {e}"


# @mcp.tool()
# def execute_system_state_action(action: str) -> str:
#     """
#     Triggers administrative hardware energy states.

#     :param action: Must be exactly one of: 'shutdown', 'restart', 'log off', 'lock', 'sleep'.
#     """
#     valid_actions = ["shutdown", "restart", "log off", "lock", "sleep"]
#     if action.lower() not in valid_actions:
#         return f"Error: '{action}' is not a valid system action. Choose from {valid_actions}."
    
#     system_actions.run_actions(action.lower())
#     return f"Triggered system action state: {action}"


# # =====================================================================
# # 2. Desktop Interface & Screen-AI Tools
# # =====================================================================

# @mcp.tool()
# def take_system_screenshot() -> str:
#     """
#     Captures a full screenshot of the primary display and saves it to your local environment.
#     """
#     try:
#         return system_actions.take_screenshot()
#     except Exception as e:
#         return f"Failed to capture system display: {e}"


# @mcp.tool()
# def minimize_desktop_window(window_name: str) -> str:
#     """
#     Minimizes an active window application matching the provided title/name.

#     :param window_name: The visible title or executable name of the target window.
#     """
#     try:
#         return ScreenInteraction.minimize_window(title=window_name)
#     except Exception as e:
#         return f"Failed to minimize window '{window_name}': {e}"


# @mcp.tool()
# def close_desktop_window(window_name: str) -> str:
#     """
#     Closes an active window application matching the provided title/name.

#     :param window_name: The visible title or executable name of the target window.
#     """
#     try:
#         return ScreenInteraction.close_window(window_name)
#     except Exception as e:
#         return f"Failed to close window '{window_name}': {e}"


# @mcp.tool()
# def type_text_in_textbox(target: str, text: str) -> str:
#     """
#     Inputs text programmatically into a focused text-field or element coordinates on screen.

#     :param target: Description or UI label of the destination element or relative window position.
#     :param text: The exact string block to type.
#     """
#     try:
#         return ScreenInteraction.type_in_textbox(target, text)
#     except Exception as e:
#         return f"Failed to type input: {e}"


# @mcp.tool()
# def click_screen_button(target: str, button_name: str) -> str:
#     """
#     Performs a virtual click action on an identified application interface button or coordinates.

#     :param target: Description of the application layout or parent container.
#     :param button_name: The visible label or descriptor of the button target.
#     """
#     try:
#         return ScreenInteraction.click_button(target, button_name)
#     except Exception as e:
#         return f"Failed to perform click action: {e}"


# # =====================================================================
# # 3. Productivity & Automation Services
# # =====================================================================

# @mcp.tool()
# def send_email_message(to_emails: List[str], subject: str, body: str) -> str:
#     """
#     Sends a formatted email message to a list of recipients.

#     :param to_emails: List of recipient email addresses.
#     :param subject: Topic line of the email.
#     :param body: The text body contents of the message.
#     """
#     try:
#         return send_formatted_email_cmd(to_emails, subject, body)
#     except Exception as e:
#         return f"Failed to dispatch email transaction: {e}"


# @mcp.tool()
# def schedule_desktop_reminder(task: str, time_expr: str) -> str:
#     """
#     Schedules a local desktop notification reminder.

#     :param task: The topic or activity the user wants to be reminded of.
#     :param time_expr: The designated time to trigger. Can be a 24-hour format (e.g., "15:30") or a relative duration string (e.g., "15 minutes").
#     """
#     try:
#         # Check if duration descriptor is relative
#         if any(unit in time_expr.lower() for unit in ["minute", "hour"]):
#             import re
#             m = re.search(r"(\d+)", time_expr)
#             minutes = int(m.group(1)) if m else 10
#             print(f"[DEBUG] Scheduling reminder in {minutes} minutes for task: '{task}'")
#             scheduler.schedule_reminder_in(task, minutes)
#             return f"Success: Reminder scheduled in {minutes} minutes for '{task}'."
#         else:
#             # Absolute 24-hour format expected: HH:MM
#             scheduler.schedule_reminder_at(task, time_expr)
#             return f"Success: Reminder scheduled at {time_expr} for '{task}'."
#     except Exception as e:
#         return f"Failed to parse or save reminder schema: {e}. Ensure absolute times use 'HH:MM'."


# @mcp.tool()
# def list_desktop_reminders() -> str:
#     """
#     Returns an index of all active pending desktop notifications and reminders.
#     """
#     try:
#         return scheduler.list_reminders()
#     except Exception as e:
#         return f"Failed to retrieve reminders index: {e}"


# @mcp.tool()
# def run_placement_sync_automation() -> str:
#     """
#     Launches the background Selenium/Chrome placement drive observer to update your personal Notion page.
#     """
#     try:
#         scraper_path_relative = os.path.join("utils", "live_scraper.py")
#         user_data_dir = r"C:\Users\reddy\AppData\Local\Google\Chrome\User Data\Default"
#         profile_dir = "Default"
        
#         cmd = [
#             sys.executable,  
#             scraper_path_relative, 
#             "--drives-url", "https://ums.lpu.in/Placements/HomePlacementStudent.aspx",
#             "--user-data-dir", user_data_dir,
#             "--profile-dir", profile_dir
#         ]

#         print(f"[DEBUG] Executing scraper from CWD: {PROJECT_ROOT}")
        
#         # Async run to prevent blocking client stream
#         def task():
#             try:
#                 subprocess.run(cmd, cwd=PROJECT_ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE)
#                 notifier.show_status_toast("Placement Automation", "✅ Sync update successfully pushed to Notion.")
#             except Exception as e:
#                 notifier.show_status_toast("Placement Automation", f"❌ Execution failed: {e}")

#         thread = threading.Thread(target=task, daemon=True)
#         thread.start()
        
#         return "Placement Drive automation process initiated. Updating your Notion database in the background."
#     except Exception as e:
#         return f"Failed to launch scraper daemon: {e}"


# @mcp.tool()
# def sync_calendar_email_events() -> str:
#     """
#     Scans unread Gmail messages, extracts meeting itineraries, and writes them to Google Calendar.
#     """
#     try:
#         events = extract_events_from_emails()
#         if isinstance(events, str):  
#             return events
        
#         if not events:
#             return "No new events found in unread emails."
            
#         return add_events_to_calendar(events)
#     except Exception as e:
#         return f"Error occurred during event sync: {e}"


# # Run server if executed directly
# if __name__ == "__main__":
#     mcp.run()

# core/mcp_server.py




"""
Jarvis 2.0 Local MCP Server
Exposes local hardware, screen interaction, and OS tools via the Model Context Protocol.
"""
import json
import os
import sys
import webbrowser

# =====================================================================
# 🚨 CRITICAL PROTOCOL GUARD: Protect stdout from import-level prints
# =====================================================================
# We temporarily redirect stdout to stderr. This prevents imported modules 
# from writing debug statements (like ChromaDB or Redis load confirmations) 
# to stdout, which corrupts the JSON-RPC transport stream and crashes the client.
original_stdout = sys.stdout
sys.stdout = sys.stderr

import datetime
import re
import subprocess
import threading
from typing import List, Optional

#imports for phase 5. Dynamic Mode-State Orchestration Tools
import shutil

# Append project root to sys.path to allow execution from any directory
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from mcp.server.fastmcp import FastMCP

# Import your existing Jarvis 2.0 system libraries
from utils.screen_interaction import ScreenInteraction
from services.email_service import send_formatted_email_cmd
from services.calendar_service import add_events_to_calendar
from services.email_processor import extract_events_from_emails
from utils import file_manager, system_actions, notifier
from core import scheduler

# Initialize the FastMCP instance
mcp = FastMCP("Jarvis 2.0 Local Engine")

# Graceful import of RAG memory components
try:
    from memory.memory_RAG import store_personal_fact, retrieve_personal_context
    RAG_AVAILABLE = True
except ImportError:
    print("[WARN] memory_RAG module not found. RAG operations will be bypassed.")
    RAG_AVAILABLE = False

# =====================================================================
# 1. Hardware & System Telemetry Tools
# =====================================================================

@mcp.tool()
def get_system_time() -> str:
    """
    Retrieves the current local system time on the host machine.
    """
    return f"The current local time is {datetime.datetime.now().strftime('%H:%M:%S')}"


@mcp.tool()
def get_system_date() -> str:
    """
    Retrieves today's local system date on the host machine.
    """
    return f"Today's date is {datetime.date.today().strftime('%B %d, %Y')}"


@mcp.tool()
def get_system_stats() -> str:
    """
    Queries current hardware performance metrics (CPU usage % and RAM utilization %).
    """
    cpu, mem = system_actions.get_system_stats()
    return f"CPU utilization: {cpu}% | RAM utilization: {mem}%"


@mcp.tool()
def get_battery_status() -> str:
    """
    Retrieves the system battery charge percentage and plug-in status.
    """
    try:
        return system_actions.get_battery_status()
    except Exception as e:
        return f"Could not query battery status: {e}"


@mcp.tool()
def set_screen_brightness(level: int) -> str:
    """
    Adjusts the host laptop monitor brightness.

    :param level: Brightness level percentage strictly between 0 and 100.
    """
    if not (0 <= level <= 100):
        return "Error: Brightness level must be integer between 0 and 100."
    try:
        return system_actions.set_brightness(level)
    except Exception as e:
        return f"Failed to set brightness: {e}"


@mcp.tool()
def toggle_airplane_mode() -> str:
    """
    Toggles Windows Airplane/Flight Mode state.
    """
    try:
        return system_actions.toggle_airplane_mode()
    except Exception as e:
        return f"Could not toggle airplane mode: {e}"


@mcp.tool()
def execute_system_state_action(action: str) -> str:
    """
    Triggers administrative hardware energy states.

    :param action: Must be exactly one of: 'shutdown', 'restart', 'log off', 'lock', 'sleep'.
    """
    valid_actions = ["shutdown", "restart", "log off", "lock", "sleep"]
    if action.lower() not in valid_actions:
        return f"Error: '{action}' is not a valid system action. Choose from {valid_actions}."
    
    system_actions.run_actions(action.lower())
    return f"Triggered system action state: {action}"


# =====================================================================
# 2. Desktop Interface & Screen-AI Tools
# =====================================================================

@mcp.tool()
def take_system_screenshot() -> str:
    """
    Captures a full screenshot of the primary display and saves it to your local environment.
    """
    try:
        return system_actions.take_screenshot()
    except Exception as e:
        return f"Failed to capture system display: {e}"


@mcp.tool()
def minimize_desktop_window(window_name: str) -> str:
    """
    Minimizes an active window application matching the provided title/name.

    :param window_name: The visible title or executable name of the target window.
    """
    try:
        return ScreenInteraction.minimize_window(title=window_name)
    except Exception as e:
        return f"Failed to minimize window '{window_name}': {e}"


@mcp.tool()
def close_desktop_window(window_name: str) -> str:
    """
    Closes an active window application matching the provided title/name.

    :param window_name: The visible title or executable name of the target window.
    """
    try:
        return ScreenInteraction.close_window(window_name)
    except Exception as e:
        return f"Failed to close window '{window_name}': {e}"


@mcp.tool()
def type_text_in_textbox(target: str, text: str) -> str:
    """
    Inputs text programmatically into a focused text-field or element coordinates on screen.

    :param target: Description or UI label of the destination element or relative window position.
    :param text: The exact string block to type.
    """
    try:
        return ScreenInteraction.type_in_textbox(target, text)
    except Exception as e:
        return f"Failed to type input: {e}"


@mcp.tool()
def click_screen_button(target: str, button_name: str) -> str:
    """
    Performs a virtual click action on an identified application interface button or coordinates.

    :param target: Description of the application layout or parent container.
    :param button_name: The visible label or descriptor of the button target.
    """
    try:
        return ScreenInteraction.click_button(target, button_name)
    except Exception as e:
        return f"Failed to perform click action: {e}"


# =====================================================================
# 3. Productivity & Automation Services
# =====================================================================

@mcp.tool()
def send_email_message(to_emails: List[str], subject: str, body: str) -> str:
    """
    Sends a formatted email message to a list of recipients.

    :param to_emails: List of recipient email addresses.
    :param subject: Topic line of the email.
    :param body: The text body contents of the message.
    """
    try:
        return send_formatted_email_cmd(to_emails, subject, body)
    except Exception as e:
        return f"Failed to dispatch email transaction: {e}"


@mcp.tool()
def schedule_desktop_reminder(task: str, time_expr: str) -> str:
    """
    Schedules a local desktop reminder.
    
    :param task: The topic of the reminder.
    :param alarm_time_24h: The exact scheduled trigger time strictly formatted as 'HH:MM' in 24-hour notation (e.g., '15:00', '09:30'). Do not pass relative descriptions like 'p.m.' or 'tomorrow'.
    """
    try:
        # Check if duration descriptor is relative
        if any(unit in time_expr.lower() for unit in ["minute", "hour"]):
            m = re.search(r"(\d+)", time_expr)
            minutes = int(m.group(1)) if m else 10
            scheduler.schedule_reminder_in(task, minutes)
            return f"Success: Reminder scheduled in {minutes} minutes for '{task}'."
        else:
            # Absolute 24-hour format expected: HH:MM
            scheduler.schedule_reminder_at(task, time_expr)
            return f"Success: Reminder scheduled at {time_expr} for '{task}'."
    except Exception as e:
        return f"Failed to parse or save reminder schema: {e}. Ensure absolute times use 'HH:MM'."


@mcp.tool()
def list_desktop_reminders() -> str:
    """
    Returns an index of all active pending desktop notifications.
    """
    try:
        return scheduler.list_reminders()
    except Exception as e:
        return f"Failed to retrieve reminders index: {e}"


@mcp.tool()
def run_placement_sync_automation() -> str:
    """
    Launches the background Selenium/Chrome placement drive observer to update your personal Notion page.
    """
    try:
        scraper_path_relative = os.path.join("utils", "live_scraper.py")
        user_data_dir = r"C:\Users\reddy\AppData\Local\Google\Chrome\User Data\Default"
        profile_dir = "Default"
        
        cmd = [
            sys.executable,  
            scraper_path_relative, 
            "--drives-url", "https://ums.lpu.in/Placements/HomePlacementStudent.aspx",
            "--user-data-dir", user_data_dir,
            "--profile-dir", profile_dir
        ]

        # Async run to prevent blocking client stream
        def task():
            try:
                subprocess.run(cmd, cwd=PROJECT_ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE)
                notifier.show_status_toast("Placement Automation", "✅ Sync update successfully pushed to Notion.")
            except Exception as e:
                notifier.show_status_toast("Placement Automation", f"❌ Execution failed: {e}")

        thread = threading.Thread(target=task, daemon=True)
        thread.start()
        
        return "Placement Drive automation process initiated. Updating your Notion database in the background."
    except Exception as e:
        return f"Failed to launch scraper daemon: {e}"


@mcp.tool()
def sync_calendar_email_events() -> str:
    """
    Scans unread Gmail messages, extracts meeting itineraries, and writes them to Google Calendar.
    """
    try:
        events = extract_events_from_emails()
        if isinstance(events, str):  
            return events
        
        if not events:
            return "No new events found in unread emails."
            
        return add_events_to_calendar(events)
    except Exception as e:
        return f"Error occurred during event sync: {e}"



# =====================================================================
# 4. Personal Memory & Custom RAG Integrations
# =====================================================================

@mcp.tool()
def list_all_personal_memories() -> str:
    """
    Retrieves all stored facts, preferences, and customized details you have asked Jarvis to remember.
    Use this to see what Jarvis currently knows about you.
    """
    if not RAG_AVAILABLE:
        return "Error: ChromaDB local memory engine is currently offline or inaccessible."
    try:
        from memory.memory_RAG import retrieve_personal_context
        results =  retrieve_personal_context()
        documents = results.get("documents", [])
        if not documents:
            return "Jarvis hasn't saved any personal memories yet! You can say 'remember that I live in India' to add one."
        
        memories_list = "\n".join([f"- {doc}" for doc in documents])
        return f"Here are the things I currently remember about you:\n{memories_list}"
    except Exception as e:
        return f"Failed to retrieve personal memories: {e}"


@mcp.tool()
def index_local_file_to_rag(file_path: str) -> str:
    """
    Ingests and indexes a local text or markdown file (.txt, .md) from your laptop into your long-term RAG memory.
    This allows Jarvis to customize answers using your personal files, drafts, and notes.

    :param file_path: The absolute path of the text file on your laptop.
    """
    if not RAG_AVAILABLE:
        return "Error: Memory RAG system is currently offline."
    
    if not os.path.exists(file_path):
        return f"Error: File not found at '{file_path}'"
    
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read().strip()
            
        if not content:
            return "Error: The selected file is empty."
        
        # Split content into paragraph chunks to preserve meaning
        chunks = [c.strip() for c in re.split(r'\n\n+', content) if c.strip()]
        
        # Fallback if no clean paragraph divisions exist
        if len(chunks) <= 1:
            chunks = [content[i:i+500] for i in range(0, len(content), 500)]
            
        indexed_count = 0
        from memory.memory_RAG import store_personal_fact
        
        # Caps the chunks per file to prevent API key quota exhaustion
        for chunk in chunks[:15]: 
            if len(chunk) < 10:
                continue
            labeled_chunk = f"From local file ({os.path.basename(file_path)}): {chunk}"
            store_personal_fact(labeled_chunk)
            indexed_count += 1
            
        return f"Success: Chunked and indexed {indexed_count} knowledge chunks from '{os.path.basename(file_path)}' into your RAG collection!"
    except Exception as e:
        return f"Failed to index local file to RAG: {e}"


@mcp.tool()
def sync_reminders_to_rag() -> str:
    """
    Syncs all current schedules and events from 'reminder.json' directly into your long-term RAG context.
    Ensures Jarvis automatically recalls your active reminders during conversational queries.
    """
    if not RAG_AVAILABLE:
        return "Error: RAG database is currently offline."
    
    possible_paths = [
        os.path.join(PROJECT_ROOT, "reminder.json"),
        os.path.join(PROJECT_ROOT, "core", "reminder.json"),
        "reminder.json"
    ]
    
    reminder_file = None
    for path in possible_paths:
        if os.path.exists(path):
            reminder_file = path
            break
            
    if not reminder_file:
        return "Error: 'reminder.json' could not be found. Make sure you have scheduled at least one reminder first."
    
    try:
        with open(reminder_file, "r") as f:
            data = json.load(f)
            
        reminders_list = data if isinstance(data, list) else data.get("reminders", [])
        if not reminders_list:
            return "Your reminder list is currently empty. There are no reminders to sync."
            
        synced_count = 0
        from memory.memory_RAG import store_personal_fact
        for item in reminders_list:
            task = item.get("task", "Reminder")
            time_val = item.get("time") or item.get("time_expr") or "Unspecified time"
            date_val = item.get("date") or "Unspecified date"
            
            fact = f"Active reminder scheduled: Task is '{task}', scheduled on {date_val} at {time_val}."
            store_personal_fact(fact)
            synced_count += 1
            
        return f"Success: Synced {synced_count} active reminders from 'reminder.json' into your persistent RAG database."
    except Exception as e:
        return f"Failed to sync reminders database: {e}"


# =====================================================================
# 5. Dynamic Mode-State Orchestration Tools
# =====================================================================

@mcp.tool()
def list_workspace_profiles() -> str:
    """
    Lists the available custom workspaces and projects defined inside your 'workspaces.json'.
    """
    path = os.path.join(PROJECT_ROOT, "workspaces.json")
    if not os.path.exists(path):
        return "Error: 'workspaces.json' configuration file not found."
    try:
        with open(path, "r") as f:
            data = json.load(f)
        return json.dumps(data, indent=2)
    except Exception as e:
        return f"Failed to read workspaces database: {e}"


# @mcp.tool()
# def execute_workspace_transition(mode: str, target: Optional[str] = None) -> str:
#     """
#     Switches active operating modes and launches respective workspace environments.
    
#     :param mode: Target system mode. Must be one of: 'work', 'gaming', 'relaxed'.
#     :param target: Specific profile or project name within that mode (e.g., 'jarvis', 'capstone').
#     """
#     path = os.path.join(PROJECT_ROOT, "workspaces.json")
#     if not os.path.exists(path):
#         return "Error: 'workspaces.json' not found."
        
#     try:
#         with open(path, "r") as f:
#             config = json.load(f)
            
#         mode_lower = mode.lower().strip()
#         if mode_lower not in config:
#             return f"Error: '{mode}' is not a recognized mode. Choose from {list(config.keys())}."
            
#         import psutil
#         cleanup_list = config[mode_lower].get("cleanup_apps", [])
#         killed_count = 0
#         for proc in psutil.process_iter(['name']):
#             try:
#                 if proc.info['name'] and proc.info['name'].lower() in [app.lower() for app in cleanup_list]:
#                     proc.terminate()
#                     killed_count += 1
#             except (psutil.NoSuchProcess, psutil.AccessDenied):
#                 continue
                
#         status_msg = f"Mode transition hook initiated! Swapped to {mode_lower.upper()} mode. Closed {killed_count} distracting processes.\n"
        
#         if mode_lower == "work":
#             if not target:
#                 return "Error: 'work' mode requires a specific target project name."
#             projects = config["work"].get("projects", {})
            
#             # Allow fuzzy matching for targets (e.g., "capstone" matches the key)
#             matched_project_key = next((k for k in projects.keys() if k.lower() == target.lower()), None)
            
#             if not matched_project_key:
#                 return f"Error: Project '{target}' not found in workspaces.json. Options: {list(projects.keys())}."
                
#             project = projects[matched_project_key]
#             dir_path = project.get("directory")
            
#             # --- 1. Launch Editors ---
#             editors = project.get("editor")
#             if isinstance(editors, str):
#                 editors = [editors]
                
#             for editor in editors:
#                 # Support both simple strings and advanced dicts with explicit target paths
#                 if isinstance(editor, dict):
#                     ed_name = editor.get("name", "")
#                     ed_path = editor.get("path", dir_path)
#                 else:
#                     ed_name = editor
#                     ed_path = dir_path
                    
#                 if "VS Code" in ed_name:
#                     subprocess.Popen(f'code "{ed_path}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                     status_msg += f"-> Launched VS Code for {ed_path}.\n"
#                 elif "IntelliJ IDEA" in ed_name:
#                     # Uses the standard Windows command line launcher for IntelliJ
#                     subprocess.Popen(f'idea "{ed_path}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                     status_msg += f"-> Launched IntelliJ IDEA for {ed_path}.\n"
#                 elif "Android Studio" in ed_name:
#                     # 'studio64' is the standard Windows launcher for Android Studio
#                     subprocess.Popen(f'studio64 "{ed_path}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                     status_msg += f"-> Launched Android Studio for {ed_path}.\n"

#             # --- 2. Launch Background Services (Terminals) ---
#             services = project.get("services", [])
#             for service in services:
#                 cmd = service.get("cmd")
#                 working_dir = service.get("working_dir", dir_path)
#                 name = service.get("name", "Service")
                
#                 # We use start cmd /k to spawn a visible terminal window for the service
#                 # so you can see the logs (Maven, Node, Uvicorn) without it blocking Jarvis
#                 subprocess.Popen(f'start "{name}" cmd /k "{cmd}"', shell=True, cwd=working_dir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                 status_msg += f"-> Spun up runtime: {name} in {working_dir}\n"
                
#             # --- 3. Open Browser Dashboards ---
#             import time
#             time.sleep(2) # Brief pause to allow Docker/React/Spring to bind ports
#             for url in project.get("urls", []):
#                 webbrowser.open(url)
#                 status_msg += f"-> Opened portal: {url}\n"
                
#         elif mode_lower == "gaming":
#             profiles = config["gaming"].get("profiles", {})
#             if target and target in profiles:
#                 profile = profiles[target]
#                 subprocess.Popen([profile.get("path")] + profile.get("args", []), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                 status_msg += f"-> Loaded gaming client: {target}\n"
#             else:
#                 steam_path = r"C:\Program Files (x86)\Steam\steam.exe"
#                 if os.path.exists(steam_path):
#                     subprocess.Popen([steam_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
#                     status_msg += "-> Loaded Steam gaming platform.\n"
                    
#         return status_msg
#     except Exception as e:
#         return f"Failed to execute workspace transition: {e}"



def _resolve_command(cmd_name: str, env_var_name: Optional[str] = None) -> Optional[str]:
    """Resolves an executable from custom System Environment Variables or Windows PATH."""
    if env_var_name:
        # Check exact name, uppercase, and common spelling variants
        candidates = [env_var_name, env_var_name.upper(), env_var_name.lower()]
        if "intellij" in env_var_name.lower():
            candidates.extend(["inteliji", "INTELIJI"])
        elif "android" in env_var_name.lower():
            candidates.extend(["andriod studio", "ANDRIOD STUDIO"])
            
        for var in candidates:
            env_path = os.getenv(var)
            if env_path:
                clean_p = env_path.strip('"').strip()
                # If the env var points to the \bin folder instead of the .exe, append cmd_name
                if os.path.isdir(clean_p):
                    full_exe = os.path.join(clean_p, cmd_name)
                    if os.path.isfile(full_exe):
                        return full_exe
                elif os.path.isfile(clean_p):
                    return clean_p
    return shutil.which(cmd_name)

@mcp.tool()
def execute_workspace_transition(mode: str, target: Optional[str] = None) -> str:
    """
    Switches active operating modes and launches respective workspace environments.
    
    :param mode: Target system mode. Must be one of: 'work', 'gaming', 'relaxed'.
    :param target: Specific profile or project name within that mode (e.g., 'jarvis', 'capstone').
    """
    path = os.path.join(PROJECT_ROOT, "workspaces.json")
    if not os.path.exists(path):
        return "Error: 'workspaces.json' not found."
        
    try:
        with open(path, "r") as f:
            config = json.load(f)
            
        mode_lower = mode.lower().strip()
        if mode_lower not in config:
            return f"Error: '{mode}' is not a recognized mode. Choose from {list(config.keys())}."
            
        import psutil
        cleanup_list = config[mode_lower].get("cleanup_apps", [])
        killed_count = 0
        for proc in psutil.process_iter(['name']):
            try:
                if proc.info['name'] and proc.info['name'].lower() in [app.lower() for app in cleanup_list]:
                    proc.terminate()
                    killed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
                
        status_msg = f"Mode transition hook initiated! Swapped to {mode_lower.upper()} mode. Closed {killed_count} distracting processes.\n"
        
        if mode_lower == "work":
            if not target:
                return "Error: 'work' mode requires a specific target project name."
            projects = config["work"].get("projects", {})
            
            matched_project_key = next((k for k in projects.keys() if k.lower() == target.lower()), None)
            if not matched_project_key:
                return f"Error: Project '{target}' not found in workspaces.json. Options: {list(projects.keys())}."
                
            project = projects[matched_project_key]
            dir_path = project.get("directory")
            
            # --- 1. Launch Editors via System PATH ---
            editors = project.get("editor", [])
            if isinstance(editors, str):
                editors = [editors]
                
            editor_bins = {
                "vs code": "code.cmd",
                "intellij": "idea64.exe",
                "inteliji": "idea64.exe",
                "android studio": "studio64.exe",
                "andriod studio": "studio64.exe"
            }

            for editor in editors:
                if isinstance(editor, dict):
                    ed_name = editor.get("name", "")
                    ed_path = editor.get("path", dir_path)
                else:
                    ed_name = editor
                    ed_path = dir_path
                
                win_path = os.path.normpath(ed_path)
                if not os.path.exists(win_path):
                    status_msg += f"-> [WARN] Target directory '{win_path}' does not exist on disk! Skipping {ed_name}.\n"
                    continue
                
                bin_cmd = next((cmd for key, cmd in editor_bins.items() if key.lower() in ed_name.lower()), None)
                exe = _resolve_command(bin_cmd, env_var_name=ed_name) if bin_cmd else None
                
                if exe:
                    subprocess.Popen(
                        [exe, win_path],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                    )
                    status_msg += f"-> Launched {ed_name} for {win_path}.\n"
                else:
                    status_msg += f"-> [WARN] '{bin_cmd}' not found in System PATH. Verify environment variables.\n"

            # --- 2. Launch Background Services (Terminals) ---
            services = project.get("services", [])
            for service in services:
                cmd = service.get("cmd")
                working_dir = service.get("working_dir", dir_path)
                name = service.get("name", "Service")
                win_working_dir = os.path.normpath(working_dir)
                
                if not os.path.exists(win_working_dir):
                    status_msg += f"-> [WARN] Service '{name}' skipped: directory '{win_working_dir}' missing.\n"
                    continue
                
                subprocess.Popen(
                    ["cmd.exe", "/k", f"title {name} && {cmd}"],
                    cwd=win_working_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NEW_CONSOLE
                )
                status_msg += f"-> Spun up runtime: {name} in {win_working_dir}\n"

            # --- 3. Launch Portals in a Dedicated New Chrome Window ---
            urls = project.get("urls", [])
            if urls:
                time.sleep(2)
                chrome_exe = _resolve_command("chrome.exe") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
                if os.path.exists(chrome_exe):
                    subprocess.Popen(
                        [chrome_exe, "--new-window"] + urls,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                    )
                    status_msg += f"-> Opened {len(urls)} portals in a dedicated new Chrome window.\n"
                else:
                    import webbrowser
                    for url in urls:
                        webbrowser.open(url)
                    status_msg += f"-> Opened {len(urls)} portals in default browser.\n"

        elif mode_lower == "gaming":
            profiles = config["gaming"].get("profiles", {})
            if target and target.lower() in profiles:
                prof = profiles[target.lower()]
                subprocess.Popen(
                    [prof["path"]] + prof.get("args", []),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
                status_msg += f"-> Launched gaming profile: {target}.\n"
            elif "steam" in profiles:
                prof = profiles["steam"]
                subprocess.Popen(
                    [prof["path"]] + prof.get("args", []),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
                status_msg += "-> Loaded Steam gaming platform.\n"
                    
        return status_msg
    except Exception as e:
        return f"Failed to execute workspace transition: {e}"

# Run server if executed directly
if __name__ == "__main__":
    # Restore stdout cleanly for the MCP engine runner to execute standard IO transport
    sys.stdout = original_stdout
    mcp.run()