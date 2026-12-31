import sys
import httpx
import time

FASTAPI_URL = "http://127.0.0.1:4000"

def start_text_cli():
    print("=" * 60)
    print("        JARVIS 2.0 // INTERACTIVE TEXT TERMINAL")
    print("=" * 60)
    print("Type your command below. Type 'exit' or 'quit' to close.\n")

    # Quick health check to ensure the FastAPI server is running
    try:
        health = httpx.get(f"{FASTAPI_URL}/status", timeout=3.0)
        if health.status_code == 200:
            print("[✓] Connected to Jarvis Persistent Core (Port 4000).\n")
        else:
            print("[!] Warning: Server responded with unexpected status.\n")
    except httpx.ConnectError:
        print(f"[❌] ERROR: Cannot connect to {FASTAPI_URL}.")
        print("    Please start your server first: uvicorn jarvis_assistant:app --reload --port 4000\n")
        sys.exit(1)

    session_id = "cli_text_user"

    while True:
        try:
            user_input = input("\nYou > ").strip()
            
            if not user_input:
                continue
                
            if user_input.lower() in ["exit", "quit"]:
                print("Shutting down text terminal. Goodbye!")
                break

            start_time = time.time()
            print("Jarvis is thinking...", end="\r")

            # Send text payload to the existing FastAPI /assistant/text endpoint
            response = httpx.post(
                f"{FASTAPI_URL}/assistant/text",
                json={"command": user_input, "session_id": session_id},
                timeout=45.0
            )
            
            elapsed = time.time() - start_time

            if response.status_code == 200:
                data = response.json()
                reply = data.get("response_text", "No response received.")
                latency = data.get("latency_breakdown", {})
                
                # Clear the 'thinking' line and print response
                print(" " * 30, end="\r")
                print(f"Jarvis > {reply}")
                print(f"         [Brain: {latency.get('brain_processing', 'N/A')} | Total TAT: {elapsed:.2f}s]")
            else:
                print(f"\n[ERROR] Server returned HTTP {response.status_code}: {response.text}")

        except KeyboardInterrupt:
            print("\nExiting text terminal...")
            break
        except httpx.ReadTimeout:
            print("\n[TIMEOUT] Jarvis took too long to respond (over 45s).")
        except Exception as e:
            print(f"\n[ERROR] Communication failed: {e}")

if __name__ == "__main__":
    start_text_cli()