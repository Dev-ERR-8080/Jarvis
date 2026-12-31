# import os
# import sys
# import asyncio
# import json
# import time
# from typing import Any, Callable, List
# from dotenv import load_dotenv

# # Ensure environment variables are loaded securely
# load_dotenv()

# # Add project root to path for standard imports
# PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# if PROJECT_ROOT not in sys.path:
#     sys.path.insert(0, PROJECT_ROOT)

# from google.genai import Client
# from google.genai import types
# from mcp import ClientSession, StdioServerParameters
# from mcp.client.stdio import stdio_client

# # Align environment keys to prevent SDK hijacking
# gemini_key = os.getenv("GEMINI_API_KEY")
# if gemini_key:
#     os.environ["GOOGLE_API_KEY"] = gemini_key

# # Graceful import of RAG memory components
# try:
#     from memory.memory_RAG import store_personal_fact, retrieve_personal_context
#     RAG_AVAILABLE = True
# except ImportError:
#     print("[WARN] memory_RAG module not found. RAG operations will be bypassed.")
#     RAG_AVAILABLE = False

# # Import our compile-safe Redis Session State Manager from the corrected folder path
# try:
#     from memory.session_state_storage import SessionManager
#     session_manager = SessionManager()
#     SESSION_AVAILABLE = True
# except ImportError:
#     print("[WARN] SessionManager module not found in memory/. Chat history tracking will run in-memory.")
#     SESSION_AVAILABLE = False

# # =====================================================================
# # 1. API Key Rotator (Bypasses Free-Tier Rate Limits)
# # =====================================================================
# class GeminiKeyRotator:
#     def __init__(self):
#         # Read the list of keys from environment variables
#         raw_keys = os.getenv("GEMINI_KEYS", "")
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
#         os.environ["GOOGLE_API_KEY"] = active_key
#         return Client(api_key=active_key)

#     def rotate_key(self):
#         """Moves to the next key in the pool (Round-Robin)."""
#         if len(self.keys) <= 1:
#             print("[ROTATOR] Only one key available. Cannot rotate.")
#             return
        
#         self.current_index = (self.current_index + 1) % len(self.keys)
#         print(f"[ROTATOR] Rotating to Key Index {self.current_index}...")

# # Global instance of the Key Rotator
# key_rotator = GeminiKeyRotator()

# def execute_with_rotation(api_callable: Callable, *args, **kwargs) -> Any:
#     """
#     Executes a Gemini API action. Rotates keys if rate limited.
#     """
#     max_retries = len(key_rotator.keys) * 2
    
#     for attempt in range(max_retries):
#         try:
#             client = key_rotator.get_client()
#             return api_callable(client, *args, **kwargs)
#         except Exception as e:
#             error_str = str(e).lower()
#             if "429" in error_str or "exhausted" in error_str or "rate limit" in error_str:
#                 print(f"[WARN] Key index {key_rotator.current_index} rate-limited. Retrying...")
#                 key_rotator.rotate_key()
#                 time.sleep(0.5)
#             else:
#                 raise e
                
#     raise RuntimeError("All available Gemini API keys have been exhausted/rate-limited!")


# # =====================================================================
# # 2. Local MCP Server Parameters (Uses your renamed core/local_mcp_server.py file)
# # =====================================================================
# server_params = StdioServerParameters(
#     command=sys.executable,
#     args=["core/local_mcp_server.py"], 
# )


# # =====================================================================
# # 3. Main Command Lifecycle Bridge
# # =====================================================================
# async def run_assistant_command(user_query: str, session_id: str = "default_local_user") -> str:
#     """
#     Fully-integrated command lifecycle bridging Local MCP tools, 
#     Google Search Grounding, and persistent ChromaDB Memory RAG with 
#     multi-turn Redis-backed chat history.
#     """
#     # --- STEP 1: Fast-Path Implicit Memory Trap ---
#     clean_cmd = user_query.lower().strip()
#     if clean_cmd.startswith("remember that") or clean_cmd.startswith("remember "):
#         if RAG_AVAILABLE:
#             fact = user_query.split("remember ", 1)[1].strip()
#             return store_personal_fact(fact)
#         else:
#             return "Memory RAG module is offline. I couldn't save that fact."

#     # --- STEP 2: Retrieve Local RAG Context ---
#     personal_context = ""
#     if RAG_AVAILABLE:
#         try:
#             personal_context = retrieve_personal_context(user_query)
#         except Exception as e:
#             print(f"[ERROR] Local context retrieval failed: {e}")

#     # --- STEP 3: Load & Build Multi-Turn Chat History from Redis ---
#     chat_history = []
#     if SESSION_AVAILABLE:
#         try:
#             session_state = session_manager.get_session(session_id) or {}
#             chat_history = session_state.get("chat_history", [])
#         except Exception as e:
#             print(f"[ERROR] Session retrieval failed: {e}")

#     # Append current query to active history and limit size to prevent token swell
#     chat_history.append({"role": "user", "text": user_query})
#     chat_history = chat_history[-12:]  # Keep last 6 complete exchanges

#     # Convert our simplified JSON history format into Gemini SDK Content elements
#     gemini_contents = []
#     for msg in chat_history:
#         gemini_contents.append(
#             types.Content(
#                 role=msg["role"],
#                 parts=[types.Part.from_text(text=msg["text"])]
#             )
#         )

#     # --- STEP 4: Spawn & Connect to Local Stdio MCP Server ---
#     try:
#         async with stdio_client(server_params) as (read_stream, write_stream):
#             async with ClientSession(read_stream, write_stream) as session:
#                 await session.initialize()
                
#                 # Fetch local tools registered on your server
#                 mcp_tools_response = await session.list_tools()
#                 mcp_tools = mcp_tools_response.tools
                
#                 # --- STEP 5: Build Local Tool Declarations ---
#                 # 🚨 CRITICAL API SOLVER: We ONLY pass our custom local function declarations.
#                 # We DO NOT combine them with google_search here, which prevents the 400 INVALID_ARGUMENT error!
#                 mcp_declarations = []
#                 for tool in mcp_tools:
#                     mcp_declarations.append(
#                         types.FunctionDeclaration(
#                             name=tool.name,
#                             description=tool.description,
#                             parameters=tool.inputSchema
#                         )
#                     )
                
#                 gemini_local_tools = []
#                 if mcp_declarations:
#                     gemini_local_tools.append({
#                         "function_declarations": mcp_declarations
#                     })
                
#                 # --- STEP 6: Call Phase 1 (Local Tool Check) ---
#                 system_instruction = (
#                     "You are Jarvis 2.0, a highly personalized, intelligent virtual assistant.\n"
#                     "You have access to local tools to trigger laptop utilities, check battery, retrieve "
#                     "performance stats, adjust brightness, send emails, or schedule reminders.\n"
#                     "If the user query does not relate to any of these local actions (e.g., general conversation, "
#                     "news, lookup facts, greeting), do not call any tool and respond conversationally.\n\n"
#                     f"Retrieved User Context Memories:\n{personal_context}\n\n"
#                     "Ground your conversational replies using these memories to feel hyper-personalized.\n"
#                     "Maintain extreme continuity from past turns in the conversation history."
#                 )

#                 def call_gemini(client):
#                     return client.models.generate_content(
#                         model='gemini-2.5-flash',
#                         contents=gemini_contents,
#                         config=types.GenerateContentConfig(
#                             tools=gemini_local_tools if gemini_local_tools else None,
#                             system_instruction=system_instruction,
#                             temperature=0.2
#                         )
#                     )

#                 response = execute_with_rotation(call_gemini)
                
#                 # --- STEP 7: Branching Evaluation ---
#                 if response.candidates[0].content.parts[0].function_call:
#                     # Gemini wants to call a local desktop/laptop tool!
#                     call = response.candidates[0].content.parts[0].function_call
#                     tool_name = call.name
#                     arguments = call.args
                    
#                     print(f"[LLM] Selected Tool Execution: {tool_name} with params {arguments}")
                    
#                     # Run the tool on your laptop securely over standard streams
#                     tool_result = await session.call_tool(tool_name, arguments)
#                     result_text = tool_result.content[0].text
#                     print(f"[LOCAL EXECUTION RESULT]: {result_text}")
                    
#                     # Feed execution output back to Gemini to generate conversational confirmation (no search tools combined)
#                     def call_gemini_final(client):
#                         return client.models.generate_content(
#                             model='gemini-2.5-flash',
#                             contents=[
#                                 types.Content(role="user", parts=[types.Part.from_text(text=user_query)]),
#                                 types.Content(role="model", parts=[response.candidates[0].content.parts[0]]),
#                                 types.Content(role="user", parts=[types.Part.from_text(text=f"Tool execution result: {result_text}")])
#                             ],
#                             config=types.GenerateContentConfig(
#                                 system_instruction=system_instruction
#                             )
#                         )
                    
#                     final_response = execute_with_rotation(call_gemini_final)
#                     response_text = final_response.text
#                 else:
#                     # No local tool was triggered. This is a general knowledge query, news, or conversational chat.
#                     # 🚨 We now trigger Phase 2: Execute safely using ONLY the google_search tool to prevent API conflicts!
#                     print("[LLM] Local tools not required. Redirecting to Google Search Grounding...")
                    
#                     search_instruction = (
#                         "You are Jarvis 2.0, a sophisticated, highly personalized virtual assistant.\n"
#                         "Provide a clean, natural, and concise spoken-friendly response.\n"
#                         "Always use the provided search tool to ground current real-world facts "
#                         "like news, political positions, or dates to prevent hallucinating info.\n\n"
#                         f"Retrieved User Context Memories:\n{personal_context}"
#                     )
                    
#                     def call_gemini_search(client):
#                         return client.models.generate_content(
#                             model='gemini-2.5-flash',
#                             contents=gemini_contents,
#                             config=types.GenerateContentConfig(
#                                 tools=[{"google_search": {}}],  # ONLY Google Search used in this isolated request
#                                 system_instruction=search_instruction,
#                                 temperature=0.3
#                             )
#                         )
                    
#                     search_response = execute_with_rotation(call_gemini_search)
#                     response_text = search_response.text

#                 # Append assistant response to history and save back to state database
#                 chat_history.append({"role": "model", "text": response_text})
#                 if SESSION_AVAILABLE:
#                     try:
#                         session_manager.save_session(session_id, {"chat_history": chat_history})
#                     except Exception as e:
#                         print(f"[ERROR] Session save failed: {e}")
                
#                 return response_text

#     except Exception as e:
#         print(f"[CRITICAL BRIDGE FAILURE] {e}")
#         # Secure conversational fallback: answer query directly using rotating keys with Google Search ONLY
#         def call_gemini_fallback(client):
#             return client.models.generate_content(
#                 model='gemini-2.5-flash',
#                 contents=user_query,
#                 config=types.GenerateContentConfig(
#                     tools=[{"google_search": {}}],
#                     system_instruction=f"Answer conversationally. User Context: {personal_context}"
#                 )
#             )
#         try:
#             fallback_response = execute_with_rotation(call_gemini_fallback)
#             response_text = fallback_response.text
#             chat_history.append({"role": "model", "text": response_text})
#             if SESSION_AVAILABLE:
#                 session_manager.save_session(session_id, {"chat_history": chat_history})
#             return response_text
#         except Exception as fallback_err:
#             return f"I ran into an error communicating with my brain: {fallback_err}"

# # Run a live test query if executed directly
# if __name__ == "__main__":
#     test_query = "who is the current prime minister of india"
#     result = asyncio.run(run_assistant_command(test_query))
#     print(f"\n[JARVIS BACKEND]: {result}")

import os
import sys
import asyncio
import json
import time
from typing import Any, Callable, List
from dotenv import load_dotenv

# Ensure secrets are loaded into environment before any client initializations
load_dotenv()

# Add project root to path for standard imports
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from google.genai import Client
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Align environment keys to prevent SDK hijacking
gemini_key = os.getenv("GEMINI_API_KEY")
if gemini_key:
    os.environ["GOOGLE_API_KEY"] = gemini_key

# Graceful import of RAG memory components
try:
    from memory.memory_RAG import store_personal_fact, retrieve_personal_context
    RAG_AVAILABLE = True
except ImportError:
    print("[WARN] memory_RAG module not found. RAG operations will be bypassed.")
    RAG_AVAILABLE = False

# Import our compile-safe Redis Session State Manager from the corrected folder path
try:
    from memory.session_state_storage import SessionManager
    session_manager = SessionManager()
    SESSION_AVAILABLE = True
except ImportError:
    print("[WARN] SessionManager module not found in memory/. Chat history tracking will run in-memory.")
    SESSION_AVAILABLE = False

# =====================================================================
# 1. API Key Rotator (Bypasses Free-Tier Rate Limits)
# =====================================================================
class GeminiKeyRotator:
    def __init__(self):
        raw_keys = os.getenv("GEMINI_KEYS", "")
        if raw_keys:
            self.keys = [k.strip() for k in raw_keys.split(",") if k.strip()]
        else:
            single_key = os.getenv("GEMINI_API_KEY")
            self.keys = [single_key] if single_key else []
            
        self.current_index = 0
        print(f"[ROTATOR] Initialized with {len(self.keys)} API keys.")

    def get_client(self) -> Client:
        """Returns a GenAI Client initialized with the currently active key."""
        if not self.keys:
            raise ValueError("No Gemini API keys found in your environment!")
        
        active_key = self.keys[self.current_index]
        os.environ["GOOGLE_API_KEY"] = active_key
        return Client(api_key=active_key)

    def rotate_key(self):
        """Moves to the next key in the pool (Round-Robin)."""
        if len(self.keys) <= 1:
            print("[ROTATOR] Only one key available. Cannot rotate.")
            return
        
        self.current_index = (self.current_index + 1) % len(self.keys)
        print(f"[ROTATOR] Rotating to Key Index {self.current_index}...")

# Global instance of the Key Rotator
key_rotator = GeminiKeyRotator()

def execute_with_rotation(api_callable: Callable, *args, **kwargs) -> Any:
    """Executes a Gemini API action. Rotates keys if rate limited."""
    max_retries = len(key_rotator.keys) * 2
    
    for attempt in range(max_retries):
        try:
            client = key_rotator.get_client()
            return api_callable(client, *args, **kwargs)
        except Exception as e:
            error_str = str(e).lower()
            if "429" in error_str or "exhausted" in error_str or "rate limit" in error_str:
                print(f"[WARN] Key index {key_rotator.current_index} rate-limited. Retrying...")
                key_rotator.rotate_key()
                time.sleep(0.5)
            else:
                raise e
                
    raise RuntimeError("All available Gemini API keys have been exhausted/rate-limited!")


# =====================================================================
# 2. Local MCP Server Parameters
# =====================================================================
server_params = StdioServerParameters(
    command=sys.executable,
    args=["core/local_mcp_server.py"],
    cwd=PROJECT_ROOT,
    env=dict(os.environ)
)


# =====================================================================
# 3. Main Command Lifecycle Bridge
# =====================================================================
async def run_assistant_command(user_query: str, session_id: str = "default_local_user") -> str:
    """
    Fully-integrated command lifecycle bridging Local MCP tools, 
    Google Search Grounding, and persistent ChromaDB Memory RAG with 
    multi-turn Redis-backed chat history. Includes structured human-in-the-loop confirmation.
    """
    # --- STEP 1: Fast-Path Implicit Memory Trap ---
    clean_cmd = user_query.lower().strip()
    if clean_cmd.startswith("remember that") or clean_cmd.startswith("remember "):
        if RAG_AVAILABLE:
            fact = user_query.split("remember ", 1)[1].strip()
            return store_personal_fact(fact) or "I have committed that details to memory."
        else:
            return "Memory RAG module is offline. I couldn't save that fact."

    # --- STEP 2: Retrieve Local RAG Context ---
    personal_context = ""
    if RAG_AVAILABLE:
        try:
            personal_context = retrieve_personal_context(user_query)
        except Exception as e:
            print(f"[ERROR] Local context retrieval failed: {e}")

    # --- STEP 3: Load Active Redis Session State ---
    session_state = {}
    chat_history = []
    if SESSION_AVAILABLE:
        try:
            session_state = session_manager.get_session(session_id) or {}
            chat_history = session_state.get("chat_history", [])
        except Exception as e:
            print(f"[ERROR] Session retrieval failed: {e}")

    # --- 🚨 STEP 4: Redis Conversational Confirmation Gate 🚨 ---
    # Check if we are waiting for a user confirmation (HIL)
    pending_action = session_state.get("pending_confirmation")
    if pending_action:
        # Prompt Gemini to evaluate if user's input is affirmative (e.g. 'yes', 'do it', 'sure', 'proceed')
        prompt_eval = (
            "Evaluate if the user's input is a clear confirmation to proceed with the action. "
            "Reply strictly with a raw JSON object containing:\n"
            "{\n"
            '  "confirmed": true | false\n'
            "}\n\n"
            f"User Input: '{user_query}'"
        )
        
        def call_gemini_eval(client):
            return client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt_eval,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1)
            )
            
        try:
            eval_res = execute_with_rotation(call_gemini_eval)
            is_confirmed = json.loads(eval_res.text).get("confirmed", False)
        except Exception:
            # Safe local keyword fallback on connection limits
            is_confirmed = any(word in clean_cmd for word in ["yes", "do it", "sure", "proceed", "yep", "ok"])

        if is_confirmed:
            # Retrieve saved arguments and execute the tool safely!
            tool_name = pending_action["tool_name"]
            arguments = pending_action["arguments"]
            
            # Clear pending action from session first to prevent loop locks
            session_state.pop("pending_confirmation", None)
            if SESSION_AVAILABLE:
                session_manager.save_session(session_id, session_state)
                
            print(f"[CONFIRMED EXECUTION]: Executing pending action '{tool_name}' with args '{arguments}'")
            
            # Execute tool over standard stdio streams
            try:
                async with stdio_client(server_params) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        tool_result = await session.call_tool(tool_name, arguments)
                        result_text = tool_result.content[0].text
                        
                        # Generate confirmation reply
                        def call_gemini_final_ok(client):
                            return client.models.generate_content(
                                model='gemini-2.5-flash',
                                contents=f"Confirm to user that action '{tool_name}' was completed with result: {result_text}",
                                config=types.GenerateContentConfig(system_instruction="Provide a clean, spoken-friendly confirmation.")
                            )
                        response_ok = execute_with_rotation(call_gemini_final_ok)
                        return response_ok.text or "Action executed successfully."
            except Exception as e:
                return f"Failed to execute local action: {e}"
        else:
            # Action cancelled. Clear Redis state.
            session_state.pop("pending_confirmation", None)
            if SESSION_AVAILABLE:
                session_manager.save_session(session_id, session_state)
            return "No problem! I have cancelled the pending action."

    # Append current query to active history and limit size to prevent token swell
    chat_history.append({"role": "user", "text": user_query})
    chat_history = chat_history[-12:]  # Keep last 6 complete exchanges

    # Convert simplified JSON history format into Gemini SDK Content elements
    gemini_contents = []
    for msg in chat_history:
        gemini_contents.append(
            types.Content(
                role=msg["role"],
                parts=[types.Part.from_text(text=msg["text"])]
            )
        )

    # --- STEP 5: Spawn & Connect to Local Stdio MCP Server ---
    try:
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                
                # Fetch local tools registered on your server
                mcp_tools_response = await session.list_tools()
                mcp_tools = mcp_tools_response.tools
                
                # --- STEP 6: Build Local Tool Declarations ---
                mcp_declarations = []
                for tool in mcp_tools:
                    mcp_declarations.append(
                        types.FunctionDeclaration(
                            name=tool.name,
                            description=tool.description,
                            parameters=tool.inputSchema
                        )
                    )
                
                gemini_local_tools = []
                if mcp_declarations:
                    gemini_local_tools.append({
                        "function_declarations": mcp_declarations
                    })
                
                # --- STEP 7: Call Phase 1 (Local Tool Check) ---
                system_instruction = (
                    "You are Jarvis 2.0, a highly personalized, intelligent virtual assistant.\n"
                    "You have access to local tools to trigger laptop utilities, check battery, retrieve "
                    "performance stats, adjust brightness, send emails, or schedule reminders.\n"
                    "If the user query does not relate to any of these local actions (e.g., general conversation, "
                    "news, lookup facts, greeting), do not call any tool and respond conversationally.\n\n"
                    f"Retrieved User Context Memories:\n{personal_context}\n\n"
                    "Ground your conversational replies using these memories to feel hyper-personalized.\n"
                    "Maintain extreme continuity from past turns in the conversation history."
                )

                def call_gemini(client):
                    return client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=gemini_contents,
                        config=types.GenerateContentConfig(
                            tools=gemini_local_tools if gemini_local_tools else None,
                            system_instruction=system_instruction,
                            temperature=0.2
                        )
                    )

                response = execute_with_rotation(call_gemini)
                
                # --- STEP 8: Branching & Confirmation Checking ---
                if response.candidates[0].content.parts[0].function_call:
                    call = response.candidates[0].content.parts[0].function_call
                    tool_name = call.name
                    arguments = call.args
                    
                    # 🚨 1. Identify Sensitive Actions requiring HIL Confirmation
                    sensitive_tools = ["execute_system_state_action", "execute_workspace_transition"]
                    
                    if tool_name in sensitive_tools:
                        print(f"[GUARD] Intercepted sensitive action '{tool_name}'! Requesting confirmation...")
                        
                        # Save the pending payload in Redis
                        session_state["pending_confirmation"] = {
                            "tool_name": tool_name,
                            "arguments": arguments
                        }
                        if SESSION_AVAILABLE:
                            session_manager.save_session(session_id, session_state)
                            
                        # Generate conversational question asking for authorization
                        if tool_name == "execute_system_state_action":
                            action_name = arguments.get("action", "state change")
                            return f"Are you sure you want me to trigger a system {action_name.upper()}? Please say 'yes' or 'proceed' to confirm."
                        elif tool_name == "execute_workspace_transition":
                            mode_name = arguments.get("mode", "workspace change")
                            target_name = arguments.get("target", "")
                            target_suffix = f" for '{target_name}'" if target_name else ""
                            return f"Are you sure you want to switch to {mode_name.upper()} mode{target_suffix}? This will close conflicting apps."
                    
                    # 🚨 2. Execute non-sensitive tools immediately
                    print(f"[LLM] Selected Tool Execution: {tool_name} with params {arguments}")
                    tool_result = await session.call_tool(tool_name, arguments)
                    result_text = tool_result.content[0].text
                    print(f"[LOCAL EXECUTION RESULT]: {result_text}")
                    
                    # Feed execution output back to Gemini
                    def call_gemini_final(client):
                        return client.models.generate_content(
                            model='gemini-2.5-flash',
                            contents=[
                                types.Content(role="user", parts=[types.Part.from_text(text=user_query)]),
                                types.Content(role="model", parts=[response.candidates[0].content.parts[0]]),
                                types.Content(role="user", parts=[types.Part.from_text(text=f"Tool execution result: {result_text}")])
                            ],
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction
                            )
                        )
                    
                    final_response = execute_with_rotation(call_gemini_final)
                    response_text = final_response.text or "I have completed that local task successfully."
                else:
                    # Direct conversational or grounded search response (no local execution needed)
                    print("[LLM] Local tools not required. Redirecting to Google Search Grounding...")
                    
                    search_instruction = (
                        "You are Jarvis 2.0, a sophisticated, highly personalized virtual assistant.\n"
                        "Provide a clean, natural, and concise spoken-friendly response.\n"
                        "Always use the provided search tool to ground current real-world facts "
                        "like news, political positions, or dates to prevent hallucinating info.\n\n"
                        f"Retrieved User Context Memories:\n{personal_context}"
                    )
                    
                    def call_gemini_search(client):
                        return client.models.generate_content(
                            model='gemini-2.5-flash',
                            contents=gemini_contents,
                            config=types.GenerateContentConfig(
                                tools=[{"google_search": {}}],
                                system_instruction=search_instruction,
                                temperature=0.3
                            )
                        )
                    
                    search_response = execute_with_rotation(call_gemini_search)
                    response_text = search_response.text or "I searched the web but could not extract a conversational response."

                # Append assistant response to history and save back to state database
                chat_history.append({"role": "model", "text": response_text})
                if SESSION_AVAILABLE:
                    try:
                        session_manager.save_session(session_id, {"chat_history": chat_history})
                    except Exception as e:
                        print(f"[ERROR] Session save failed: {e}")
                
                return response_text

    except Exception as e:
        print(f"[CRITICAL BRIDGE FAILURE] {e}")
        # Secure conversational fallback: answer query directly using rotating keys with Google Search ONLY
        def call_gemini_fallback(client):
            return client.models.generate_content(
                model='gemini-2.5-flash',
                contents=user_query,
                config=types.GenerateContentConfig(
                    tools=[{"google_search": {}}],
                    system_instruction=f"Answer conversationally. User Context: {personal_context}"
                )
            )
        try:
            fallback_response = execute_with_rotation(call_gemini_fallback)
            response_text = fallback_response.text or "I encountered a communication issue, but my general channel remains functional."
            chat_history.append({"role": "model", "text": response_text})
            if SESSION_AVAILABLE:
                session_manager.save_session(session_id, {"chat_history": chat_history})
            return response_text
        except Exception as fallback_err:
            return f"I ran into an error communicating with my brain: {fallback_err}"

# Run a live test query if executed directly
if __name__ == "__main__":
    test_query = "who is the current prime minister of india"
    result = asyncio.run(run_assistant_command(test_query))
    print(f"\n[JARVIS BACKEND]: {result}")