
# import asyncio
# import threading
# import json
# import struct
# import sys
# import time
# import os
# import wave
# import io
# import audioop
# import re
# from collections import deque

# import httpx
# import websockets
# import pyaudio
# import numpy as np

# # Native Windows chime feedback (Zero latency, runs in background thread)
# def play_activation_chime():
#     """Plays a quick, pleasant 2-tone rising chime (like Siri) upon wakeword detection."""
#     def _chime():
#         try:
#             import winsound
#             # 784 Hz (G5) -> 1046 Hz (C6): Crisp, friendly rising confirmation
#             winsound.Beep(784, 80)
#             winsound.Beep(1046, 110)
#         except Exception:
#             pass
#     threading.Thread(target=_chime, daemon=True).start()

# def play_dismiss_chime():
#     """Plays a subtle soft tone when speech capture finishes and processing starts."""
#     def _chime():
#         try:
#             import winsound
#             # 880 Hz -> 659 Hz: Gentle descending acknowledge
#             winsound.Beep(880, 60)
#             winsound.Beep(659, 80)
#         except Exception:
#             pass
#     threading.Thread(target=_chime, daemon=True).start()

# # Import openWakeWord engine and official model utility
# import openwakeword
# import openwakeword.utils
# from openwakeword.model import Model

# from utils.voice_output import say_and_wait
# from utils.meeting_automation.meeting_detection import SmartMeetingDetector

# meeting_detector = SmartMeetingDetector() 

# PORT = 8765
# FASTAPI_URL = "http://127.0.0.1:4000"  # Matches your uvicorn development port config
# CLIENTS = set()
# ASSISTANT_ACTIVE = False
# AUTO_LISTEN_NEXT = False

# # --- OPTIMIZED CONFIG FOR ROBUST RECORDING ---
# RING_BUFFER_SECONDS = 3
# DEBOUNCE_SECONDS = 2
# SILENCE_THRESHOLD = 100

# # How long of continuous silence ends the recording, ONCE speech has started
# SILENCE_DURATION = 2.0

# # Grace period after wake word, before silence can end recording at all
# PRE_SPEECH_GRACE_SECONDS = 2.0

# # Hard floor so we never return a clip shorter than this, even if speech is detected instantly
# MIN_RECORDING_SECONDS = 1.0

# # Maximum recording time before automatically completing (increased from 10s to 30s)
# MAX_RECORDING_SECONDS = 30.0

# DEBUG_SAVE_WAV = True  # Set False once things are working
# DEBUG_DIR = "debug_audio"


# async def broadcast_state(state: str):
#     if not CLIENTS: 
#         return
#     msg = json.dumps({"event": state})
#     dead = []
#     for ws in list(CLIENTS):
#         try:
#             await ws.send(msg)
#         except Exception:
#             dead.append(ws)
#     for ws in dead:
#         CLIENTS.discard(ws)
#     print(f"[WebSocket] Broadcasted state: {state}")

# async def websocket_handler(ws):
#     CLIENTS.add(ws)
#     await ws.send(json.dumps({"event": "ready"}))
#     try:
#         await ws.wait_closed()
#     finally:
#         CLIENTS.discard(ws)

# # --- In-Memory WAV Compiler ---
# def get_wav_bytes(pcm, rate=16000) -> bytes:
#     """
#     Compiles raw PCM data into a standard WAV format directly inside memory
#     to bypass slow disk reads/writes.
#     """
#     wav_buf = io.BytesIO()
#     with wave.open(wav_buf, "wb") as wf:
#         wf.setnchannels(1)
#         wf.setsampwidth(2)
#         wf.setframerate(rate)
#         wf.writeframes(struct.pack("<" + "h"*len(pcm), *pcm))
#     wav_buf.seek(0)
#     return wav_buf.read()

# def get_rms(pcm):
#     """Calculates root-mean-square (volume level) of the PCM frame."""
#     return audioop.rms(struct.pack("<" + "h"*len(pcm), *pcm), 2)

# def is_silence(pcm):
#     return get_rms(pcm) < SILENCE_THRESHOLD

# def sanitize_speech_text(text: str) -> str:
#     """Extra safety pass to strip markdown or stray symbols before SAPI audio playback."""
#     if not text:
#         return ""
#     # Strip markdown symbols and asterisks
#     text = re.sub(r'[\*\#\_\[\]\`\~]', '', text)
#     # Strip bullet markers at start of lines
#     text = re.sub(r'^\s*[\-•]\s*', '', text, flags=re.MULTILINE)
#     # Collapse excess whitespace
#     return re.sub(r'\s+', ' ', text).strip()

# async def run_assistant_process(prebuffer_snapshot, sample_rate):
#     global ASSISTANT_ACTIVE, AUTO_LISTEN_NEXT
#     ASSISTANT_ACTIVE = True
    
#     total_start_time = time.time()
#     await broadcast_state("processing")

#     duration = len(prebuffer_snapshot) / sample_rate
#     rms_values = []
#     chunk = 512
#     for i in range(0, len(prebuffer_snapshot) - chunk, chunk):
#         rms_values.append(get_rms(prebuffer_snapshot[i:i + chunk]))
#     if rms_values:
#         print(f"[DEBUG] Captured {duration:.2f}s | RMS min/avg/max: "
#               f"{min(rms_values)}/{sum(rms_values)//len(rms_values)}/{max(rms_values)}")

#     # Phase 1: Convert raw audio to WAV bytes entirely in memory
#     wav_start = time.time()
#     wav_bytes = get_wav_bytes(prebuffer_snapshot, rate=sample_rate)
#     wav_duration = time.time() - wav_start
#     print(f"[TIMING] In-memory WAV Compilation: {wav_duration:.3f}s")

#     if DEBUG_SAVE_WAV:
#         os.makedirs(DEBUG_DIR, exist_ok=True)
#         fname = os.path.join(DEBUG_DIR, f"clip_{int(time.time())}.wav")
#         with open(fname, "wb") as f:
#             f.write(wav_bytes)
#         print(f"[DEBUG] Saved captured audio to {fname}")

#     # Phase 2: Send Audio stream directly to persistent FastAPI Server
#     api_start = time.time()
#     try:
#         async with httpx.AsyncClient() as client:
#             files = {'file': ('query.wav', wav_bytes, 'audio/wav')}
#             print(f"[API] Posting audio stream to {FASTAPI_URL}/assistant/audio...")
#             response = await client.post(
#                 f"{FASTAPI_URL}/assistant/audio", 
#                 files=files, 
#                 timeout=30.0
#             )
            
#         api_duration = time.time() - api_start
#         print(f"[TIMING] FastAPI Response latency: {api_duration:.3f}s")
        
#         if response.status_code == 200:
#             data = response.json()
#             print(f"[API] Received response: {data}")
#             command_text = data.get("command_detected", "")
#             response_text = data.get("response_text", "")
            
#             print(f"\n[DEBUG] Transcribed: '{command_text}'")
#             print(f"[DEBUG] Jarvis Brain: '{response_text}'")
            
#             clean_speech = sanitize_speech_text(response_text)
            
#             await broadcast_state("speaking")
#             loop = asyncio.get_running_loop()
#             await loop.run_in_executor(None, say_and_wait, clean_speech or "I didn't catch anything.")
            
#             if response_text.strip().endswith("?"):
#                 AUTO_LISTEN_NEXT = True
#                 print("\n[INFO] Jarvis asked a question. Auto-listening enabled for next turn.")
#         else:
#             print(f"[ERROR] FastAPI Server returned code {response.status_code}: {response.text}")
#             await asyncio.get_running_loop().run_in_executor(
#                 None, say_and_wait, "Sorry, I could not complete the operation."
#             )

#     except httpx.ConnectError:
#         print(f"[ERROR] Could not connect to FastAPI server at {FASTAPI_URL}. Is it running?")
#         await asyncio.get_running_loop().run_in_executor(
#             None, say_and_wait, "Network error. FastAPI server appears offline."
#         )
#     except Exception as e:
#         print(f"[ERROR] Request failed: {e}")
#         await asyncio.get_running_loop().run_in_executor(
#             None, say_and_wait, "An error occurred during communication."
#         )

#     total_latency = time.time() - total_start_time
#     print(f"[TIMING] TOTAL CLIENT-SERVER CYCLE LATENCY: {total_latency:.3f}s\n")
    
#     ASSISTANT_ACTIVE = False
#     await broadcast_state("idle")


# def ensure_openwakeword_models():
#     """
#     Verifies and automatically downloads openWakeWord models (feature extractors 
#     + 'hey_jarvis') if missing from site-packages.
#     """
#     try:
#         models_dir = os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models")
#         target_model = os.path.join(models_dir, "hey_jarvis_v0.1.onnx")
        
#         if not os.path.exists(target_model):
#             print("[WAKEWORD] Initializing one-time download of openWakeWord models...")
#             # Official downloader fetches melspectrogram, embedding models, and target wakewords
#             openwakeword.utils.download_models(model_names=["hey_jarvis"])
#             print("✅ [WAKEWORD] Models downloaded and verified successfully!")
#     except Exception as e:
#         print(f"[WAKEWORD WARNING] Automated download helper encountered: {e}. Attempting fallback load...", file=sys.stderr)


# async def hotword_loop():
#     global AUTO_LISTEN_NEXT
#     ensure_openwakeword_models()

#     print("Initializing openWakeWord engine...")
#     oww_model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
    
#     sample_rate = 16000
#     chunk_size = 1280  # 80ms blocks at 16kHz
    
#     pa = pyaudio.PyAudio()
#     stream = pa.open(
#         rate=sample_rate,
#         channels=1,
#         format=pyaudio.paInt16,
#         input=True,
#         frames_per_buffer=chunk_size
#     )

#     frame_seconds = chunk_size / sample_rate
#     ring_buffer = deque(maxlen=sample_rate * RING_BUFFER_SECONDS)
#     print("Listening for wakeword 'Hey Jarvis' or 'Jarvis' (100% Offline)...")

#     loop = asyncio.get_running_loop()
#     print(f"\r [DEBUG] Auto-listen: {AUTO_LISTEN_NEXT}", end="")

#     try:
#         while True:
#             pcm_data = await loop.run_in_executor(None, stream.read, chunk_size)
#             pcm = struct.unpack_from("h"*chunk_size, pcm_data)
#             ring_buffer.extend(pcm)

#             pcm_array = np.frombuffer(pcm_data, dtype=np.int16)
#             prediction = oww_model.predict(pcm_array)
#             score = prediction.get("hey_jarvis", 0.0)
#             if (score >= 0.5 or AUTO_LISTEN_NEXT) and not ASSISTANT_ACTIVE:
#                 if AUTO_LISTEN_NEXT:
#                     print("\n[INFO] Auto-listening triggered for follow-up response...")
#                     AUTO_LISTEN_NEXT = False
#                     play_activation_chime()
#                 else:
#                     print(f"\nWakeword detected (Confidence: {score:.2f})! Recording command...")
#                     play_activation_chime()
#                 await broadcast_state("listening")

#                 collected = list(ring_buffer)
#                 start = time.time()
#                 elapsed = 0.0
#                 silence_time = 0.0
#                 speech_detected = False
#                 stop_reason = "max_time_reached"

#                 # Record until: (a) speech started AND then silence_time >= SILENCE_DURATION,
#                 # or (b) MAX_RECORDING_SECONDS cap is reached. Silence before any speech, within the
#                 # grace period, does NOT end the recording.
#                 while elapsed < MAX_RECORDING_SECONDS:
#                     pcm_data = await loop.run_in_executor(None, stream.read, chunk_size)
#                     pcm = struct.unpack_from("h"*chunk_size, pcm_data)
#                     collected.extend(pcm)
#                     elapsed = time.time() - start

#                     current_volume = get_rms(pcm)
#                     loud = current_volume >= SILENCE_THRESHOLD

#                     if loud:
#                         speech_detected = True
#                         silence_time = 0.0
#                     else:
#                         silence_time += frame_seconds

#                     status = "ACTIVE" if loud else "silent"
#                     print(f"   -> Mic Vol: {current_volume:<5} [{status}] "
#                           f"elapsed={elapsed:.1f}s speech_detected={speech_detected} "
#                           f"silence={silence_time:.1f}s", end="\r")

#                     # Stop conditions:
#                     # 1. We've heard speech, then enough trailing silence -> done.
#                     if speech_detected and silence_time >= SILENCE_DURATION and elapsed >= MIN_RECORDING_SECONDS:
#                         stop_reason = f"trailing_silence ({silence_time:.1f}s)"
#                         break

#                     # 2. No speech yet, but we're past the grace period and still silent
#                     #    -> user probably didn't say anything, stop early (but not instantly).
#                     if not speech_detected and elapsed >= PRE_SPEECH_GRACE_SECONDS and silence_time >= PRE_SPEECH_GRACE_SECONDS:
#                         stop_reason = "no_speech_detected_in_grace_period"
#                         print(f"\n[INFO] No speech detected within {PRE_SPEECH_GRACE_SECONDS}s grace period, stopping.")
#                         break

#                 print(f"\n[INFO] Recording finished ({stop_reason}). speech_detected={speech_detected}, "
#                       f"duration={elapsed:.2f}s. Processing audio stream...")

#                 if speech_detected:
#                     play_dismiss_chime()

#                 asyncio.create_task(run_assistant_process(collected, sample_rate))
#                 await asyncio.sleep(DEBOUNCE_SECONDS)

#             await asyncio.sleep(0.01)

#     except KeyboardInterrupt:
#         print("Exiting hotword listener...")
#     finally:
#         print("Cleaning up resources...")
#         stream.stop_stream()
#         stream.close()
#         pa.terminate()


# async def start_websocket_server():
#     async with websockets.serve(websocket_handler, "0.0.0.0", PORT):
#         print(f"WebSocket server ready on ws://localhost:{PORT}")
#         await asyncio.Future()

# async def main():
#     await asyncio.gather(start_websocket_server(), hotword_loop())

# if __name__ == "__main__":
#     try:
#         if meeting_detector.connect_to_existing_chrome():
#             print("[INFO] Connected to Chrome. Starting Meeting Watchdog...")
#             t = threading.Thread(target=meeting_detector.start_watch, daemon=True)
#             t.start()
#         else:
#             print("[WARNING] Chrome not found on port 9222. Meeting detection disabled.")
#             say_and_wait("Warning: Chrome debug port is not accessible.")
            
#     except Exception as e:
#         print(f"[ERROR] Critical failure starting meeting detector: {e}")
        
#     asyncio.run(main())

import asyncio
import threading
import json
import struct
import sys
import time
import os
import wave
import io
import audioop
import re
from collections import deque

import httpx
import websockets
import pyaudio
import numpy as np

# Native Windows chime feedback (Zero latency, runs in background thread)
def play_activation_chime():
    """Plays a quick, pleasant 2-tone rising chime (like Siri) upon wakeword detection."""
    def _chime():
        try:
            import winsound
            # 784 Hz (G5) -> 1046 Hz (C6): Crisp, friendly rising confirmation
            winsound.Beep(784, 80)
            winsound.Beep(1046, 110)
        except Exception:
            pass
    threading.Thread(target=_chime, daemon=True).start()

def play_dismiss_chime():
    """Plays a subtle soft tone when speech capture finishes and processing starts."""
    def _chime():
        try:
            import winsound
            # 880 Hz -> 659 Hz: Gentle descending acknowledge
            winsound.Beep(880, 60)
            winsound.Beep(659, 80)
        except Exception:
            pass
    threading.Thread(target=_chime, daemon=True).start()

# Import openWakeWord engine and official model utility
import openwakeword
import openwakeword.utils
from openwakeword.model import Model

from utils.voice_output import say_and_wait
from utils.meeting_automation.meeting_detection import SmartMeetingDetector

meeting_detector = SmartMeetingDetector() 

PORT = 8765
FASTAPI_URL = "http://127.0.0.1:4000"  # Matches your uvicorn development port config
CLIENTS = set()
ASSISTANT_ACTIVE = False
AUTO_LISTEN_NEXT = False

# --- OPTIMIZED CONFIG FOR ROBUST RECORDING ---
RING_BUFFER_SECONDS = 3
DEBOUNCE_SECONDS = 2
SILENCE_THRESHOLD = 100

# How long of continuous silence ends the recording, ONCE speech has started
SILENCE_DURATION = 2.0

# Grace period after wake word, before silence can end recording at all
PRE_SPEECH_GRACE_SECONDS = 2.0

# Hard floor so we never return a clip shorter than this, even if speech is detected instantly
MIN_RECORDING_SECONDS = 1.0

# Maximum recording time before automatically completing (increased from 10s to 30s)
MAX_RECORDING_SECONDS = 30.0

DEBUG_SAVE_WAV = True  # Set False once things are working
DEBUG_DIR = "debug_audio"


async def broadcast_state(state: str):
    if not CLIENTS: 
        return
    msg = json.dumps({"event": state})
    dead = []
    for ws in list(CLIENTS):
        try:
            await ws.send(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        CLIENTS.discard(ws)
    print(f"[WebSocket] Broadcasted state: {state}")

async def websocket_handler(ws):
    CLIENTS.add(ws)
    await ws.send(json.dumps({"event": "ready"}))
    try:
        await ws.wait_closed()
    finally:
        CLIENTS.discard(ws)

# --- In-Memory WAV Compiler ---
def get_wav_bytes(pcm, rate=16000) -> bytes:
    """
    Compiles raw PCM data into a standard WAV format directly inside memory
    to bypass slow disk reads/writes.
    """
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(struct.pack("<" + "h"*len(pcm), *pcm))
    wav_buf.seek(0)
    return wav_buf.read()

def get_rms(pcm):
    """Calculates root-mean-square (volume level) of the PCM frame."""
    return audioop.rms(struct.pack("<" + "h"*len(pcm), *pcm), 2)

def is_silence(pcm):
    return get_rms(pcm) < SILENCE_THRESHOLD

def sanitize_speech_text(text: str) -> str:
    """Extra safety pass to strip markdown or stray symbols before SAPI audio playback."""
    if not text:
        return ""
    # Strip markdown symbols and asterisks
    text = re.sub(r'[\*\#\_\[\]\`\~]', '', text)
    # Strip bullet markers at start of lines
    text = re.sub(r'^\s*[\-•]\s*', '', text, flags=re.MULTILINE)
    # Collapse excess whitespace
    return re.sub(r'\s+', ' ', text).strip()

async def run_assistant_process(prebuffer_snapshot, sample_rate):
    global ASSISTANT_ACTIVE, AUTO_LISTEN_NEXT
    ASSISTANT_ACTIVE = True
    
    total_start_time = time.time()
    await broadcast_state("processing")

    duration = len(prebuffer_snapshot) / sample_rate
    rms_values = []
    chunk = 512
    for i in range(0, len(prebuffer_snapshot) - chunk, chunk):
        rms_values.append(get_rms(prebuffer_snapshot[i:i + chunk]))
    if rms_values:
        print(f"[DEBUG] Captured {duration:.2f}s | RMS min/avg/max: "
              f"{min(rms_values)}/{sum(rms_values)//len(rms_values)}/{max(rms_values)}")

    # Phase 1: Convert raw audio to WAV bytes entirely in memory
    wav_start = time.time()
    wav_bytes = get_wav_bytes(prebuffer_snapshot, rate=sample_rate)
    wav_duration = time.time() - wav_start
    print(f"[TIMING] In-memory WAV Compilation: {wav_duration:.3f}s")

    if DEBUG_SAVE_WAV:
        os.makedirs(DEBUG_DIR, exist_ok=True)
        fname = os.path.join(DEBUG_DIR, f"clip_{int(time.time())}.wav")
        with open(fname, "wb") as f:
            f.write(wav_bytes)
        print(f"[DEBUG] Saved captured audio to {fname}")

    # Phase 2: Send Audio stream directly to persistent FastAPI Server
    api_start = time.time()
    try:
        async with httpx.AsyncClient() as client:
            files = {'file': ('query.wav', wav_bytes, 'audio/wav')}
            print(f"[API] Posting audio stream to {FASTAPI_URL}/assistant/audio...")
            response = await client.post(
                f"{FASTAPI_URL}/assistant/audio", 
                files=files, 
                timeout=30.0
            )
            
        api_duration = time.time() - api_start
        print(f"[TIMING] FastAPI Response latency: {api_duration:.3f}s")
        
        if response.status_code == 200:
            data = response.json()
            print(f"[API] Received response: {data}")
            command_text = data.get("command_detected", "")
            response_text = data.get("response_text", "")
            
            print(f"\n[DEBUG] Transcribed: '{command_text}'")
            print(f"[DEBUG] Jarvis Brain: '{response_text}'")
            
            clean_speech = sanitize_speech_text(response_text)
            
            await broadcast_state("speaking")
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, say_and_wait, clean_speech or "I didn't catch anything.")
            
            if response_text.strip().endswith("?"):
                AUTO_LISTEN_NEXT = True
                print("\n[INFO] Jarvis asked a question. Auto-listening enabled for next turn.")
        else:
            print(f"[ERROR] FastAPI Server returned code {response.status_code}: {response.text}")
            await asyncio.get_running_loop().run_in_executor(
                None, say_and_wait, "Sorry, I could not complete the operation."
            )

    except httpx.ConnectError:
        print(f"[ERROR] Could not connect to FastAPI server at {FASTAPI_URL}. Is it running?")
        await asyncio.get_running_loop().run_in_executor(
            None, say_and_wait, "Network error. FastAPI server appears offline."
        )
    except Exception as e:
        print(f"[ERROR] Request failed: {e}")
        await asyncio.get_running_loop().run_in_executor(
            None, say_and_wait, "An error occurred during communication."
        )

    total_latency = time.time() - total_start_time
    print(f"[TIMING] TOTAL CLIENT-SERVER CYCLE LATENCY: {total_latency:.3f}s\n")
    
    ASSISTANT_ACTIVE = False
    await broadcast_state("idle")


def ensure_openwakeword_models():
    """
    Verifies and automatically downloads openWakeWord models (feature extractors 
    + 'hey_jarvis') if missing from site-packages.
    """
    try:
        models_dir = os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models")
        target_model = os.path.join(models_dir, "hey_jarvis_v0.1.onnx")
        
        if not os.path.exists(target_model):
            print("[WAKEWORD] Initializing one-time download of openWakeWord models...")
            # Official downloader fetches melspectrogram, embedding models, and target wakewords
            openwakeword.utils.download_models(model_names=["hey_jarvis"])
            print("✅ [WAKEWORD] Models downloaded and verified successfully!")
    except Exception as e:
        print(f"[WAKEWORD WARNING] Automated download helper encountered: {e}. Attempting fallback load...", file=sys.stderr)


async def hotword_loop():
    global AUTO_LISTEN_NEXT
    
    # Allow custom wake word from environment, defaulting to 'hey jarvis'
    target_wake_word = os.getenv("WAKE_WORD", "hey jarvis").lower().strip().replace(" ", "_")
    model_file_name = f"{target_wake_word}_v0.1.onnx"
    
    try:
        models_dir = os.path.join(os.path.dirname(openwakeword.__file__), "resources", "models")
        target_path = os.path.join(models_dir, model_file_name)
        
        if not os.path.exists(target_path):
            print(f"[WAKEWORD] Downloading model for '{target_wake_word}'...")
            openwakeword.utils.download_models(model_names=[target_wake_word])
    except Exception as e:
        print(f"[WAKEWORD WARNING] Could not auto-download model for {target_wake_word}: {e}")

    print(f"Initializing openWakeWord engine with trigger: '{target_wake_word}'...")
    oww_model = Model(wakeword_models=[target_wake_word], inference_framework="onnx")
    
    sample_rate = 16000
    chunk_size = 1280  # 80ms blocks at 16kHz
    
    pa = pyaudio.PyAudio()
    stream = pa.open(
        rate=sample_rate,
        channels=1,
        format=pyaudio.paInt16,
        input=True,
        frames_per_buffer=chunk_size
    )

    frame_seconds = chunk_size / sample_rate
    ring_buffer = deque(maxlen=sample_rate * RING_BUFFER_SECONDS)
    print(f"Listening for wakeword '{target_wake_word.replace('_', ' ')}' (100% Offline)...")

    loop = asyncio.get_running_loop()

    try:
        while True:
            pcm_data = await loop.run_in_executor(None, stream.read, chunk_size)
            pcm = struct.unpack_from("h"*chunk_size, pcm_data)
            ring_buffer.extend(pcm)

            pcm_array = np.frombuffer(pcm_data, dtype=np.int16)
            prediction = oww_model.predict(pcm_array)
            score = prediction.get(target_wake_word, 0.0)

            if (score >= 0.5 or AUTO_LISTEN_NEXT) and not ASSISTANT_ACTIVE:
                if AUTO_LISTEN_NEXT:
                    print("\n[INFO] Auto-listening triggered for follow-up response...")
                    AUTO_LISTEN_NEXT = False
                    play_activation_chime()
                else:
                    print(f"\nWakeword detected (Confidence: {score:.2f})! Recording command...")
                    play_activation_chime()
                await broadcast_state("listening")

                collected = list(ring_buffer)
                start = time.time()
                elapsed = 0.0
                silence_time = 0.0
                speech_detected = False
                stop_reason = "max_time_reached"

                # Record until: (a) speech started AND then silence_time >= SILENCE_DURATION,
                # or (b) MAX_RECORDING_SECONDS cap is reached. Silence before any speech, within the
                # grace period, does NOT end the recording.
                while elapsed < MAX_RECORDING_SECONDS:
                    pcm_data = await loop.run_in_executor(None, stream.read, chunk_size)
                    pcm = struct.unpack_from("h"*chunk_size, pcm_data)
                    collected.extend(pcm)
                    elapsed = time.time() - start

                    current_volume = get_rms(pcm)
                    loud = current_volume >= SILENCE_THRESHOLD

                    if loud:
                        speech_detected = True
                        silence_time = 0.0
                    else:
                        silence_time += frame_seconds

                    status = "ACTIVE" if loud else "silent"
                    print(f"   -> Mic Vol: {current_volume:<5} [{status}] "
                          f"elapsed={elapsed:.1f}s speech_detected={speech_detected} "
                          f"silence={silence_time:.1f}s", end="\r")

                    # Stop conditions:
                    # 1. We've heard speech, then enough trailing silence -> done.
                    if speech_detected and silence_time >= SILENCE_DURATION and elapsed >= MIN_RECORDING_SECONDS:
                        stop_reason = f"trailing_silence ({silence_time:.1f}s)"
                        break

                    # 2. No speech yet, but we're past the grace period and still silent
                    #    -> user probably didn't say anything, stop early (but not instantly).
                    if not speech_detected and elapsed >= PRE_SPEECH_GRACE_SECONDS and silence_time >= PRE_SPEECH_GRACE_SECONDS:
                        stop_reason = "no_speech_detected_in_grace_period"
                        print(f"\n[INFO] No speech detected within {PRE_SPEECH_GRACE_SECONDS}s grace period, stopping.")
                        break

                print(f"\n[INFO] Recording finished ({stop_reason}). speech_detected={speech_detected}, "
                      f"duration={elapsed:.2f}s. Processing audio stream...")

                if speech_detected:
                    play_dismiss_chime()

                asyncio.create_task(run_assistant_process(collected, sample_rate))
                await asyncio.sleep(DEBOUNCE_SECONDS)

            await asyncio.sleep(0.01)

    except KeyboardInterrupt:
        print("Exiting hotword listener...")
    finally:
        print("Cleaning up resources...")
        stream.stop_stream()
        stream.close()
        pa.terminate()


async def start_websocket_server():
    async with websockets.serve(websocket_handler, "0.0.0.0", PORT):
        print(f"WebSocket server ready on ws://localhost:{PORT}")
        await asyncio.Future()

async def main():
    await asyncio.gather(start_websocket_server(), hotword_loop())

if __name__ == "__main__":
    try:
        if meeting_detector.connect_to_existing_chrome():
            print("[INFO] Connected to Chrome. Starting Meeting Watchdog...")
            t = threading.Thread(target=meeting_detector.start_watch, daemon=True)
            t.start()
        else:
            print("[WARNING] Chrome not found on port 9222. Meeting detection disabled.")
            say_and_wait("Warning: Chrome debug port is not accessible.")
            
    except Exception as e:
        print(f"[ERROR] Critical failure starting meeting detector: {e}")
        
    asyncio.run(main())