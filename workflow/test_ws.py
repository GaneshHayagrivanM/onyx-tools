import asyncio
import websockets
import json

async def test():
    async with websockets.connect('ws://localhost:8000/ws/workflow') as ws:
        await ws.send(json.dumps({'prompt': '1 bed 1 bath'}))
        print("Sent prompt")
        try:
            while True:
                msg = await ws.recv()
                print(f"Recv: {msg}")
        except websockets.exceptions.ConnectionClosed:
            print("Connection closed")

asyncio.run(test())
