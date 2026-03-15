import asyncio
import argparse
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.messages import HumanMessage, ToolMessage, AIMessage

import os

# Import your updated agents and the new MCP client
import agents
from agents import AgentState, analyst_node, architect_node, builder_node, reviewer_node, budget_node
from mcp_client import MCPToolManager

def reviewer_condition(state: AgentState):
    messages = state['messages']
    last_message = messages[-1]
    
    if hasattr(last_message, "tool_calls") and len(last_message.tool_calls) > 0:
        return "tools"
        
    content = last_message.content
    
    # Handle list of blocks (common with some models/configurations)
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get('type') == 'text':
                if "APPROVE" in block.get('text', ''):
                    return "budget"
    # Handle simple string content
    elif isinstance(content, str) and "APPROVE" in content:
        return "budget"
        
    # Check max loop limit
    if state.get("revision_count", 0) >= 2:
        return "budget"
        
    return "loop"

def budget_condition(state: AgentState):
    messages = state['messages']
    last_message = messages[-1]
    
    if hasattr(last_message, "tool_calls") and len(last_message.tool_calls) > 0:
        return "tools"
    return "end"
        
    return "loop"

async def main():
    parser = argparse.ArgumentParser(description="Run the Floor Plan Agent Workflow")
    parser.add_argument("prompt", help="The user's requirements for the floor plan")
    args = parser.parse_args()
    
    print("Starting MCP Server Connection...")
    # Point this to your FastMCP server file
    # Use absolute path to ensure it works from any working directory
    server_script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../onyx-mcp-server/server.py"))
    mcp_manager = MCPToolManager(server_script_path=server_script_path) 
    
    try:
        # 1. Connect to FastMCP and get LangChain tools
        langchain_tools = await mcp_manager.connect_and_get_tools()
        
        # 2. Inject tools into the agents.py namespace
        agents.GLOBAL_MCP_TOOLS = langchain_tools
        print(f"Loaded {len(langchain_tools)} tools from FastMCP.")

        # 3. Build the LangGraph
        workflow = StateGraph(AgentState)

        workflow.add_node("analyst", analyst_node)
        workflow.add_node("architect", architect_node)
        workflow.add_node("builder", builder_node)
        workflow.add_node("tool_executor", ToolNode(langchain_tools)) 
        workflow.add_node("reviewer", reviewer_node)
        
        # Reviewer specific tools
        reviewer_tools = [t for t in langchain_tools if t.name in ['get_state', 'get_floorplan_image']]
        workflow.add_node("reviewer_tool_executor", ToolNode(reviewer_tools)) 

        # Budget specific tools
        budget_tools = [t for t in langchain_tools if t.name in ['get_area', 'get_perimeter', 'get_state', 'get_floorplan_image']]
        workflow.add_node("budget", budget_node)
        workflow.add_node("budget_tool_executor", ToolNode(budget_tools)) 

        workflow.set_entry_point("analyst")
        workflow.add_edge("analyst", "architect")
        workflow.add_edge("architect", "builder")

        workflow.add_conditional_edges("builder", tools_condition, {"tools": "tool_executor", "__end__": "reviewer"})
        workflow.add_edge("tool_executor", "builder")
        workflow.add_edge("reviewer_tool_executor", "reviewer")

        workflow.add_conditional_edges("reviewer", reviewer_condition, {"tools": "reviewer_tool_executor", "budget": "budget", "loop": "architect"})

        # Budget edges
        workflow.add_conditional_edges("budget", budget_condition, {"tools": "budget_tool_executor", "end": END})
        workflow.add_edge("budget_tool_executor", "budget")

        app = workflow.compile()
        
        print(f"Starting workflow with input: {args.prompt}")
        inputs = {"messages": [HumanMessage(content=args.prompt)], "revision_count": 0}
        
        # 4. Stream the execution asynchronously
        async for event in app.astream(inputs):
            for key, value in event.items():
                print(f"\n--- Node: {key} ---")
                if "messages" in value:
                    for msg in value['messages']:
                        if isinstance(msg, AIMessage) and msg.tool_calls:
                            for tc in msg.tool_calls:
                                print(f"Tool Call: {tc['name']}")
                                print(f"  Inputs: {tc['args']}")
                        elif isinstance(msg, ToolMessage):
                            print(f"Tool Output ({msg.name}): {msg.content}")
                        elif msg.content:
                            print(f"Message: {msg.content}")
                if "design_plan" in value:
                    print("Design Plan updated.")
                if "requirements" in value:
                    print("Requirements updated.")

    except Exception as e:
        print(f"Error executing workflow: {e}")
    finally:
        # Ensure the FastMCP subprocess is cleanly killed when done
        print("Shutting down MCP Server...")
        await mcp_manager.close()

if __name__ == "__main__":
    asyncio.run(main())