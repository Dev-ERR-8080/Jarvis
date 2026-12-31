"""
Jarvis 2.0 - System Diagnostic & MCP Bridge Health Check
Runs isolated tests across RAG, ChromaDB, MCP Server, and Gemini Tool-Calling.
Includes detailed subprocess stderr capture to debug 'Connection closed' errors.
"""

import os
import sys
import asyncio
import subprocess
import traceback
import json
import psutil
from dotenv import load_dotenv

# Ensure root directory is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

load_dotenv()

SEPARATOR = "=" * 65

def print_header(title: str):
    print(f"\n{SEPARATOR}\n [TEST] {title}\n{SEPARATOR}")

def print_pass(msg: str):
    print(f"  [PASS] {msg}")

def print_fail(msg: str, err: Exception = None):
    print(f"  [FAIL] {msg}")
    if err:
        print(f"         Detail: {err}")

# =====================================================================
# TEST 1: Environment & API Keys
# =====================================================================
def test_environment():
    print_header("1. Environment & API Keys Check")
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if gemini_key:
        masked = gemini_key[:6] + "..." + gemini_key[-4:]
        print_pass(f"Gemini API Key detected: {masked}")
    else:
        print_fail("No GEMINI_API_KEY or GOOGLE_API_KEY found in .env!")

# =====================================================================
# TEST 2: RAG & ChromaDB Module Resolution
# =====================================================================
def test_rag_module():
    print_header("2. RAG & ChromaDB Memory Engine Check")
    rag_mod = None
    
    candidates = ["memory.memory_RAG", "core.memory_rag", "memory_rag"]
    for path in candidates:
        try:
            mod = __import__(path, fromlist=["store_personal_fact", "retrieve_personal_context"])
            print_pass(f"Successfully imported RAG module via '{path}'")
            rag_mod = mod
            break
        except ImportError:
            continue

    if not rag_mod:
        print_fail("Could not import RAG module from any candidate paths")
        return None

    try:
        test_fact = "Diagnostic test fact: User is testing Jarvis 2.0 system integrity."
        store_res = rag_mod.store_personal_fact(test_fact)
        print_pass(f"ChromaDB Ingestion Test: {store_res}")

        retrieved = rag_mod.retrieve_personal_context("Who is testing the system?")
        print_pass(f"ChromaDB Query Retrieval:\n'{retrieved}'")
        return rag_mod
    except Exception as e:
        print_fail("ChromaDB / Embedding operation threw an exception", e)
        traceback.print_exc()
        return None

# =====================================================================
# TEST 3: Local MCP Server Diagnostics & Direct Subprocess Probe
# =====================================================================
async def test_mcp_server_direct():
    print_header("3. Local MCP Server Handshake & Subprocess Probe")
    
    server_script = os.path.join(PROJECT_ROOT, "core", "local_mcp_server.py")
    if not os.path.exists(server_script):
        print_fail(f"File not found: {server_script}")
        return

    print_pass(f"Found server script at {server_script}")
    
    # Pre-Flight: Run an isolated direct Python execution check to catch syntax/import crashes
    print("  [INFO] Running isolated subprocess probe on local_mcp_server.py...")
    try:
        probe = subprocess.run(
            [sys.executable, "-c", f"import sys; sys.path.insert(0, r'{PROJECT_ROOT}'); import core.local_mcp_server as s; print('IMPORT_SUCCESS')"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=PROJECT_ROOT
        )
        if "IMPORT_SUCCESS" in probe.stdout:
            print_pass("Subprocess direct import check succeeded! Module syntax and dependencies are clean.")
        else:
            print_fail(f"Subprocess import check failed with return code {probe.returncode}!")
            if probe.stderr:
                print(f"         [STDERR]:\n{probe.stderr.strip()}")
            if probe.stdout:
                print(f"         [STDOUT]:\n{probe.stdout.strip()}")
            return
    except subprocess.TimeoutExpired:
        print_fail("Subprocess import check timed out after 10 seconds!")
        return
    except Exception as e:
        print_fail(f"Subprocess probe failed: {e}")
        return

    # Second Flight: Test the full stdio JSON-RPC handshake
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script],
        cwd=PROJECT_ROOT,
        env=dict(os.environ)
    )

    try:
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print_pass("JSON-RPC stdio handshake established successfully!")

                # List tools
                tools_resp = await session.list_tools()
                tool_names = [t.name for t in tools_resp.tools]
                print_pass(f"Discovered {len(tool_names)} registered tools:")
                for name in tool_names:
                    print(f"       - {name}")

                # Test battery tool execution
                print("\n  [INFO] Executing 'get_battery_status' over JSON-RPC...")
                if "get_battery_status" in tool_names:
                    result = await session.call_tool("get_battery_status", {})
                    print_pass(f"Tool Result: {result.content[0].text}")
                else:
                    print_fail("'get_battery_status' tool is not registered in local_mcp_server.py!")

                # Check for YouTube tool
                if "play_youtube_video" in tool_names or "play_youtube" in tool_names:
                    print_pass("YouTube playback tool is registered.")
                else:
                    print("  [WARN] Notice: No YouTube playback tool is registered in local_mcp_server.py!")
                    
    except Exception as e:
        print_fail("Failed to connect or communicate with MCP Server via stdio", e)
        traceback.print_exc()

# =====================================================================
# TEST 4: End-to-End Bridge Routing (Gemini -> MCP)
# =====================================================================
async def test_full_bridge():
    print_header("4. End-to-End Bridge Routing (Gemini -> MCP)")
    try:
        from core.mcp_client_bridge import run_assistant_command
        
        test_query = "What is my laptop battery percentage?"
        print(f"  [INFO] Sending query to bridge: '{test_query}'")
        
        response = await run_assistant_command(test_query)
        print_pass(f"Jarvis Response: {response}")
        
    except Exception as e:
        print_fail("Bridge test threw an exception", e)
        traceback.print_exc()

# =====================================================================
# TEST 5: Workspace Configuration Validation
# =====================================================================
def test_workspace_config():
    print_header("5. Workspace Configuration Validation")
    
    workspace_file = os.path.join(PROJECT_ROOT, "workspaces.json")
    if not os.path.exists(workspace_file):
        print_fail(f"Configuration file not found: {workspace_file}")
        return
        
    try:
        with open(workspace_file, "r") as f:
            config = json.load(f)
            
        print_pass(f"Loaded workspaces.json successfully.")
        
        # Test specific projects
        if "work" in config and "projects" in config["work"]:
            projects = config["work"]["projects"]
            
            capstone = None
            for key, val in projects.items():
                if "capstone" in key.lower() or "smart urban" in key.lower():
                    capstone = val
                    break
                    
            if capstone:
                print_pass("Found Capstone project configuration.")
                
                # Verify directories
                base_dir = capstone.get("directory", "")
                if os.path.exists(base_dir):
                    print_pass(f"Validated base directory: {base_dir}")
                else:
                    print_fail(f"Base directory does not exist: {base_dir}")
                
                # Check backend/frontend directories in services
                for service in capstone.get("services", []):
                    wdir = service.get("working_dir")
                    if wdir:
                        if os.path.exists(wdir):
                            print_pass(f"Validated working directory for {service.get('name', 'service')}: {wdir}")
                        else:
                            print_fail(f"Working directory does not exist: {wdir}")
                            
            else:
                print_fail("Capstone project not found in workspaces.json")
                
    except json.JSONDecodeError as e:
        print_fail(f"Invalid JSON in workspaces.json: {e}")
    except Exception as e:
        print_fail("Workspace validation failed", e)

# =====================================================================
# TEST 6: Docker Availability
# =====================================================================
def test_docker_availability():
    print_header("6. Docker Engine Check")
    try:
        result = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print_pass("Docker is installed and running.")
        else:
            print_fail("Docker is installed but might not be running.", Exception(result.stderr))
    except FileNotFoundError:
        print_fail("Docker command not found. Ensure Docker Desktop is installed and in PATH.")
    except Exception as e:
        print_fail("Docker check failed", e)

# =====================================================================
# Main Runner
# =====================================================================
async def main():
    print("\n" + SEPARATOR)
    print("       JARVIS 2.0 COMPREHENSIVE ARCHITECTURE DIAGNOSTICS")
    print(SEPARATOR)
    
    test_environment()
    test_rag_module()
    await test_mcp_server_direct()
    await test_full_bridge()
    test_workspace_config()
    test_docker_availability()
    
    print("\n" + SEPARATOR)
    print("                   DIAGNOSTICS COMPLETE")
    print(SEPARATOR + "\n")

if __name__ == "__main__":
    asyncio.run(main())