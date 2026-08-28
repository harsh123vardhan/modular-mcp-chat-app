import os
import logging
from contextlib import asynccontextmanager
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Load environment variables from .env
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from backend.mcp_client import MCPClient
from backend.llm_service import LLMService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("fastapi_app")

# Global clients
mcp_client = MCPClient()
llm_service = LLMService(mcp_client=mcp_client)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager to initialize MCP Client on startup and close on shutdown."""
    logger.info("Initializing MCP Client connection...")
    try:
        await mcp_client.connect()
        logger.info("MCP Client connected successfully.")
    except Exception as e:
        logger.error(f"Could not connect to MCP server on startup: {e}")
    
    yield
    
    logger.info("Closing MCP Client connection...")
    await mcp_client.close()

app = FastAPI(
    title="Modular MCP Chat Application API",
    description="FastAPI Backend for LLM inference powered by Model Context Protocol (MCP) tools.",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles

# Request / Response Schemas
class ChatMessage(BaseModel):
    role: str = Field(..., description="'user' or 'model'")
    content: str = Field(..., description="Message text")

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User's input prompt")
    history: Optional[List[ChatMessage]] = Field(default=[], description="Chat history for context")

class ToolUsage(BaseModel):
    name: str
    args: Dict[str, Any]
    result: str

class ChatResponse(BaseModel):
    reply: str
    tools_used: List[ToolUsage] = []
    status: str = "success"

@app.get("/api/health")
async def health_check():
    """Health check endpoint to verify backend status and MCP connectivity."""
    tools = []
    mcp_status = "connected" if mcp_client._session else "disconnected"
    if mcp_status == "connected":
        try:
            tools = await mcp_client.list_tools()
        except Exception:
            mcp_status = "error"
    return {
        "status": "healthy",
        "mcp_server": mcp_status,
        "available_tools_count": len(tools),
        "model": llm_service.model_name
    }

@app.get("/api/tools")
async def get_available_tools():
    """Returns the list of tools discovered from the connected MCP Server."""
    try:
        tools = await mcp_client.list_tools()
        return {"status": "success", "tools": tools}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch tools: {str(e)}")

@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """Processes user chat messages, executes MCP tools if requested by LLM, and returns response."""
    try:
        # Convert history objects to dict format
        history_dicts = [{"role": msg.role, "content": msg.content} for msg in request.history] if request.history else []
        
        result = await llm_service.generate_response(
            prompt=request.message,
            chat_history=history_dicts
        )
        
        return ChatResponse(
            reply=result.get("reply", ""),
            tools_used=result.get("tools_used", []),
            status="success"
        )
    except Exception as e:
        logger.error(f"Error handling /api/chat: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

# Mount static frontend directory
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
