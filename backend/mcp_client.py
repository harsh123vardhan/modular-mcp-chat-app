import os
import sys
import asyncio
import logging
from typing import List, Dict, Any, Optional
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

logger = logging.getLogger(__name__)

class MCPClient:
    """
    Manages the lifecycle of an MCP client connection to an MCP server over stdio.
    Provides tool discovery and tool execution interfaces.
    """
    def __init__(self, command: Optional[str] = None, script_path: Optional[str] = None):
        self.command = command or sys.executable
        # Default to mcp_server.py located in backend/
        default_script = os.path.join(os.path.dirname(__file__), "mcp_server.py")
        self.script_path = script_path or default_script
        self.server_params = StdioServerParameters(
            command=self.command,
            args=[self.script_path],
            env={**os.environ}
        )
        self._session: Optional[ClientSession] = None
        self._read_stream = None
        self._write_stream = None
        self._context_cm = None
        self._session_cm = None

    async def connect(self):
        """Initializes the stdio transport connection and MCP session."""
        try:
            logger.info(f"Connecting to MCP server via: {self.command} {self.script_path}")
            self._context_cm = stdio_client(self.server_params)
            self._read_stream, self._write_stream = await self._context_cm.__aenter__()
            self._session_cm = ClientSession(self._read_stream, self._write_stream)
            self._session = await self._session_cm.__aenter__()
            await self._session.initialize()
            logger.info("Successfully connected and initialized MCP Session.")
        except Exception as e:
            logger.error(f"Failed to connect to MCP server: {e}")
            await self.close()
            raise

    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        Retrieves the list of tools available on the MCP server
        and returns them formatted for LLM consumption.
        """
        if not self._session:
            raise RuntimeError("MCP Client is not connected. Call connect() first.")
        
        try:
            response = await self._session.list_tools()
            tools_data = []
            for tool in response.tools:
                schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {"type": "object", "properties": {}}
                if hasattr(schema, "model_dump"):
                    schema = schema.model_dump()
                tools_data.append({
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": schema
                })
            return tools_data
        except Exception as e:
            logger.error(f"Error listing MCP tools: {e}")
            return []

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> str:
        """
        Executes a specific tool on the MCP server with the provided arguments.
        Returns a string representation of the tool output or error.
        """
        if not self._session:
            return "Error: MCP client is not connected."
        
        try:
            result = await self._session.call_tool(name=name, arguments=arguments)
            # Combine text content from tool response
            output_parts = []
            if hasattr(result, "content") and result.content:
                for item in result.content:
                    if hasattr(item, "text"):
                        output_parts.append(item.text)
                    else:
                        output_parts.append(str(item))
            response_text = "\n".join(output_parts) if output_parts else "Tool returned empty response."
            return response_text
        except asyncio.TimeoutError:
            logger.error(f"Tool call '{name}' timed out.")
            return f"Error: Tool '{name}' execution timed out."
        except Exception as e:
            logger.error(f"Error calling tool '{name}': {e}")
            return f"Error executing tool '{name}': {str(e)}"

    async def close(self):
        """Closes the MCP session and sub-process streams gracefully."""
        try:
            if self._session_cm:
                await self._session_cm.__aexit__(None, None, None)
            if self._context_cm:
                await self._context_cm.__aexit__(None, None, None)
        except Exception as e:
            logger.warning(f"Error while closing MCP connection: {e}")
        finally:
            self._session = None
            self._session_cm = None
            self._context_cm = None
            self._read_stream = None
            self._write_stream = None

