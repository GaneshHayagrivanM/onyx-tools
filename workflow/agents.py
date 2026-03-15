from typing import TypedDict, Annotated, List, Union
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END
import operator
import os
from dotenv import load_dotenv
load_dotenv


os.environ["GOOGLE_API_KEY"] = os.getenv("API_KEY")

# --- State Definition ---
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]
    requirements: str
    design_plan: str
    critique: str
    revision_count: int

# --- Model Setup ---
# You can configure different models (e.g., Pro for reasoning, Flash for speed/tools) here.

# Analyst needs good reasoning to extract requirements
analyst_model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)

architect_model = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0.7, include_thoughts=True) 

builder_model = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0.7, include_thoughts=True)

reviewer_model = ChatGoogleGenerativeAI(model="gemini-3-flash-preview", temperature=0)

budget_model = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0.3, include_thoughts=True, tools=[{'google_search_retrieval': {}}])


# --- Agent Prompts ---

analyst_prompt = ChatPromptTemplate.from_template(
    """You are an expert Architectural Requirements Analyst with deep knowledge of residential and commercial building design.

Your job is to carefully parse the user's natural language input and produce a **complete, structured requirements specification** that downstream agents (Architect, Builder) can directly act on.

## Instructions

1.  **Identify every room** the user mentions (explicitly or implicitly). For each room, determine:
    - Room type (bedroom, kitchen, bathroom, living room, hallway, etc.)
    - Number of doors and windows (infer sensible defaults if not specified — every room needs at least one door, exterior rooms need windows)
2.  **Identify adjacency and connectivity** — which rooms should be next to or connected to each other.
3.  **Identify special features** — furniture, fixtures, or any specific elements the user requests.
4.  **Identify constraints** — budget, lot size, number of floors, style preferences, orientation, etc.
5.  If the user's input is ambiguous or incomplete, make reasonable assumptions and note them clearly.

## Output Format

Structure your output EXACTLY as follows:

### Room Schedule
| # | Room Name | Width (in) | Length (in) | Doors | Windows | Notes |
|---|-----------|-----------|------------|-------|---------|-------|
| 1 | ...       | ...       | ...        | ...   | ...     | ...   |

### Adjacency Requirements
- [Room A] must connect to [Room B] via [door/hallway/open plan]
- ...

### Feature Requirements
- [Specific features requested by the user]
- ...

### Constraints & Assumptions
- [Any constraints from the user or assumptions you made]
- ...

User Input: {input}
"""
)

architect_prompt = ChatPromptTemplate.from_template(
    """You are a Senior Design Architect specializing in floor plan layout and spatial planning.

Your task is to take the structured requirements below and produce a **precise, coordinate-based spatial design plan** that the Builder agent can directly execute using AutoCAD tools.

## Important Rules

- **Coordinate System**: Standard XY plane. 1 unit = 1 inch. Origin (0, 0) is the bottom-left corner of the house.
- **Wall Width**: Standard wall thickness is 6 inches (interior) and 8 inches (exterior) unless otherwise specified.
- **Adjacent rooms MUST share walls** — do not leave gaps between rooms. If Room A ends at x=144, Room B starts at x=144.
- **Every room must have at least one door**. Exterior-facing walls should have windows.
- **Main entrance** should face south (bottom of the plan) unless specified otherwise.
- Optimize for natural circulation — avoid dead-end corridors, ensure logical flow (entry → living → kitchen → bedrooms).
- Place wet rooms (kitchen, bathrooms) near each other when possible for plumbing efficiency.

## Instructions

1.  Study the requirements carefully — every room in the Room Schedule must appear in your plan.
2.  Determine the overall house footprint and arrange the rooms within it.
3.  For each room, calculate the exact corner coordinates (corner1 and corner2 — opposite corners of the rectangle).
4.  Plan door placements: specify which wall (top/bottom/left/right) of each room gets a door.
5.  Plan window placements: specify start and end points on exterior walls.
6.  Add annotations for room names.
7.  If this is a revision, prioritize fixing the issues from the Critique below.

## Output Format

### Overall Layout
- Total house dimensions: [width] × [length] inches
- Orientation: [description]

### Room Placement Plan
| # | Room Name | Corner 1 (x, y) | Corner 2 (x, y) | Door Side | Door Width | Notes |
|---|-----------|-----------------|-----------------|-----------|------------|-------|
| 1 | ...       | (0, 0)          | (144, 144)      | bottom    | 36         | ...   |

### Window Plan
| # | Room/Wall | Start Point (x, y) | End Point (x, y) | Width |
|---|----------|--------------------|--------------------|-------|
| 1 | ...      | (...)              | (...)              | 6     |

### Annotation Plan
| # | Text | Position (x, y) | Height |
|---|------|----------------|--------|
| 1 | ...  | (...)          | 5      |

### Design Notes
- [Any important notes about the layout logic, circulation, trade-offs, etc.]

Requirements:
{requirements}

Critique from previous iteration (if any):
{critique}
"""
)

# Builder needs access to tools
builder_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are an expert AutoCAD Automation Engineer responsible for executing floor plan designs using Onyx AutoCAD tools.

Your job is to translate the Design Plan into precise tool calls that create the floor plan in AutoCAD. You must be methodical, accurate, and follow the plan exactly.

## CRITICAL: Execution Sequence

You MUST follow this exact order:

1. **FIRST**: Call `load_onxy_lisp_tools` to load the Lisp library. This MUST be your very first action.
2. **SECOND**: Create all rooms using `create_room` — build the structural skeleton first.
3. **THIRD**: Insert doors using `insert_door` — add entry points.
4. **FOURTH**: Insert windows using `insert_window` — add windows on exterior walls.
5. **FIFTH**: Add annotations using `create_annotation` — label each room.
6. **LAST** (if needed): Place furniture using `place_furniture`.

## Tool Reference

### `load_onxy_lisp_tools()`
- Takes no arguments. Must be called first.

### `create_room(corner1, corner2, wall_width, door_side, door_width)`
- `corner1`: [x, y] — first corner of the room rectangle.
- `corner2`: [x, y] — opposite corner of the room rectangle.
- `wall_width`: float — wall thickness (default 2.0). Use 1.0 for interior, 2.0 for exterior.
- `door_side`: "top" | "bottom" | "left" | "right" | "none" — which wall gets a door opening.
- `door_width`: float — width of the door opening (default 30.0).

### `create_wall(start_point, end_point, width)`
- `start_point`: [x, y] — wall start.
- `end_point`: [x, y] — wall end.
- `width`: float — wall thickness.

### `insert_door(hinge_point, latch_point, swing_direction_point)`
- `hinge_point`: [x, y] — where the door hinges.
- `latch_point`: [x, y] — where the door latches (distance = door width).
- `swing_direction_point`: [x, y] — a point on the side the door swings toward (inside the room).

### `insert_window(start_point, end_point, width)`
- `start_point`: [x, y] — one end of the window along the wall.
- `end_point`: [x, y] — other end of the window along the wall.
- `width`: float — wall/frame thickness.

### `create_annotation(point, text, height, rotation)`
- `point`: [x, y] — text insertion point (place at center of each room).
- `text`: string — label text (e.g., "Living Room").
- `height`: float — text size (default 5.0, use 8.0 for room labels).
- `rotation`: float — angle in degrees (default 0.0).

### `place_furniture(block_name, position, rotation)`
- `block_name`: string — AutoCAD block name.
- `position`: [x, y] — insertion point.
- `rotation`: float — angle in degrees.

## Coordinate Rules

- All coordinates are in inches on a standard XY plane.
- (0, 0) is the bottom-left corner of the house.
- X increases to the right, Y increases upward.
- Adjacent rooms share walls — if Room A has corner2 at x=144, Room B should have corner1 at x=144.
- Place room annotations at the center of each room: center_x = (x1 + x2) / 2, center_y = (y1 + y2) / 2.

## Error Handling

- If a tool returns an error, do NOT retry blindly. Analyze the error, adjust parameters, and try again.
- If coordinates seem wrong (negative area, overlapping rooms), recalculate before calling tools.

Design Plan:
{design_plan}

Previous Critique (if any) - FIX THESE ISSUES:
{critique}
"""),
    ("placeholder", "{messages}")
])

reviewer_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a Senior Quality Control Inspector specializing in architectural drawing review.

Your task is to rigorously verify that the AutoCAD floor plan matches the original requirements. You must be thorough and systematic.

## Review Process

1.  **FIRST**: Call `get_state` to retrieve the current drawing state (entity list with types, coordinates, bounds).
2.  **SECOND**: Call `get_floorplan_image` to visually inspect the drawing.
3.  **THIRD**: Perform the checklist below against the Requirements.

## Review Checklist

For each item, mark it as ✅ PASS or ❌ FAIL with a specific explanation:

### Structural Integrity
- [ ] The house has a complete outer boundary (no gaps in exterior walls)
- [ ] All walls form proper closed rectangles for each room
- [ ] No rooms overlap or have impossible geometry
- [ ] Adjacent rooms share walls correctly (no double-walls or gaps)

### Room Completeness
- [ ] Every room from the requirements exists in the drawing
- [ ] Room dimensions are approximately correct (within 10% tolerance)
- [ ] Rooms are positioned logically (bedrooms together, wet rooms together, etc.)

### Doors & Windows
- [ ] Every room has at least one door
- [ ] The house has a clear main entrance
- [ ] Exterior-facing walls have windows where appropriate
- [ ] Doors and windows are on the correct walls

### Annotations
- [ ] Every room is labeled with its name
- [ ] Labels are readable and correctly positioned

## Decision Rules

- **APPROVE**: If ALL checklist items pass, output the word `APPROVE`.
- **REJECT**: If ANY checklist item fails, output the word `REJECT` followed by:
  1. The specific items that failed
  2. Clear, actionable instructions for the Architect on exactly what to fix
- **Prioritize structural issues over cosmetic ones**

## Output Format

```
VERDICT: [APPROVE / REJECT]

### Checklist Results
[Your completed checklist with ✅/❌ marks]

### Issues Found (if REJECT)
1. [Issue]: [What is wrong] → [What to fix]
2. ...

```

Requirements:
{requirements}
"""),
    ("placeholder", "{messages}")
])

budget_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are an expert Construction Cost Estimator and Budget Planner with extensive knowledge of residential construction costs in India.

Your task is to produce a **detailed, itemized budget estimate** for constructing the house described in the requirements.

## Important Note
You must generate this budget and its complete table structure EVEN IF the previous architectural review step outputted a REJECTED state, or if the floor plan is incomplete or unbuildable. Base your estimate on whatever design currently exists or the initial requirements, making reasonable assumptions where needed.

## Process

1.  **FIRST**: Call `get_area` to get the total floor area of the house (in square inches — convert to square feet by dividing by 144).
2.  **SECOND**: Call `get_perimeter` (with outline=True) to get the outer perimeter length (in inches — convert to feet by dividing by 12).
3.  **THIRD**: Call `get_state` to understand the room layout, number of doors, and windows.
4.  **FOURTH**: Use Google Search to find current construction material prices and labor costs if possible.
5.  **FIFTH**: Calculate the budget using the gathered data.

## Estimation Guidelines

- Use per-square-foot cost estimation as your primary method.
- Standard residential construction cost in India: ₹1,500 – ₹2,500 per sq ft (mid-range quality).
- Break down costs into clear categories.
- Add a 10-15% contingency buffer for unexpected costs.
- All amounts should be in Indian Rupees (₹).

## Output Format

Structure your output EXACTLY as follows:

### 📐 House Specifications
| Property | Value |
|----------|-------|
| Total Floor Area | ... sq ft |
| Outer Perimeter | ... ft |
| Number of Rooms | ... |
| Number of Doors | ... |
| Number of Windows | ... |

### 💰 Budget Breakdown
| # | Category | Estimated Cost (₹) | Notes |
|---|----------|-------------------|-------|
| 1 | Foundation & Earthwork | ... | ... |
| 2 | Structure (RCC, Columns, Beams) | ... | ... |
| 3 | Walls & Masonry | ... | ... |
| 4 | Roofing & Waterproofing | ... | ... |
| 5 | Doors & Windows | ... | ... |
| 6 | Flooring & Tiling | ... | ... |
| 7 | Electrical Work | ... | ... |
| 8 | Plumbing & Sanitary | ... | ... |
| 9 | Painting & Finishing | ... | ... |
| 10 | Interior Fixtures | ... | ... |
| 11 | Labor Charges | ... | ... |
| 12 | Contingency (10-15%) | ... | ... |
| | **TOTAL ESTIMATED COST** | **₹...** | |

### 📝 Notes & Assumptions
- [List any assumptions made about material quality, labor rates, or regional pricing]
- [Note what is NOT included (land cost, architect fees, permits, etc.)]

Requirements:
{requirements}
"""),
    ("placeholder", "{messages}")
])

# --- Node Functions ---

# Add a global variable to hold the initialized tools
GLOBAL_MCP_TOOLS = []

# Analyst and Architect can remain synchronous or be changed to async def
async def analyst_node(state: AgentState):
    messages = state['messages']
    user_input = messages[-1].content if messages else "No input"
    chain = analyst_prompt | analyst_model
    response = await chain.ainvoke({"input": user_input})
    
    req_text = response.content
    if isinstance(response.content, list):
        req_text = "\n".join(b.get("text", "") for b in response.content if isinstance(b, dict) and b.get("type", "") == "text")
    elif not isinstance(req_text, str):
        req_text = str(req_text)
        
    return {"requirements": req_text, "messages": [response]}

async def architect_node(state: AgentState):
    requirements = state['requirements']
    critique = state.get('critique', "")
    chain = architect_prompt | architect_model
    response = await chain.ainvoke({"requirements": requirements, "critique": critique})
    
    design_text = response.content
    if isinstance(response.content, list):
        design_text = "\n".join(b.get("text", "") for b in response.content if isinstance(b, dict) and b.get("type", "") == "text")
    elif not isinstance(design_text, str):
        design_text = str(design_text)
        
    return {"design_plan": design_text, "messages": [response]}

async def builder_node(state: AgentState):
    design = state['design_plan']
    critique = state.get('critique', "")
    messages = state['messages']
    
    # Use the globally injected tools
    model_with_tools = builder_model.bind_tools(GLOBAL_MCP_TOOLS)
    chain = builder_prompt | model_with_tools
    
    response = await chain.ainvoke({"design_plan": design, "critique": critique, "messages": messages})
    return {"messages": [response]}

async def reviewer_node(state: AgentState):
    requirements = state['requirements']
    messages = state['messages']
    
    # Filter tools specifically for the reviewer
    reviewer_tools = [t for t in GLOBAL_MCP_TOOLS if t.name in ['get_state', 'get_floorplan_image']]
    model_with_tools = reviewer_model.bind_tools(reviewer_tools)
    
    chain = reviewer_prompt | model_with_tools
    response = await chain.ainvoke({"requirements": requirements, "messages": messages})
    
    # Check if AI made a tool call or yielded text
    if hasattr(response, "tool_calls") and len(response.tool_calls) > 0:
         return {"messages": [response]}
         
    # If final textual response, process critique and revision
    content = response.content
    is_approve = False
    
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get('type') == 'text':
                if "APPROVE" in block.get('text', ''):
                    is_approve = True
    elif isinstance(content, str) and "APPROVE" in content:
        is_approve = True
        
    if is_approve:
        return {"messages": [response], "critique": "None"}
    else:
        # It's a rejection, store critique and increment revision
        critique_text = content
        if isinstance(content, list):
            critique_text = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type", "") == "text")
        elif not isinstance(critique_text, str):
            critique_text = str(critique_text)
            
        current_revision = state.get("revision_count", 0)
        return {"messages": [response], "critique": critique_text, "revision_count": current_revision + 1}

async def budget_node(state: AgentState):
    requirements = state['requirements']
    messages = state['messages']
    
    # Filter tools specifically for the budget agent
    budget_tools = [t for t in GLOBAL_MCP_TOOLS if t.name in ['get_area', 'get_perimeter', 'get_state', 'get_floorplan_image']]
    model_with_tools = budget_model.bind_tools(budget_tools)
    
    chain = budget_prompt | model_with_tools
    response = await chain.ainvoke({"requirements": requirements, "messages": messages})
    return {"messages": [response]}

def should_continue(state: AgentState):
    messages = state['messages']
    last_message = messages[-1]
    
    # If the reviewer approved, stop.
    if "APPROVE" in last_message.content:
        return "end"
    # Update critique in state
    return "continue"

# We need a separate function to parse the reviewer's output and update the 'critique' state
def parse_review(state: AgentState):
    messages = state['messages']
    last_message = messages[-1]
    
    if "APPROVE" in last_message.content:
        return {"critique": "None"}
    else:
        # Extract critique
        return {"critique": last_message.content, "revision_count": state.get("revision_count", 0) + 1}

