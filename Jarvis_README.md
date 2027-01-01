# 🤖 Jarvis 2.0

A personal AI assistant for Windows that takes voice and text commands and carries them out on your machine. It combines Gemini, the Model Context Protocol (MCP) and a ChromaDB memory.

> **Status:** in active development. Currently runs locally.

## Architecture

```mermaid
flowchart LR
    V[Hotword listener<br/>hey jarvis] --> API[FastAPI core :4000]
    CLI[Text CLI] --> API
    API --> B[MCP client bridge]
    B <--> G[Gemini 2.5 Flash]
    B --> S[Local MCP server]
    B <--> R[(Redis session state)]
    B <--> C[(ChromaDB memory)]
    S --> T[System, email, calendar,<br/>reminders, workspaces]
    V <--> UI[React orb UI]
```

## Features

- Wake word detection with openWakeWord
- Natural language tool calling through MCP
- Personal memory with RAG
- System control: brightness, airplane mode, screenshots, window actions, battery and stats
- Email, calendar sync and desktop reminders
- Placement sync automation
- Workspace profiles that launch editors, apps and services
- React orb interface

## Tech Stack

Python, FastAPI, MCP, Google Gemini, ChromaDB, Redis, openWakeWord, Windows SAPI, React, TypeScript, Vite.

## Getting Started

**Prerequisites:** Windows, Python 3, Node.js, Redis and a Gemini API key.

Create a `.env` file:

```env
GEMINI_API_KEY=your_key_here
# optional: comma-separated keys
GEMINI_KEYS=
```

Google Calendar and email features also need your own OAuth `credentials.json`. Never commit either file.

```bash
git clone https://github.com/Dev-ERR-8080/Jarvis.git
cd Jarvis
python -m venv jarvis_env
jarvis_env\Scripts\activate
pip install -r requirements.txt

uvicorn jarvis_assistant:app --port 4000   # terminal 1
python hotword_server.py                   # terminal 2
python jarvis_cli.py                       # optional text input

cd jarvis_orb_ui && npm install && npm run dev
```

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/status` | Health check |
| POST | `/assistant/text` | Run a text command |
| POST | `/assistant/audio` | Transcribe and run an audio command |

## Current Challenges

| Problem | Planned fix |
| --- | --- |
| Critical actions run without enough safeguards | Access control for RAG, human-in-the-loop approval, Windows Hello verification |
| Security needs hardening | API authentication and a security review |
| Voice sounds robotic (Windows SAPI) | Async neural voice with `edge-tts` |
| IntelliJ and Android Studio don't reliably open on workspace launch | Verify `idea64` and `studio64` are on `PATH`, keep terminals visible |
| Work mode launch is not fully verified | Test Docker, Spring Boot, Flutter and browser tabs end to end |
| Text commands always trigger speech | Add a `silent` flag to text requests |
| Changes in `testers/` restart the server in reload mode | Exclude the folder from reload |
| Environment carries unused heavy packages | Remove Django, Flask, spaCy, PyQt6 and Celery where unused |

## Roadmap

### Phase 1: Local files and watchdogs
- [ ] Filesystem MCP server to read, write and search local files safely
- [ ] Watchdog that embeds reminder and note changes into ChromaDB

### Phase 2: Proactive engine
- [ ] Track last active time in Redis
- [ ] Background Gmail daemon that filters spam and drafts replies for approval
- [ ] Daily agenda tool combining calendar, reminders, drafts and bookings

### Phase 3: Dashboard and cloud-to-edge
- [ ] React/Next.js admin and approval dashboard with latency analytics
- [ ] Cloud-hosted gateway with a secure tunnel to the laptop
- [ ] Mobile voice commands and file transfer

### Phase 4: Real-world MCPs
- [ ] Headless Playwright browser MCP to replace Selenium
- [ ] Uber, Swiggy and Instamart connectors with payment approval
