# Onyx MCP Server

This directory contains a FastMCP server that exposes AutoCAD functionality to LLMs.

## Prerequisites

- Python 3.10+
- AutoCAD running on the same machine (for COM connection)

## Installation

1. Create a virtual environment (optional but recommended):
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Server

Make sure AutoCAD is running and a document is open.

```bash
# Run with fastmcp dev for development (auto-reload)
fastmcp dev server.py

# Or run directly
python server.py
```

## Tools

- `create_wall`: Create a wall between two points.
- `create_room`: Create a rectangular room.
- `insert_door`: Insert a door.
- `insert_window`: Insert a window.
- `place_furniture`: Place a block.
- `create_annotation`: Create text.
- `load_onxy_lisp_tools`: Load required Lisp routines.
