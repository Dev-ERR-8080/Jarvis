# # import os
# # import json
# # from google.genai import Client
# # from google.genai import types
# # from pydantic import BaseModel, Field

# # # Ensure you have installed the new official SDK: pip install google-genai
# # # Required env variable: GEMINI_API_KEY

# # class RoutingSchema(BaseModel):
# #     intent: str = Field(
# #         ..., 
# #         description=(
# #             "The categorised system action. Must be exactly one of: "
# #             "'GET_TIME', 'GET_DATE', 'OPEN_APP', 'WEB_SEARCH', 'PLAY_YOUTUBE', "
# #             "'GET_WEATHER', 'TAKE_SCREENSHOT', 'SET_BRIGHTNESS', 'TOGGLE_AIRPLANE_MODE', "
# #             "'SYSTEM_STATS', 'GET_BATTERY', 'SET_REMINDER', 'LIST_REMINDERS', "
# #             "'SYSTEM_ACTION', 'WIKIPEDIA_SEARCH', 'PROCESS_EMAIL_EVENTS', "
# #             "'PLACEMENT_AUTOMATION', 'SEND_EMAIL', 'MINIMIZE_WINDOW', 'CLOSE_WINDOW', "
# #             "'TYPE_TEXT', 'CLICK_BUTTON', 'EXIT', 'CONVERSATIONAL_CHAT'."
# #         )
# #     )
# #     extracted_parameters: dict = Field(
# #         default_factory=dict,
# #         description=(
# #             "Key-value pairs extracted from the user's request matching the target system actions:\n"
# #             "- 'OPEN_APP': {'app_name': str}\n"
# #             "- 'WEB_SEARCH': {'query': str}\n"
# #             "- 'PLAY_YOUTUBE': {'query': str}\n"
# #             "- 'GET_WEATHER': {'location': str} (optioaal)\n"
# #             "- 'SET_BRIGHTNESS': {'level': int} (brightness percentage 0-100)\n"
# #             "- 'SYSTEM_ACTION': {'action': str} (must be one of: 'shutdown', 'restart', 'log off', 'lock', 'sleep')\n"
# #             "- 'WIKIPEDIA_SEARCH': {'query': str} (e.g., query to look up on wiki)\n"
# #             "- 'SET_REMINDER': {'task': str, 'time': str} (e.g., {'task': 'drink water', 'time': '10 minutes'})\n"
# #             "- 'SEND_EMAIL': {'to_emails': list[str], 'subject': str, 'body': str} (extract recipient email list, subject, and email body contents)\n"
# #             "- 'MINIMIZE_WINDOW': {'window_name': str}\n"
# #             "- 'CLOSE_WINDOW': {'window_name': str}\n"
# #             "- 'TYPE_TEXT': {'text': str, 'target': str} (e.g., type {text} in {target})\n"
# #             "- 'CLICK_BUTTON': {'button_name': str, 'target': str} (e.g., click {button_name} in {target})"
# #         )
# #     )
# #     confidence: float = Field(..., description="Value between 0.0 and 1.0 representing classification confidence.")

# # def route_intent(command: str) -> dict:
# #     """
# #     Leverages Gemini's Structured JSON outputs to categorize system routing 
# #     and parameters. This completely replaces fragile regex or hardcoded string matching,
# #     aligning directly with all commands found in core/commands.py.
# #     """
# #     api_key = os.getenv("GEMINI_API_KEY")
# #     if not api_key:
# #         print("[WARN] GEMINI_API_KEY missing. Falling back to default conversational routing.")
# #         return {"intent": "CONVERSATIONAL_CHAT", "extracted_parameters": {"raw_command": command}, "confidence": 1.0}

# #     try:
# #         # Initialize Google Gen AI client
# #         client = Client(api_key=api_key)
        
# #         system_instruction = (
# #             "You are the central nervous system router for 'Jarvis 2.0'. "
# #             "Your single job is to analyze incoming voice/text requests and categorize them into the structured schema. "
# #             "Examine the query carefully to extract structured parameters like application names, search terms, "
# #             "reminders (tasks & durations), actions, locations, text-typing destinations, button targets, "
# #             "and email payloads (recipient list, subject, body). "
# #             "If the request is a general question, chat, or doesn't match any system tool intents, "
# #             "route it as 'CONVERSATIONAL_CHAT'. "
# #             "Be precise with parameters. Match exactly against the specified valid intents."
# #         )

# #         response = client.models.generate_content(
# #             model='gemini-2.5-flash', # Ultra-low latency model perfect for routing
# #             contents=f"Route this user query: '{command}'",
# #             config=types.GenerateContentConfig(
# #                 system_instruction=system_instruction,
# #                 response_mime_type="application/json",
# #                 response_schema=RoutingSchema,
# #                 temperature=0.1 # Low temperature ensures strict structured behavior
# #             )
# #         )
        
# #         # Parse output safely conforming to our Schema
# #         structured_data = json.loads(response.text)
# #         return structured_data

# #     except Exception as e:
# #         print(f"[ERROR] Intent routing error: {e}")
# #         # Graceful fallback: Treat as open conversation rather than crashing
# #         return {
# #             "intent": "CONVERSATIONAL_CHAT",
# #             "extracted_parameters": {"raw_command": command, "error": str(e)},
# #             "confidence": 0.5
# #         }

# # def answer_general_query(query: str) -> str:
# #     """
# #     Resolves general knowledge and conversational queries that do not map to local tools.
# #     Uses Google Search Grounding to guarantee up-to-date facts and prevent hallucination.
# #     """
# #     api_key = os.getenv("GEMINI_API_KEY")
# #     if not api_key:
# #         return "I'm sorry, my API key is missing, so I cannot lookup information right now."

# #     try:
# #         client = Client(api_key=api_key)
        
# #         # We enable Google Search grounding tool to pull down live data
# #         response = client.models.generate_content(
# #             model='gemini-2.5-flash',
# #             contents=query,
# #             config=types.GenerateContentConfig(
# #                 tools=[{"google_search": {}}],
# #                 system_instruction=(
# #                     "You are Jarvis 2.0, a sophisticated, highly personalized virtual assistant. "
# #                     "Provide a clean, natural, and concise spoken-friendly response. "
# #                     "Always use the provided search tool to ground current real-world facts "
# #                     "like news, political positions, or dates to prevent hallucinating outdated info."
# #                 )
# #             )
# #         )
        
# #         return response.text

# #     except Exception as e:
# #         print(f"[ERROR] Grounded search query failed: {e}")
# #         return "I encountered an error trying to search for that information."

# import os
# import json
# from time import time
# from dotenv import load_dotenv
# from google.genai import Client
# from google.genai import types
# from google.genai.errors import APIError

# load_dotenv()  # Load environment variables from .env file

# def route_intent(command: str) -> dict:
#     """
#     Leverages Gemini's JSON Output mode combined with structural prompt engineering
#     to categorize system routing and parameters. This completely bypasses the
#     Pydantic schema limitation (additionalProperties error) on the free Developer API,
#     aligning directly with all commands found in core/commands.py.
#     """
#     api_key = os.getenv("GEMINI_API_KEY")
#     if not api_key:
#         print("[WARN] GEMINI_API_KEY missing. Falling back to default conversational routing.")
#         return {"intent": "CONVERSATIONAL_CHAT", "extracted_parameters": {"raw_command": command}, "confidence": 1.0}

#     try:
#         # Initialize Google Gen AI client
#         client = Client(api_key=api_key)
#         mcp_declarations = []
#         for tool in mcp_tools:
#             mcp_declarations.append(
#                 types.FunctionDeclaration(
#                     name=tool.name,
#                     description=tool.description,
#                     parameters=tool.inputSchema
#                 )
#             )
        
#         gemini_local_tools = []
#         if mcp_declarations:
#             gemini_local_tools.append({
#                 "function_declarations": mcp_declarations
#             })
            
        
#         # We define our target schema directly inside the system instructions
#         system_instruction = (
#             "You are the central nervous system router for 'Jarvis 2.0'. "
#             "Analyze the incoming user request and respond with a clean, raw JSON object following this exact structure:\n\n"
#             "{\n"
#             '  "intent": "GET_TIME" | "GET_DATE" | "OPEN_APP" | "WEB_SEARCH" | "PLAY_YOUTUBE" | '
#             '"GET_WEATHER" | "TAKE_SCREENSHOT" | "SET_BRIGHTNESS" | "TOGGLE_AIRPLANE_MODE" | '
#             '"SYSTEM_STATS" | "GET_BATTERY" | "SET_REMINDER" | "LIST_REMINDERS" | '
#             '"SYSTEM_ACTION" | "WIKIPEDIA_SEARCH" | "PROCESS_EMAIL_EVENTS" | '
#             '"PLACEMENT_AUTOMATION" | "SEND_EMAIL" | "MINIMIZE_WINDOW" | "CLOSE_WINDOW" | '
#             '"TYPE_TEXT" | "CLICK_BUTTON" | "EXIT" | "CONVERSATIONAL_CHAT",\n'
#             '  "extracted_parameters": {\n'
#             '    // Extract these parameters only if they apply to the chosen intent:\n'
#             '    // "OPEN_APP": {"app_name": string}\n'
#             '    // "WEB_SEARCH" or "PLAY_YOUTUBE": {"query": string}\n'
#             '    // "GET_WEATHER": {"location": string} (optional)\n'
#             '    // "SET_BRIGHTNESS": {"level": integer}\n'
#             '    // "SYSTEM_ACTION": {"action": "shutdown" | "restart" | "log off" | "lock" | "sleep"}\n'
#             '    // "WIKIPEDIA_SEARCH": {"query": string}\n'
#             '    // "SET_REMINDER": {"task": string, "time": string}\n'
#             '    // "SEND_EMAIL": {"to_emails": list of strings, "subject": string, "body": string}\n'
#             '    // "MINIMIZE_WINDOW" or "CLOSE_WINDOW": {"window_name": string}\n'
#             '    // "TYPE_TEXT": {"text": string, "target": string}\n'
#             '    // "CLICK_BUTTON": {"button_name": string, "target": string}\n'
#             "  },\n"
#             '  "confidence": float between 0.0 and 1.0\n'
#             "}\n\n"
#             "RULES:\n"
#             "1. If the request is a general question, chat, greeting, or doesn't match any system tool intents "
#             "(e.g., 'what is today's news', 'who is the Indian PM', 'hello', 'hey jarvis'), "
#             "route it as 'CONVERSATIONAL_CHAT' and place the raw input into 'extracted_parameters': {'raw_command': '...'}.\n"
#             "2. Never output markdown codeblocks (like ```json). Return ONLY the raw JSON string.\n"
#             "3. Be extremely precise matching parameters."
#         )

#         # We configure JSON output mode without passing the strict schema object
#         response = client.models.generate_content(
#             model='gemini-2.5-flash',  # Ultra-low latency
#             contents=f"Route this user query: '{command}'",
#             config=types.GenerateContentConfig(
#                 system_instruction=system_instruction,
#                 response_mime_type="application/json",
#                 temperature=0.1  # Highly deterministic
#             )
#         )
        
#         # Clean potential markdown wrapping safely before parsing
#         text = response.text.strip()
#         if text.startswith("```json"):
#             text = text.split("```json", 1)[1]
#         if text.endswith("```"):
#             text = text.rsplit("```", 1)[0]
#         text = text.strip()

#         structured_data = json.loads(text)
#         return structured_data

#     except Exception as e:
#         print(f"[ERROR] Intent routing error: {e}")
#         # Fallback to conversational chat on failure
#         return {
#             "intent": "CONVERSATIONAL_CHAT",
#             "extracted_parameters": {"raw_command": command, "error": str(e)},
#             "confidence": 0.5
#         }

# def answer_general_query(query: str) -> str:
#     """
#     Resolves general knowledge and conversational queries that do not map to local tools.
#     Uses Google Search Grounding to guarantee up-to-date facts and prevent hallucination.
#     """
#     api_key = os.getenv("GEMINI_API_KEY")
#     if not api_key:
#         return "I'm sorry, my API key is missing, so I cannot lookup information right now."

#     try:
#         client = Client(api_key=api_key)
        
#         response = client.models.generate_content(
#             model='gemini-2.5-flash',
#             contents=query,
#             config=types.GenerateContentConfig(
#                 tools=[{"google_search": {}}],
#                 system_instruction=(
#                     "You are Jarvis 2.0, a sophisticated, highly personalized virtual assistant. "
#                     "Provide a clean, natural, and concise spoken-friendly response. "
#                     "Always use the provided search tool to ground current real-world facts "
#                     "like news, political positions, or dates to prevent hallucinating outdated info."
#                 )
#             )
#         )
        
#         return response.text

#     except Exception as e:
#         print(f"[ERROR] Grounded search query failed: {e}")
#         return "I encountered an error trying to search for that information."
    
# class GeminiKeyRotator:
#     def __init__(self):
#         # Read the list of keys from environment variables
#         raw_keys = os.getenv("GEMINI_KEYS", "")
#         # If GEMINI_KEYS isn't set, fallback to the single standard GEMINI_API_KEY
#         if raw_keys:
#             self.keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
#         else:
#             single_key = os.getenv("GEMINI_API_KEY")
#             self.keys = [single_key] if single_key else []
            
#         self.current_index = 0
#         print(f"[ROTATOR] Initialized with {len(self.keys)} API keys.")

#     def get_client(self) -> Client:
#         """Returns a GenAI Client initialized with the currently active key."""
#         if not self.keys:
#             raise ValueError("No Gemini API keys found in your environment!")
        
#         active_key = self.keys[self.current_index]
#         # Align GOOGLE_API_KEY inside the system environment to prevent SDK key hijacking
#         os.environ["GOOGLE_API_KEY"] = active_key
#         return Client(api_key=active_key)

#     def rotate_key(self):
#         """Moves to the next key in the pool (Round-Robin)."""
#         if len(self.keys) <= 1:
#             print("[ROTATOR] Only one key available. Cannot rotate.")
#             return
        
#         self.current_index = (self.current_index + 1) % len(self.keys)
#         print(f"[ROTATOR] Rate limit hit or failure occurred. Rotating to Key Index {self.current_index}...")


# # Instantiate a global instance of our key rotator
# key_rotator = GeminiKeyRotator()

# def execute_with_rotation(api_callable, *args, **kwargs):
#     """
#     Executes a Gemini API function (like generate_content or embed_content).
#     If a rate-limit error is encountered, it rotates the key and retries up to N times.
#     """
#     max_retries = len(key_rotator.keys) * 2 # Allow rotating through the pool twice
    
#     for attempt in range(max_retries):
#         try:
#             # 1. Get client with current active key
#             client = key_rotator.get_client()
            
#             # 2. Execute the API call, passing the client as the first argument
#             return api_callable(client, *args, **kwargs)
            
#         except Exception as e:
#             error_str = str(e).lower()
            
#             # 3. Detect Rate Limits / Resource Exhausted errors
#             # Common rate limit error codes: 429, ResourceExhausted, RESOURCE_EXHAUSTED
#             if "429" in error_str or "exhausted" in error_str or "rate limit" in error_str:
#                 print(f"[WARN] Key index {key_rotator.current_index} rate-limited! Error: {e}")
#                 key_rotator.rotate_key()
#                 # Optional: Add a very short sleep (e.g., 0.5s) before retrying to let connections clear
#                 time.sleep(0.5)
#             else:
#                 # If it's a structural error (like bad prompt syntax), raise it immediately
#                 raise e
                
#     raise RuntimeError("All available Gemini API keys in the pool have been exhausted/rate-limited!")