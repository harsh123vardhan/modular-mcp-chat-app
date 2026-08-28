import os
import logging
from typing import List, Dict, Any, Optional
from google import genai
from google.genai import types
from backend.mcp_client import MCPClient

logger = logging.getLogger(__name__)

class LLMService:
    """
    Coordinates Gemini LLM inference with dynamic MCP tool invocation.
    """
    def __init__(self, mcp_client: MCPClient, model_name: Optional[str] = None):
        self.mcp_client = mcp_client
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self._genai_client: Optional[genai.Client] = None
        
        if self.api_key and self.api_key != "your_gemini_api_key_here":
            self._genai_client = genai.Client(api_key=self.api_key)
        else:
            logger.warning("GEMINI_API_KEY is not set or using placeholder value.")

    def _convert_mcp_tools_to_gemini(self, mcp_tools: List[Dict[str, Any]]) -> List[types.Tool]:
        """Converts MCP tool schemas into Google GenAI Tool declarations."""
        declarations = []
        for tool in mcp_tools:
            # Map inputSchema to parameters_json_schema
            declarations.append(
                types.FunctionDeclaration(
                    name=tool["name"],
                    description=tool.get("description", ""),
                    parameters_json_schema=tool.get("inputSchema", {"type": "object", "properties": {}})
                )
            )
        return [types.Tool(function_declarations=declarations)] if declarations else []

    async def generate_response(
        self,
        prompt: str,
        chat_history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Executes a conversation turn with tool calling capabilities.
        Returns a dictionary containing the reply and any tool execution traces.
        """
        # Reload API key if updated at runtime
        if not self._genai_client:
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if api_key and api_key != "your_gemini_api_key_here":
                self.api_key = api_key
                self._genai_client = genai.Client(api_key=self.api_key)

        if not self._genai_client:
            return {
                "reply": "⚠️ **Gemini API Key Required**\nPlease set your valid `GEMINI_API_KEY` in `backend/.env` file to enable live Gemini AI responses.",
                "tools_used": []
            }

        # Discover tools from MCP Client
        mcp_tools = await self.mcp_client.list_tools()
        gemini_tools = self._convert_mcp_tools_to_gemini(mcp_tools)

        # Build contents from history
        contents: List[types.Content] = []
        if chat_history:
            for msg in chat_history:
                role = "user" if msg.get("role") == "user" else "model"
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=msg.get("content", ""))]
                    )
                )

        # Append current user prompt
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt)]
            )
        )

        config = types.GenerateContentConfig(
            system_instruction=(
                "You are an intelligent assistant with access to real-time tools provided via Model Context Protocol (MCP). "
                "Whenever a user query requires database querying, mathematical calculations, or time/date lookups, "
                "always call the appropriate MCP tool. Explain your findings clearly."
            ),
            tools=gemini_tools if gemini_tools else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.7,
        )

        tools_executed: List[Dict[str, Any]] = []

        # Tool calling loop (up to 5 iterations to prevent infinite loops)
        for _ in range(5):
            try:
                response = await self._genai_client.aio.models.generate_content(
                    model=self.model_name,
                    contents=contents,
                    config=config
                )
            except Exception as e:
                logger.error(f"Gemini API error: {e}")
                return {
                    "reply": f"⚠️ **Error communicating with Gemini API**: {str(e)}",
                    "tools_used": tools_executed
                }

            # Check for tool call requests
            if response.function_calls:
                # Add model's function call turn to contents
                contents.append(response.candidates[0].content)

                # Process each function call requested by the model
                function_response_parts = []
                for call in response.function_calls:
                    tool_name = call.name
                    tool_args = call.args or {}
                    logger.info(f"Invoking MCP tool '{tool_name}' with args: {tool_args}")
                    
                    # Execute tool via MCP client
                    tool_result = await self.mcp_client.call_tool(tool_name, tool_args)
                    
                    tools_executed.append({
                        "name": tool_name,
                        "args": tool_args,
                        "result": tool_result
                    })

                    # Package tool output as FunctionResponse part
                    function_response_parts.append(
                        types.Part.from_function_response(
                            name=tool_name,
                            response={"result": tool_result}
                        )
                    )

                # Append tool results as user turn
                contents.append(
                    types.Content(
                        role="user",
                        parts=function_response_parts
                    )
                )
            else:
                # No more function calls; final text response is ready
                reply_text = response.text or "I completed the request, but did not generate a text response."
                return {
                    "reply": reply_text,
                    "tools_used": tools_executed
                }

        # Fallback if loop exceeded
        return {
            "reply": response.text if response and response.text else "Completed tool calls.",
            "tools_used": tools_executed
        }
