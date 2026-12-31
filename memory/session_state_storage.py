import os
import json

# Try to import redis, fall back gracefully if not installed/running locally
try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

class SessionManager:
    """
    Manages conversational slot state using Redis for distributed scaling (cloud goal)
    with a robust in-memory dictionary fallback for immediate local testing.
    """
    def __init__(self):
        self.local_store = {}
        self.redis_client = None
        
        if REDIS_AVAILABLE:
            try:
                # Attempt to connect to local Redis instance (default port 6379)
                self.redis_client = redis.Redis(host='localhost', port=6379, db=0, socket_timeout=2)
                self.redis_client.ping()  # Verify connection is live
                print("[SESSION] Connected to Redis successfully.")
            except Exception:
                print("[SESSION] Redis offline. Falling back to local in-memory storage.")
                self.redis_client = None

    def get_session(self, session_id: str) -> dict:
        """Retrieves active slot-filling state for a unique user session."""
        if self.redis_client:
            try:
                data = self.redis_client.get(f"session:{session_id}")
                return json.loads(data) if data else {}
            except Exception:
                pass
        return self.local_store.get(session_id, {})

    def save_session(self, session_id: str, state_data: dict, expiry_seconds: int = 600):
        """Saves current state data (intent, collected slots) with a 10-minute timeout."""
        if self.redis_client:
            try:
                self.redis_client.setex(
                    f"session:{session_id}",
                    expiry_seconds,
                    json.dumps(state_data)
                )
                return
            except Exception:
                pass
        self.local_store[session_id] = state_data

    def clear_session(self, session_id: str):
        """Clears state when a transaction or slot-filling process completes."""
        if self.redis_client:
            try:
                self.redis_client.delete(f"session:{session_id}")
                return
            except Exception:
                pass
        self.local_store.pop(session_id, None)

def check_missing_slots(intent: str, parameters: dict) -> list[str]:
    """
    Compares the incoming extracted parameters against the critical fields
    required by commands.py to execute successfully.
    """
    # Define required parameters for sensitive intents
    required_slots = {
        "SET_REMINDER": ["task", "time"],
        "SEND_EMAIL": ["to_emails", "subject", "body"],
        "TYPE_TEXT": ["text", "target"],
        "CLICK_BUTTON": ["button_name", "target"]
    }
    
    needed = required_slots.get(intent, [])
    missing = [slot for slot in needed if not parameters.get(slot)]
    return missing

def get_slot_prompt_question(missing_slot: str) -> str:
    """Returns a natural query to ask the user for missing data."""
    prompts = {
        "task": "What should I remind you about?",
        "time": "When would you like me to set this reminder for?",
        "to_emails": "Who are the recipients for this email?",
        "subject": "What should the subject of the email be?",
        "body": "What message would you like to write in the email body?",
        "text": "What text would you like me to type?",
        "target": "Where on the screen should I perform this action?",
        "button_name": "What is the name of the button you'd like me to click?"
    }
    return prompts.get(missing_slot, f"Please provide the {missing_slot} parameter to proceed.")