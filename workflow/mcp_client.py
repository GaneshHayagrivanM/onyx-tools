import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.tools import StructuredTool

from typing import Any, Type, Dict, List
from pydantic import create_model, Field

class MCPToolManager:
    def __init__(self, server_script_path: str):
        self.server_script_path = server_script_path
        self.exit_stack = AsyncExitStack()
        self.session = None
        self.langchain_tools = []

    async def connect_and_get_tools(self):
        """Starts the FastMCP server and converts its tools to LangChain tools."""
        server_params = StdioServerParameters(
            command="py",
            args=[self.server_script_path]
        )
        
        # Connect to the server via stdio
        stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_params))
        read, write = stdio_transport
        
        self.session = await self.exit_stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        
        # Fetch the tools from the FastMCP server
        mcp_tools = await self.session.list_tools()
        
        # Convert them to LangChain StructuredTools
        for tool in mcp_tools.tools:
            # Create a Pydantic model for the arguments
            args_schema = self._create_args_schema(tool.name, tool.inputSchema)

            self.langchain_tools.append(
                StructuredTool.from_function(
                    name=tool.name,
                    description=tool.description,
                    # We wrap the async MCP call in an async function for LangChain
                    coroutine=self._create_async_runner(tool.name),
                    args_schema=args_schema  # Provide the explicit schema
                )
            )
        
        return self.langchain_tools

    def _create_args_schema(self, tool_name: str, schema: dict) -> Type:
        """Dynamically creates a Pydantic model from the MCP JSON schema."""
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        
        fields = {}
        for field_name, field_info in properties.items():
            field_type = self._map_json_type_to_python(field_info.get("type", "string"))
            
            # recursive support for arrays and objects would go here if needed
            # For now, fastmcp mostly uses basic types or lists of basic types
            if field_info.get("type") == "array":
                 # Simple list support - specifically for [float, float] points
                 field_type = List[float] # Simplifying for now as most arrays are points
            
            # Determine default value
            if field_name in required:
                default = ...
            else:
                 default = None # Or extract specific default if in schema

            fields[field_name] = (field_type, Field(default=default, description=field_info.get("description")))
            
        return create_model(f"{tool_name}Schema", **fields)

    def _map_json_type_to_python(self, json_type: str) -> Type:
        type_mapping = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "object": dict,
            "array": list
        }
        return type_mapping.get(json_type, str)

    def _create_async_runner(self, tool_name: str):
        """Creates an async function that forwards the call to the MCP server."""
        async def runner(**kwargs):
            result = await self.session.call_tool(tool_name, arguments=kwargs)
            # The result content is a list of TextContent or ImageContent
            
            if not result.content:
                return ""
                
            # Check for ImageContent which has 'data' and 'mimeType'
            if hasattr(result.content[0], 'data') and hasattr(result.content[0], 'mimeType'):
                img = result.content[0]
                return f"data:{img.mimeType};base64,{img.data}"
            
            # TextContent
            if hasattr(result.content[0], 'text'):
                 return "\n".join([c.text for c in result.content if hasattr(c, 'text')])
                 
            return str(result.content)
            
        return runner

    async def close(self):
        """Cleans up the MCP server process."""
        await self.exit_stack.aclose()