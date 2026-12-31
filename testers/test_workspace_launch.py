import os
import sys
import asyncio
import logging

# We enable explicit debug logging to capture any stray console output
logging.basicConfig(level=logging.DEBUG)

# Ensure project root is mapped
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def run_test():
    print("="*65)
    print("     TESTING DIRECT MCP EXECUTION: CAPSTONE WORK MODE")
    print("="*65)
    
    server_script = os.path.join(PROJECT_ROOT, "core", "local_mcp_server.py")
    
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script],
        cwd=PROJECT_ROOT,
        env=dict(os.environ)
    )
    
    try:
        print("[INFO] Connecting to local MCP server via stdio...")
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                print("[INFO] Initializing JSON-RPC session...")
                await session.initialize()
                
                print("[INFO] Firing tool 'execute_workspace_transition' (target='Capstone', mode='work')...")
                print("[INFO] Waiting for editors and terminals to launch. DO NOT CLOSE THIS WINDOW.\n")
                
                # Directly trigger the workspace launcher, bypassing Gemini
                result = await session.call_tool(
                    "execute_workspace_transition", 
                    arguments={"mode": "work", "target": "Capstone"}
                )
                
                print("\n[SUCCESS] Workspace launched and JSON-RPC stream remained clean!")
                print("="*65)
                print(f"Server Output:\n{result.content[0].text}")
                print("="*65)
                
    except Exception as e:
        print("\n[CRITICAL FAILURE] The MCP communication stream was corrupted.")
        print(f"Error Type: {type(e).__name__}")
        print(f"Error Details: {e}")
        print("\n[DIAGNOSIS]: If you see 'Invalid JSON' starting with a JVM warning, the IDEs are still leaking into the console.")

if __name__ == "__main__":
    asyncio.run(run_test())