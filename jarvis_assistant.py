# import os
# import sys
# import time
# import shutil
# from fastapi import FastAPI, UploadFile, File, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel

# # Initialize persistent, high-performance RAG and Session tracking systems
# from core.intent_router import route_intent, answer_general_query
# from memory.session_state_storage import SessionManager, check_missing_slots, get_slot_prompt_question
# from memory.memory_RAG import store_personal_fact, retrieve_personal_context
# from core import commands
# from utils import voice_output, voice_input

# app = FastAPI(title="Jarvis 2.0 Engine")
# session_manager = SessionManager()  

# # Enable CORS for communication with React/Tauri/Vercel frontends
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# TEMP_DIR = "temp_audio"
# os.makedirs(TEMP_DIR, exist_ok=True)

# # --- Schemas ---
# class TextCommandRequest(BaseModel):
#     command: str
#     session_id: str = "default_local_user"  # Tracks distinct sessions (desktop vs. mobile)

# class AssistantResponse(BaseModel):
#     command_detected: str
#     intent: str
#     response_text: str
#     latency_breakdown: dict

# def process_command_lifecycle(command: str, session_id: str) -> tuple[str, str, float]:
#     """
#     Coordinating core loop processing:
#     1. Checks session state for active slot-filling loops.
#     2. Route intents through Gemini.
#     3. Handles personal memory (RAG) lookups.
#     4. Executes system actions or prompting loops.
#     """
#     start_time = time.time()
    
#     # Check if this query is a command to store memory
#     # Matches patterns like: "Jarvis, remember that my manager is Suresh"
#     clean_cmd = command.lower().strip()
#     if clean_cmd.startswith("remember that") or clean_cmd.startswith("remember "):
#         fact = command.split("remember ", 1)[1].strip()
#         response_text = store_personal_fact(fact)
#         return "STORE_MEMORY", response_text, time.time() - start_time

#     # Retrieve existing slot-filling session context from state database
#     session_state = session_manager.get_session(session_id)
    
#     if session_state and session_state.get("pending_slots"):
#         # We are currently in a slot-filling loop! The user's input is the answer to our previous question.
#         active_intent = session_state["intent"]
#         collected_params = session_state["collected_parameters"]
#         current_slot = session_state["pending_slots"].pop(0)
        
#         # Fill the slot with the user's input
#         # If the parameter expects a list (like to_emails), clean and convert it
#         if current_slot == "to_emails":
#             collected_params[current_slot] = [email.strip() for email in command.split(",")]
#         else:
#             collected_params[current_slot] = command
            
#         print(f"[STATE MACHINE] Filled slot '{current_slot}' with values: {command}")
#     else:
#         # Route fresh commands through the Gemini intent router
#         routing_result = route_intent(command)
#         active_intent = routing_result.get("intent", "CONVERSATIONAL_CHAT")
#         collected_params = routing_result.get("extracted_parameters", {})

#     # Check if there are critical missing parameters (slots) to execute this intent
#     missing = check_missing_slots(active_intent, collected_params)
    
#     if missing:
#         # Save the current state in Redis to resume on the next turn
#         new_state = {
#             "intent": active_intent,
#             "collected_parameters": collected_params,
#             "pending_slots": missing
#         }
#         session_manager.save_session(session_id, new_state)
        
#         # Ask the user for the next missing slot
#         next_slot = missing[0]
#         response_text = get_slot_prompt_question(next_slot)
#         return active_intent, response_text, time.time() - start_time

#     # Once slots are filled, clear any active sessions and execute!
#     session_manager.clear_session(session_id)
    
#     if active_intent == "CONVERSATIONAL_CHAT":
#         # Search ChromaDB vector index for similar background facts
#         personal_context = retrieve_personal_context(command)
        
#         # Synthesize grounded query including RAG memories to avoid hallucination
#         grounded_query = f"User Query: {command}\n\nRetrieved Personal Knowledge Context:\n{personal_context}"
#         response_text = answer_general_query(grounded_query)
#     else:
#         # Pass the fully populated parameters dictionary to your command executor
#         payload = {
#             "intent": active_intent,
#             "extracted_parameters": collected_params
#         }
#         response_text = commands.handle_command_intent(payload)
        
#     return active_intent, response_text, time.time() - start_time

# @app.post("/assistant/text", response_model=AssistantResponse)
# def handle_text_command(payload: TextCommandRequest):
#     """Handles text entries arriving from web or mobile layouts."""
#     total_start = time.time()
#     command = payload.command.strip()
    
#     if not command:
#         raise HTTPException(status_code=400, detail="Command cannot be empty.")
        
#     intent, response_text, exec_latency = process_command_lifecycle(command, payload.session_id)
    
#     # Run text-to-speech engine to output audio locally
#     voice_start = time.time()
#     voice_output.say(response_text)
#     voice_latency = time.time() - voice_start
    
#     return AssistantResponse(
#         command_detected=command,
#         intent=intent,
#         response_text=response_text,
#         latency_breakdown={
#             "brain_processing": f"{exec_latency:.3f}s",
#             "voice_synthesis": f"{voice_latency:.3f}s",
#             "total_latency": f"{time.time() - total_start:.3f}s"
#         }
#     )

# @app.post("/assistant/audio", response_model=AssistantResponse)
# async def handle_audio_command(file: UploadFile = File(...)):
#     """Handles audio chunks sent directly from local client/hotword listener."""
#     total_start = time.time()
    
#     # Save audio stream locally
#     temp_file_path = os.path.join(TEMP_DIR, f"incoming_{int(time.time())}.wav")
#     try:
#         with open(temp_file_path, "wb") as buffer:
#             shutil.copyfileobj(file.file, buffer)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Failed to write audio stream: {str(e)}")
        
#     # Transcription Step
#     transcribe_start = time.time()
#     try:
#         command = voice_input.transcribe_file(temp_file_path)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
#     finally:
#         if os.path.exists(temp_file_path):
#             os.remove(temp_file_path)
            
#     transcribe_latency = time.time() - transcribe_start

#     if not command:
#         return AssistantResponse(
#             command_detected="",
#             intent="NONE",
#             response_text="I couldn't hear or parse what you said. Please try again.",
#             latency_breakdown={"transcription": f"{transcribe_latency:.3f}s"}
#         )
        
#     command = command.lower().strip()
#     if command.startswith("jarvis"):
#         command = command.replace("jarvis", "", 1).lstrip(" ,.")

#     # Process structured intent parsing and action execution
#     intent, response_text, exec_latency = process_command_lifecycle(command, "default_local_user")
    
#     voice_start = time.time()
#     voice_output.say(response_text)
#     voice_latency = time.time() - voice_start
    
#     return AssistantResponse(
#         command_detected=command,
#         intent=intent,
#         response_text=response_text,
#         latency_breakdown={
#             "transcription": f"{transcribe_latency:.3f}s",
#             "brain_processing": f"{exec_latency:.3f}s",
#             "voice_synthesis": f"{voice_latency:.3f}s",
#             "total_latency": f"{time.time() - total_start:.3f}s"
#         }
#     )

# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(app, host="127.0.0.1", port=4000)

# This script runs the Python backend, exposing system actions and AI models
# via a lightweight REST API connected directly to our Local MCP Server.


# This script runs the Python backend, exposing system actions and AI models
# via a lightweight REST API connected directly to our Local MCP Server.

import os
import sys
import time
import shutil
import asyncio
import uvicorn
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()  # Load environment variables from .env file

# Ensure root paths are clear
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Import our new high-intelligence conversational MCP bridge client
from core.mcp_client_bridge import run_assistant_command
from utils import voice_output, voice_input

# Configuration (FastAPI routes everything on port 8000 to match hotword client)
PORT = 4000 
app = FastAPI(
    title="Jarvis 2.0 Persistent Core",
    description="High-performance, persistent API service powered by Model Context Protocol."
)

# Enable CORS for communication with React/Tauri/Vercel frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMP_DIR = "temp_audio"
os.makedirs(TEMP_DIR, exist_ok=True)

# --- Schemas for Request/Response ---

class TextCommandRequest(BaseModel):
    """Schema for incoming command from the frontend."""
    command: str
    session_id: str = "default_local_user"

class AssistantResponse(BaseModel):
    """
    Schema for response back to the frontend.
    🚨 COMPATIBILITY FIX: Includes both the new (command_detected, response_text)
    and the legacy (command, response) keys so hotword_server.py can parse it smoothly!
    """
    command_detected: str
    intent: str
    response_text: str
    command: str = ""
    response: str = ""
    latency_breakdown: dict

# --- API Endpoints ---

@app.get("/status")
def get_status():
    """Endpoint to check if the API is alive."""
    return {"status": "active", "message": "Jarvis 2.0 persistent server is online."}

@app.post("/assistant/text", response_model=AssistantResponse)
async def handle_text_command(payload: TextCommandRequest):
    """
    Receives a natural language text command and processes it
    through our unified MCP Client Bridge.
    """
    total_start = time.time()
    command = payload.command.strip()
    
    if not command:
        raise HTTPException(status_code=400, detail="Command cannot be empty.")
    
    print(f"\n[API] Received text command: '{command}'")
    
    # Process structured intent parsing and action execution via MCP
    exec_start = time.time()
    try:
        response_text = await run_assistant_command(command, payload.session_id)
    except Exception as e:
        print(f"[ERROR] MCP Bridge Failure: {e}")
        response_text = f"Failed to execute action due to backend crash: {type(e).__name__}"
    exec_latency = time.time() - exec_start

    # Trigger local voice output (for text-typing client queries)
    voice_start = time.time()
    voice_output.say(response_text)
    voice_latency = time.time() - voice_start
    
    total_latency = time.time() - total_start
    
    return AssistantResponse(
        command_detected=command,
        command=command,
        intent="MCP_ROUTED",
        response_text=response_text,
        response=response_text,
        latency_breakdown={
            "brain_processing": f"{exec_latency:.3f}s",
            "voice_synthesis": f"{voice_latency:.3f}s",
            "total_latency": f"{total_latency:.3f}s"
        }
    )

@app.post("/assistant/audio", response_model=AssistantResponse)
async def handle_audio_command(file: UploadFile = File(...)):
    """
    Accepts pre-buffered audio files sent directly from the local hotword client listener,
    transcribes them, and passes them to our unified MCP Client Bridge.
    """
    total_start = time.time()
    
    # Save audio stream locally
    temp_file_path = os.path.join(TEMP_DIR, f"incoming_{int(time.time())}.wav")
    try:
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write audio stream: {str(e)}")
        
    # Transcription Step
    transcribe_start = time.time()
    try:
        command = voice_input.transcribe_file(temp_file_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            
    transcribe_latency = time.time() - transcribe_start

    if not command:
        return AssistantResponse(
            command_detected="",
            command="",
            intent="NONE",
            response_text="I couldn't hear or parse what you said. Please try again.",
            response="I couldn't hear or parse what you said. Please try again.",
            latency_breakdown={"transcription": f"{transcribe_latency:.3f}s"}
        )
        
    command = command.lower().strip()
    if command.startswith("jarvis"):
        command = command.replace("jarvis", "", 1).lstrip(" ,.")

    print(f"\n[API] Transcribed audio command: '{command}'")

    # Process structured intent parsing and action execution via MCP
    exec_start = time.time()
    try:
        response_text = await run_assistant_command(command, "default_local_user")
    except Exception as e:
        print(f"[ERROR] MCP Bridge Failure: {e}")
        response_text = f"Failed to execute action due to backend crash: {type(e).__name__}"
    exec_latency = time.time() - exec_start
    
    # 🚨 CRITICAL VOICE ORCHESTRATION FIX: We DO NOT trigger voice_output.say() 
    # locally on the API server for incoming microphone queries. 
    # Since hotword_server.py receives the response JSON payload, it handles SAPI.say_and_wait()
    # locally inside its main loop. Eliminating duplicate triggers prevents the concurrent COM crash!
    total_latency = time.time() - total_start
    
    return AssistantResponse(
        command_detected=command,
        command=command,
        intent="MCP_ROUTED",
        response_text=response_text,
        response=response_text,
        latency_breakdown={
            "transcription": f"{transcribe_latency:.3f}s",
            "brain_processing": f"{exec_latency:.3f}s",
            "total_latency": f"{total_latency:.3f}s"
        }
    )

if __name__ == "__main__":
    print(f"Starting Jarvis Persistent Core API on http://127.0.0.1:{PORT}")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="info")