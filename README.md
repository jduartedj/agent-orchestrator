# Agent Orchestrator

A lightweight multimodal AI orchestrator with real-time voice, text, and file handling capabilities.

## Features

- 🎤 **Real-time voice streaming** via Azure OpenAI gpt-4o-realtime
- 💬 **Text chat** with streaming responses
- 📁 **Drag & drop files** (documents, images)
- 🤖 **Agent orchestration** - spawn and manage permanent/ephemeral agents
- ⚡ **Simultaneous I/O** - send input while receiving responses

## Architecture

```
┌─────────────────────────────────────────────────┐
│              THIN UI SHELL                      │
│         (HTML/JS - handles I/O only)            │
│                                                 │
│  🎤 Live mic ←→ WebSocket ←→ Azure Realtime     │
│  💬 Text input ←→ WebSocket                     │
│  📁 File drag/drop → Backend                    │
└──────────────────────┬──────────────────────────┘
                       │
                       │ Function calls
                       ▼
┌─────────────────────────────────────────────────┐
│           ORCHESTRATION BACKEND                 │
│              (FastAPI + Python)                 │
│                                                 │
│  • spawn_agent(type, config)                    │
│  • delegate_to_copilot(task, repo)              │
│  • list_agents()                                │
│  • stop_agent(id)                               │
│  • query_agent(id, message)                     │
└─────────────────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
   ┌─────────┐   ┌─────────┐   ┌─────────┐
   │ GitHub  │   │ Azure   │   │ Custom  │
   │ Copilot │   │ OpenAI  │   │ Workers │
   │ Agents  │   │ Agents  │   │         │
   └─────────┘   └─────────┘   └─────────┘
```

## Setup

### Prerequisites

- Python 3.11+
- Azure OpenAI resource with gpt-4o-realtime deployment
- (Optional) GitHub PAT for Copilot agent delegation

### Environment Variables

```bash
cp .env.example .env
# Edit .env with your credentials
```

### Install & Run

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload

# Frontend (separate terminal)
cd frontend
python -m http.server 8080
```

Open http://localhost:8080

## Usage

### Voice Mode
Hold the **🎤 Push-to-Talk** button or toggle **Live Mode** for continuous conversation.

### Text Mode
Type in the text box. Responses stream back while you can continue typing.

### File Upload
Drag & drop files onto the chat area, or click the 📎 button.

### Agent Commands
Talk or type commands like:
- "Spin up a coding agent to fix the login bug in washer-api"
- "List all running agents"
- "Stop the monitor agent"

## License

MIT
