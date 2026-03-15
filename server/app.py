from flask import Flask, request, jsonify
from flask_cors import CORS
from cad_manager import CadManager
import os

app = Flask(__name__)
CORS(app)
cad = CadManager()

@app.route('/health', methods=['GET'])
def health():
    connected, message = cad.connect()
    return jsonify({
        "status": "ok", 
        "cad_connected": connected, 
        "message": message if not connected else "AutoCAD Connected"
    })

@app.route('/load-tools', methods=['POST'])
def load_tools():
    # Load the onyx_tools.lsp file
    # Assumes lisp folder is sibling to server folder
    lisp_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '../lisp/onyx_tools.lsp'))
    if not os.path.exists(lisp_path):
        return jsonify({"error": f"LISP file not found at {lisp_path}"}), 404
        
    result = cad.load_lisp(lisp_path)
    return jsonify({"result": result, "path": lisp_path})

def format_lisp_point(pt):
    # Expects pt as [x, y] or [x, y, z]
    # Returns string "(list x y z)" (z=0 if missing)
    x = pt[0]
    y = pt[1]
    z = pt[2] if len(pt) > 2 else 0.0
    return f"(list {x} {y} {z})"

@app.route('/create-wall', methods=['POST'])
def create_wall():
    # Payload: { p1: [x,y], p2: [x,y], width: float }
    data = request.json
    try:
        p1 = format_lisp_point(data['p1'])
        p2 = format_lisp_point(data['p2'])
        width = data['width']
        
        cmd = f'(onyx:create_wall {p1} {p2} {width})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/create-room', methods=['POST'])
def create_room():
    # Payload: { p1: [x,y], p2: [x,y], width: float }
    data = request.json
    try:
        p1 = format_lisp_point(data['p1'])
        p2 = format_lisp_point(data['p2'])
        width = data.get('width', 10.0) # Default to 10.0 if not provided
        
        cmd = f'(onyx:create_room {p1} {p2} {width})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/insert-door', methods=['POST'])
def insert_door():
    # Payload: { p1: [x,y], p2: [x,y], side: [x,y] }
    data = request.json
    try:
        p1 = format_lisp_point(data['p1'])
        p2 = format_lisp_point(data['p2'])
        side = format_lisp_point(data['side'])
        
        cmd = f'(onyx:insert_door {p1} {p2} {side})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/insert-window', methods=['POST'])
def insert_window():
    # Payload: { p1: [x,y], p2: [x,y], width: float }
    data = request.json
    try:
        p1 = format_lisp_point(data['p1'])
        p2 = format_lisp_point(data['p2'])
        width = data['width']
        
        cmd = f'(onyx:insert_window {p1} {p2} {width})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/place-furniture', methods=['POST'])
def place_furniture():
    # Payload: { block_name: str, position: [x,y], rotation: float }
    data = request.json
    try:
        block_name = data['block_name']
        position = format_lisp_point(data['position'])
        rotation = data.get('rotation', 0.0)
        
        cmd = f'(onyx:place_furniture "{block_name}" {position} {rotation})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/create-annotation', methods=['POST'])
def create_annotation():
    # Payload: { point: [x,y], text: str, height: float, rotation: float }
    data = request.json
    try:
        point = format_lisp_point(data['point'])
        text = data['text']
        height = data.get('height', 5.0)
        rotation = data.get('rotation', 0.0)
        
        # Escape quotes in text if needed, simple replacement for now
        text = text.replace('"', '\\"')
        
        cmd = f'(onyx:create_annotation {point} "{text}" {height} {rotation})'
        result = cad.send_command(cmd)
        return jsonify({"command": cmd, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route('/extrude-3d', methods=['POST'])
def extrude_3d():
    """
    Extrudes the 2D floor plan into a 3D floor plan.
    Walls become 3D solids with the specified height, and windows become holes.
    Then exports the 3D model as an STL file for the frontend to visualize.
    
    Args:
        wall_height: The height of the 3D walls (default 100.0).
    """
    data = request.json
    wall_height = data.get('wall_height', 100.0)
    
    # Define paths to save the STL to the frontend's public directory
    frontned_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../frontned'))
    public_dir = os.path.join(frontned_dir, 'public')
    if not os.path.exists(public_dir):
        os.makedirs(public_dir)
        
    stl_filename = "model.stl"
    stl_path = os.path.join(public_dir, stl_filename).replace('\\', '/')
    
    # Remove existing STL to avoid AutoCAD overwrite prompt issues
    if os.path.exists(stl_path):
        try:
            os.remove(stl_path)
        except Exception as e:
            print(f"Could not remove existing STL: {e}")
            
    try:
        # Combine the Lisp commands into one to ensure sequential execution
        cmd = f'(onyx:extrude_3d {wall_height}) (onyx:export_stl "{stl_path}")'
        result = cad.send_command(cmd)
        
        return jsonify({
            "command": cmd, 
            "result": result,
            "stl_url": f"/{stl_filename}"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 400

if __name__ == '__main__':
    # Try to connect on startup
    cad.connect()
    app.run(port=5001)
