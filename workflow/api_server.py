import asyncio
import os
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from langchain_core.messages import HumanMessage, ToolMessage, AIMessage

# Import our agent tools
import agents
from agents import AgentState
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from mcp_client import MCPToolManager

# Local import to avoid circular dependency issues if there are any
from agent_workflow import reviewer_condition, budget_condition

app = FastAPI()

# Mount the static files from the 'frontned' directory so images load properly
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../frontned"))
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.get("/")
async def get_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content)

async def setup_workflow():
    """Sets up the LangGraph workflow and returns it along with the mcp_manager."""
    server_script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../onyx-mcp-server/server.py"))
    mcp_manager = MCPToolManager(server_script_path=server_script_path) 
    
    langchain_tools = await mcp_manager.connect_and_get_tools()
    agents.GLOBAL_MCP_TOOLS = langchain_tools

    workflow = StateGraph(AgentState)

    workflow.add_node("analyst", agents.analyst_node)
    workflow.add_node("architect", agents.architect_node)
    workflow.add_node("builder", agents.builder_node)
    workflow.add_node("tool_executor", ToolNode(langchain_tools)) 
    workflow.add_node("reviewer", agents.reviewer_node)
    
    # Reviewer specific tools
    reviewer_tools = [t for t in langchain_tools if t.name in ['get_state', 'get_floorplan_image']]
    workflow.add_node("reviewer_tool_executor", ToolNode(reviewer_tools)) 

    # Budget specific tools
    budget_tools = [t for t in langchain_tools if t.name in ['get_area', 'get_perimeter', 'get_state', 'get_floorplan_image']]
    workflow.add_node("budget", agents.budget_node)
    workflow.add_node("budget_tool_executor", ToolNode(budget_tools)) 

    workflow.set_entry_point("analyst")
    workflow.add_edge("analyst", "architect")
    workflow.add_edge("architect", "builder")

    workflow.add_conditional_edges("builder", tools_condition, {"tools": "tool_executor", "__end__": "reviewer"})
    workflow.add_edge("tool_executor", "builder")
    workflow.add_edge("reviewer_tool_executor", "reviewer")

    # Local import to avoid circular dependency issues if there are any
    from agent_workflow import reviewer_condition, budget_condition
    workflow.add_conditional_edges("reviewer", reviewer_condition, {"tools": "reviewer_tool_executor", "budget": "budget", "loop": "architect"})

    # Budget edges
    workflow.add_conditional_edges("budget", budget_condition, {"tools": "budget_tool_executor", "end": END})
    workflow.add_edge("budget_tool_executor", "budget")

    return workflow.compile(), mcp_manager

# Helper to convert arbitrary objects to string safely for JSON
def safe_serialize(obj):
    if isinstance(obj, str):
        return obj
    elif isinstance(obj, dict):
        return {k: safe_serialize(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [safe_serialize(v) for v in obj]
    elif hasattr(obj, "to_json"):
        return obj.to_json()
    else:
        return str(obj)

@app.websocket("/ws/workflow")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    mcp_manager = None
    try:
        data = await websocket.receive_text()
        request_data = json.loads(data)
        prompt = request_data.get("prompt", "")
        
        await websocket.send_json({"type": "info", "message": "Setting up agent workflow..."})
        
        compiled_workflow, mcp_manager = await setup_workflow()
        
        inputs = {"messages": [HumanMessage(content=prompt)], "revision_count": 0}
        
        await websocket.send_json({"type": "info", "message": f"Starting workflow for: {prompt}"})

        async for event in compiled_workflow.astream(inputs):
            for node_name, node_state in event.items():
                event_data = {
                    "type": "node_update",
                    "node": node_name,
                    "data": {}
                }
                
                if "messages" in node_state:
                    messages_data = []
                    for msg in node_state['messages']:
                        if isinstance(msg, AIMessage):
                            content = safe_serialize(msg.content)
                            msg_info = {"role": "ai", "content": content, "tool_calls": []}
                            
                            # Extract thought if present
                            if hasattr(msg, "thought") and msg.thought:
                                msg_info["thought"] = safe_serialize(msg.thought)
                            elif getattr(msg, "additional_kwargs", {}).get("thought"):
                                msg_info["thought"] = safe_serialize(msg.additional_kwargs["thought"])
                            elif getattr(msg, "response_metadata", {}).get("thought"):
                                msg_info["thought"] = safe_serialize(msg.response_metadata["thought"])
                                
                            if hasattr(msg, "tool_calls") and msg.tool_calls:
                                msg_info["tool_calls"] = [{"name": tc["name"], "args": safe_serialize(tc.get("args", {}))} for tc in msg.tool_calls]
                            messages_data.append(msg_info)
                        elif isinstance(msg, ToolMessage):
                            is_image = False
                            content = msg.content
                            if 'get_floorplan_image' in msg.name and isinstance(content, str) and content.startswith('data:image'):
                                is_image = True
                                
                            messages_data.append({
                                "role": "tool", 
                                "name": msg.name, 
                                "content": "Image Data [BASE64]" if is_image else safe_serialize(content),
                                "is_image": is_image,
                                "raw_content": content if is_image else None
                            })
                    event_data["data"]["messages"] = messages_data
                    
                await websocket.send_json(event_data)
                
        await websocket.send_json({"type": "success", "message": "Workflow completed."})

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error in websocket connection: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except:
            pass # Socket might already be closed
    finally:
        if mcp_manager:
            print("Shutting down MCP manager...")
            await mcp_manager.close()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
