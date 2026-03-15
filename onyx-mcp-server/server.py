from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from mcp.types import ImageContent
from cad_manager import CadManager
import os
import json
import tempfile
import time
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union, linemerge

# Initialize FastMCP
mcp = FastMCP("Onyx AutoCAD Integration")
cad = CadManager()

def format_lisp_point(pt: list[float]) -> str:
    """Helper to format a python list [x, y, z] into a Lisp list string (list x y z)"""
    x = pt[0]
    y = pt[1]
    z = pt[2] if len(pt) > 2 else 0.0
    return f"(list {x} {y} {z})"

@mcp.tool()
def load_onxy_lisp_tools() -> str:
    """
    Loads the standard Onyx Lisp tools into the active AutoCAD document.
    Must be called before using other tools if the Lisp functions are not yet loaded.
    """
    # Assumes lisp folder is at ../lisp relative to this file
    lisp_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../lisp/onyx_tools.lsp'))
    if not os.path.exists(lisp_path):
        return f"Error: LISP file not found at {lisp_path}"
        
    result = cad.load_lisp(lisp_path)
    return f"Result: {result}. Loaded from {lisp_path}"

@mcp.tool()
def create_wall(start_point: list[float], end_point: list[float], width: float) -> str:
    """
    Creates a wall in AutoCAD between two points with a specified width.
    
    Args:
        start_point: [x, y] coordinates of the start of the wall.
        end_point: [x, y] coordinates of the end of the wall.
        width: Thickness of the wall.
    """
    try:
        p1 = format_lisp_point(start_point)
        p2 = format_lisp_point(end_point)
        
        cmd = f'(onyx:create_wall {p1} {p2} {width})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error creating wall: {str(e)}"

@mcp.tool()
def create_room(corner1: list[float], corner2: list[float], wall_width: float = 2.0, door_side: str = "none", door_width: float = 30.0) -> str:
    """
    Creates a rectangular room defined by two opposite corners, optionally with a door.
    
    Args:
        corner1: [x, y] coordinates of the first corner.
        corner2: [x, y] coordinates of the opposite corner.
        wall_width: Thickness of the walls (default 2.0).
        door_side: Side to place the door ("top", "bottom", "left", "right", "none"). Default "none".
        door_width: Width of the door opening (default 30.0).
    """
    try:
        p1 = format_lisp_point(corner1)
        p2 = format_lisp_point(corner2)
        
        # Ensure door_side is a valid string for Lisp (avoid quotes issues if empty)
        d_side = door_side.lower() if door_side else "none"
        
        cmd = f'(onyx:create_room {p1} {p2} {wall_width} "{d_side}" {door_width})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error creating room: {str(e)}"

@mcp.tool()
def insert_door(hinge_point: list[float], latch_point: list[float], swing_direction_point: list[float]) -> str:
    """
    Inserts a door into a wall.
    
    Args:
        hinge_point: [x, y] coordinates where the door hinges.
        latch_point: [x, y] coordinates where the door latches (determines width).
        swing_direction_point: [x, y] point indicating the side the door swings towards.
    """
    try:
        p1 = format_lisp_point(hinge_point)
        p2 = format_lisp_point(latch_point)
        side = format_lisp_point(swing_direction_point)
        
        cmd = f'(onyx:insert_door {p1} {p2} {side})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error inserting door: {str(e)}"

@mcp.tool()
def insert_window(start_point: list[float], end_point: list[float], width: float) -> str:
    """
    Inserts a window into a wall.
    
    Args:
        start_point: [x, y] coordinates of one side of the window.
        end_point: [x, y] coordinates of the other side of the window.
        width: Thickness of the window frame/wall.
    """
    try:
        p1 = format_lisp_point(start_point)
        p2 = format_lisp_point(end_point)
        
        cmd = f'(onyx:insert_window {p1} {p2} {width})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error inserting window: {str(e)}"

@mcp.tool()
def place_furniture(block_name: str, position: list[float], rotation: float = 0.0) -> str:
    """
    Places a furniture block at a specific position.
    
    Args:
        block_name: Name of the AutoCAD block to insert.
        position: [x, y] coordinates for the insertion point.
        rotation: Rotation angle in degrees (default 0.0).
    """
    try:
        pos = format_lisp_point(position)
        
        cmd = f'(onyx:place_furniture "{block_name}" {pos} {rotation})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error placing furniture: {str(e)}"

@mcp.tool()
def create_annotation(point: list[float], text: str, height: float = 5.0, rotation: float = 0.0) -> str:
    """
    Creates a text annotation at a specific point.
    
    Args:
        point: [x, y] coordinates for the text insertion.
        text: The text content to display.
        height: Text height (default 5.0).
        rotation: Text rotation angle in degrees (default 0.0).
    """
    try:
        pt = format_lisp_point(point)
        # Simple escape for quotes
        safe_text = text.replace('"', '\\"')
        
        cmd = f'(onyx:create_annotation {pt} "{safe_text}" {height} {rotation})'
        return cad.send_command(cmd)
    except Exception as e:
        return f"Error creating annotation: {str(e)}"

@mcp.tool()
def get_floorplan_image() -> ImageContent:
    """
    Captures the current AutoCAD drawing as an image and returns it.
    """
    # Create a temporary file path
    # We handle the file creation/deletion manually
    fd, temp_path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    
    try:
        # Save the drawing to the temporary file
        success = cad.save_current_drawing(temp_path)
        
        if success and os.path.exists(temp_path):
            # Read the image data
            with open(temp_path, "rb") as f:
                image_data = f.read()
                
            return Image(data=image_data, format="png")
        else:
            return "Error: Failed to save drawing as image."
            
    except Exception as e:
        return f"Error getting floorplan image: {str(e)}"
    finally:
        # Clean up
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except:
            pass

def _get_state_impl() -> str:
    """
    Retrieves the current state of the floorplan, including bounds and entities.
    Returns a JSON string with 'bounds' and 'entities'.
    """
    try:
        # Create a temporary file path
        # We handle the file creation/deletion manually to ensure Lisp can write to it
        fd, temp_path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        
        # Prepare path for Lisp (use forward slashes for safety in AutoLISP)
        lisp_path = temp_path.replace("\\", "/")
        
        cmd = f'(onyx:refresh_state "{lisp_path}")'
        cad.send_command(cmd)
        
        # Wait for file to be written (simple polling)
        # In a real async environment we might want something better, but for single-user local tool:
        max_retries = 20
        data = None
        
        for _ in range(max_retries):
            time.sleep(0.1)
            try:
                if os.path.exists(temp_path) and os.path.getsize(temp_path) > 0:
                     with open(temp_path, 'r') as f:
                        content = f.read()
                        # Try to parse checks if writing is complete
                        data = json.loads(content)
                        break
            except json.JSONDecodeError:
                continue
            except Exception:
                continue
                
        # Clean up
        try:
            os.remove(temp_path)
        except:
            pass
            
        if data is None:
             return "Error: Timeout waiting for AutoCAD state or invalid JSON received."

        return json.dumps(data)
    except Exception as e:
        return f"Error getting state: {str(e)}"

@mcp.tool()
def get_state() -> str:
    """
    Retrieves the current state of the floorplan, including bounds and entities.
    Returns a JSON string with 'bounds' and 'entities'.
    """
    return _get_state_impl()

# @mcp.tool()
# def extrude_3d(wall_height: float = 100.0) -> str:
#     """
#     Extrudes the 2D floor plan into a 3D floor plan.
#     Walls become 3D solids with the specified height, and windows become holes.
    
#     Args:
#         wall_height: The height of the 3D walls (default 100.0).
#     """
#     try:
#         cmd = f'(onyx:extrude_3d {wall_height})'
#         return cad.send_command(cmd)
#     except Exception as e:
#         return f"Error extruding 3D: {str(e)}"

@mcp.tool()
def get_area() -> str:
    """
    Returns the exact area of the geometric union of the floor plan.
    """
    state_json = _get_state_impl()
    if state_json.startswith("Error"):
        return state_json
    
    try:
        state = json.loads(state_json)
    except Exception as e:
        return f"Error parsing state JSON: {str(e)}"
        
    room_lines = []
    for ent in state.get("entities", []):
         if ent.get("type") in ("wall", "window") and ent.get("start") and ent.get("end"):
             room_lines.append(LineString([ent["start"][:2], ent["end"][:2]]))
             
    if not room_lines:
        return "0.0"
        
    merged = linemerge(room_lines)
    geoms = merged.geoms if hasattr(merged, 'geoms') else [merged]
    
    closed_lines = list(room_lines)
    endpoints = []
    for geom in geoms:
         coords = list(geom.coords)
         if coords[0] != coords[-1]:
             endpoints.append(coords[0])
             endpoints.append(coords[-1])
             
    while len(endpoints) >= 2:
        p1 = endpoints.pop(0)
        closest_idx = min(range(len(endpoints)), key=lambda i: ((endpoints[i][0]-p1[0])**2 + (endpoints[i][1]-p1[1])**2))
        p2 = endpoints.pop(closest_idx)
        closed_lines.append(LineString([p1, p2]))
             
    polys = list(polygonize(linemerge(closed_lines)))
    if not polys:
        return "0.0"
        
    union_poly = unary_union(polys)
    return str(union_poly.area)

@mcp.tool()
def get_perimeter(outline: bool) -> str:
    """
    Returns the perimeter of the floor plan.
    If outline is True, returns only the outer boundary perimeter.
    If outline is False, returns the total perimeter of all rooms.
    Excludes the distance of windows correctly, and doors naturally since they break the walls.
    """
    state_json = _get_state_impl()
    if state_json.startswith("Error"):
        return state_json
    
    try:
        state = json.loads(state_json)
    except Exception as e:
        return f"Error parsing state JSON: {str(e)}"
        
    room_lines = []
    window_lines = []
    for ent in state.get("entities", []):
         if ent.get("start") and ent.get("end"):
             line = LineString([ent["start"][:2], ent["end"][:2]])
             if ent.get("type") == "wall":
                 room_lines.append(line)
             elif ent.get("type") == "window":
                 # In CAD, Windows consist of multiple lines, the one overlapping the wall connects start to end
                 window_lines.append(line)
                 room_lines.append(line) # Add windows to room_lines as well to ensure boundary is closed
             # Doors are ignored; we will connect gaps later to avoid invalid lines
    if not room_lines:
        return "0.0"
        
    room_union = unary_union(room_lines)
    window_union = unary_union(window_lines) if window_lines else LineString()
    
    # Subtract windows from the overall physical walls
    room_minus_windows = room_union.difference(window_union)
    
    if outline:
        # Reconstruct the outer boundary
        merged = linemerge(room_lines)
        geoms = merged.geoms if hasattr(merged, 'geoms') else [merged]
        closed_lines = list(room_lines)
        endpoints = []
        for geom in geoms:
             coords = list(geom.coords)
             if coords[0] != coords[-1]:
                 endpoints.append(coords[0])
                 endpoints.append(coords[-1])
                 
        while len(endpoints) >= 2:
            p1 = endpoints.pop(0)
            closest_idx = min(range(len(endpoints)), key=lambda i: ((endpoints[i][0]-p1[0])**2 + (endpoints[i][1]-p1[1])**2))
            p2 = endpoints.pop(closest_idx)
            closed_lines.append(LineString([p1, p2]))
                 
        polys = list(polygonize(linemerge(closed_lines)))
        if not polys:
            return "0.0"
            
        union_poly = unary_union(polys)
        
        # Intersect the physical walls (minus windows) with a slightly buffered exterior shell 
        # to robustly extract only the exterior wall lengths
        exterior_shell = union_poly.exterior.buffer(0.01)
        outline_segments = room_minus_windows.intersection(exterior_shell)
        return str(outline_segments.length)
    else:
        # Total perimeter length
        return str(room_minus_windows.length)

if __name__ == "__main__":
    # Attempt to connect on startup to verify AutoCAD availability
    cad.connect()
    mcp.run()
