"""
Agent Orchestrator Backend
Main FastAPI application with Azure Realtime WebSocket proxy and agent management.
"""

import os
import json
import asyncio
import uuid
from typing import Optional
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
import aiohttp

load_dotenv()

# ============================================================================
# Configuration
# ============================================================================

AZURE_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/")
AZURE_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_DEPLOYMENT = os.getenv("AZURE_OPENAI_REALTIME_DEPLOYMENT", "gpt-4o-realtime")
AZURE_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-01-preview")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_ORG = os.getenv("GITHUB_ORG", "")

# ============================================================================
# Agent Registry
# ============================================================================

class Agent(BaseModel):
    id: str
    name: str
    type: str  # "permanent" | "ephemeral"
    status: str  # "running" | "stopped" | "error"
    model: str
    created_at: datetime
    config: dict = {}

class AgentRegistry:
    def __init__(self):
        self.agents: dict[str, Agent] = {}
    
    def spawn(self, name: str, agent_type: str, model: str, config: dict = {}) -> Agent:
        agent_id = str(uuid.uuid4())[:8]
        agent = Agent(
            id=agent_id,
            name=name,
            type=agent_type,
            status="running",
            model=model,
            created_at=datetime.now(),
            config=config
        )
        self.agents[agent_id] = agent
        return agent
    
    def list(self) -> list[Agent]:
        return list(self.agents.values())
    
    def get(self, agent_id: str) -> Optional[Agent]:
        return self.agents.get(agent_id)
    
    def stop(self, agent_id: str) -> bool:
        if agent_id in self.agents:
            self.agents[agent_id].status = "stopped"
            return True
        return False
    
    def remove(self, agent_id: str) -> bool:
        if agent_id in self.agents:
            del self.agents[agent_id]
            return True
        return False

registry = AgentRegistry()

# ============================================================================
# Tool/Function Definitions for Azure Realtime
# ============================================================================

TOOLS = [
    {
        "type": "function",
        "name": "spawn_agent",
        "description": "Spawn a new agent (permanent or ephemeral) to handle a specific task",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Name for the agent"},
                "agent_type": {"type": "string", "enum": ["permanent", "ephemeral"], "description": "Whether agent persists or is temporary"},
                "model": {"type": "string", "description": "Model to use (e.g., gpt-4o-mini, gpt-4o)"},
                "task": {"type": "string", "description": "Initial task or purpose for the agent"}
            },
            "required": ["name", "agent_type", "task"]
        }
    },
    {
        "type": "function",
        "name": "list_agents",
        "description": "List all running agents (permanent and ephemeral)",
        "parameters": {"type": "object", "properties": {}}
    },
    {
        "type": "function",
        "name": "stop_agent",
        "description": "Stop a running agent by ID",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "ID of the agent to stop"}
            },
            "required": ["agent_id"]
        }
    },
    {
        "type": "function",
        "name": "query_agent",
        "description": "Send a message/task to a specific agent",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "ID of the agent to query"},
                "message": {"type": "string", "description": "Message or task to send"}
            },
            "required": ["agent_id", "message"]
        }
    },
    {
        "type": "function",
        "name": "delegate_to_copilot",
        "description": "Delegate a coding task to GitHub Copilot coding agent (creates PR)",
        "parameters": {
            "type": "object",
            "properties": {
                "repo": {"type": "string", "description": "Repository name (e.g., washer-api)"},
                "task": {"type": "string", "description": "Description of the coding task"}
            },
            "required": ["repo", "task"]
        }
    }
]

# ============================================================================
# Function Execution
# ============================================================================

async def execute_function(name: str, arguments: dict) -> str:
    """Execute a tool function and return the result as string."""
    
    if name == "spawn_agent":
        agent = registry.spawn(
            name=arguments["name"],
            agent_type=arguments["agent_type"],
            model=arguments.get("model", "gpt-4o-mini"),
            config={"task": arguments["task"]}
        )
        return json.dumps({
            "status": "success",
            "agent": {
                "id": agent.id,
                "name": agent.name,
                "type": agent.type,
                "status": agent.status
            }
        })
    
    elif name == "list_agents":
        agents = registry.list()
        return json.dumps({
            "agents": [
                {"id": a.id, "name": a.name, "type": a.type, "status": a.status, "model": a.model}
                for a in agents
            ]
        })
    
    elif name == "stop_agent":
        success = registry.stop(arguments["agent_id"])
        return json.dumps({"status": "success" if success else "not_found"})
    
    elif name == "query_agent":
        agent = registry.get(arguments["agent_id"])
        if not agent:
            return json.dumps({"status": "error", "message": "Agent not found"})
        # In a real implementation, this would communicate with the agent
        return json.dumps({
            "status": "success",
            "response": f"Agent {agent.name} received: {arguments['message']}"
        })
    
    elif name == "delegate_to_copilot":
        # This would trigger GitHub Copilot agent via API
        repo = arguments["repo"]
        task = arguments["task"]
        # Placeholder - in production, call GitHub API to create issue and assign @copilot
        return json.dumps({
            "status": "delegated",
            "repo": f"{GITHUB_ORG}/{repo}",
            "task": task,
            "message": f"Task delegated to Copilot agent for {repo}"
        })
    
    return json.dumps({"error": f"Unknown function: {name}"})

# ============================================================================
# FastAPI App
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: spawn default permanent agents
    registry.spawn("monitor", "permanent", "gpt-4o-mini", {"task": "System monitoring"})
    yield
    # Shutdown: cleanup

app = FastAPI(title="Agent Orchestrator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# WebSocket: Azure Realtime Proxy with Function Calling
# ============================================================================

@app.websocket("/ws/realtime")
async def websocket_realtime(websocket: WebSocket):
    """
    Proxy WebSocket connection to Azure OpenAI Realtime API.
    Handles bidirectional streaming and function calls.
    """
    await websocket.accept()
    
    azure_ws_url = (
        f"{AZURE_ENDPOINT.replace('https://', 'wss://')}"
        f"/openai/realtime?api-version={AZURE_API_VERSION}&deployment={AZURE_DEPLOYMENT}"
    )
    
    headers = {"api-key": AZURE_API_KEY}
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(azure_ws_url, headers=headers) as azure_ws:
                
                # Configure the session with tools
                await azure_ws.send_json({
                    "type": "session.update",
                    "session": {
                        "modalities": ["text", "audio"],
                        "instructions": """You are an AI orchestrator that manages other AI agents. 
                        You can spawn new agents, delegate tasks, and coordinate work across multiple agents.
                        When users ask you to do coding tasks, delegate to GitHub Copilot.
                        For other tasks, spawn appropriate agents.""",
                        "tools": TOOLS,
                        "tool_choice": "auto",
                        "input_audio_transcription": {"model": "whisper-1"},
                        "turn_detection": {"type": "server_vad"}
                    }
                })
                
                async def forward_to_azure():
                    """Forward client messages to Azure."""
                    try:
                        while True:
                            data = await websocket.receive_text()
                            msg = json.loads(data)
                            await azure_ws.send_json(msg)
                    except WebSocketDisconnect:
                        pass
                
                async def forward_to_client():
                    """Forward Azure messages to client, handling function calls."""
                    try:
                        async for msg in azure_ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                data = json.loads(msg.data)
                                
                                # Handle function calls
                                if data.get("type") == "response.function_call_arguments.done":
                                    func_name = data.get("name")
                                    func_args = json.loads(data.get("arguments", "{}"))
                                    call_id = data.get("call_id")
                                    
                                    # Execute the function
                                    result = await execute_function(func_name, func_args)
                                    
                                    # Send result back to Azure
                                    await azure_ws.send_json({
                                        "type": "conversation.item.create",
                                        "item": {
                                            "type": "function_call_output",
                                            "call_id": call_id,
                                            "output": result
                                        }
                                    })
                                    
                                    # Trigger response generation
                                    await azure_ws.send_json({"type": "response.create"})
                                
                                # Forward all messages to client
                                await websocket.send_text(msg.data)
                                
                            elif msg.type == aiohttp.WSMsgType.ERROR:
                                break
                    except WebSocketDisconnect:
                        pass
                
                # Run both directions concurrently
                await asyncio.gather(
                    forward_to_azure(),
                    forward_to_client(),
                    return_exceptions=True
                )
                
    except Exception as e:
        await websocket.close(code=1011, reason=str(e))

# ============================================================================
# REST API: File Upload & Agent Management
# ============================================================================

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Handle file uploads (documents, images)."""
    content = await file.read()
    # In production: process file, extract text, store for context
    return {
        "filename": file.filename,
        "size": len(content),
        "content_type": file.content_type,
        "status": "received"
    }

@app.get("/api/agents")
async def list_agents():
    """List all agents."""
    return {"agents": [a.model_dump() for a in registry.list()]}

@app.post("/api/agents")
async def create_agent(name: str, agent_type: str = "ephemeral", model: str = "gpt-4o-mini", task: str = ""):
    """Manually spawn an agent via REST."""
    agent = registry.spawn(name, agent_type, model, {"task": task})
    return agent.model_dump()

@app.delete("/api/agents/{agent_id}")
async def delete_agent(agent_id: str):
    """Stop and remove an agent."""
    if registry.remove(agent_id):
        return {"status": "removed"}
    raise HTTPException(status_code=404, detail="Agent not found")

@app.get("/health")
async def health():
    return {"status": "ok", "agents": len(registry.agents)}
