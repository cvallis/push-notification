"""Local co-op relay for testing. Same protocol as src/handler.py, kept in memory.

    pip install websockets
    python dev_server.py            # ws://localhost:8765
Then set wsUrl in web/config.js to ws://localhost:8765 (or ws://<your-lan-ip>:8765 for a phone).
"""
import asyncio
import itertools
import json
import re

import websockets

ROOM_RE = re.compile(r"^[A-Z0-9]{4}$")
rooms = {}  # room -> {cid: (ws, role)}
meta = {}  # cid -> (room, role)
ids = itertools.count(1)


async def post(ws, obj):
    try:
        await ws.send(json.dumps(obj))
    except websockets.ConnectionClosed:
        pass


async def handle(ws):
    cid = f"c{next(ids)}"
    try:
        async for raw in ws:
            try:
                body = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(body, dict):
                continue
            if body.get("a") == "join" and cid not in meta:
                room, role = str(body.get("room", "")).upper(), body.get("role")
                if not ROOM_RE.match(room) or role not in ("host", "guest"):
                    await post(ws, {"t": "error"})
                    continue
                members = rooms.get(room, {})
                if role == "host" and members:
                    await post(ws, {"t": "taken"})
                    continue
                if role == "guest":
                    if not any(r == "host" for _, r in members.values()):
                        await post(ws, {"t": "nohost"})
                        continue
                    if len(members) >= 2:
                        await post(ws, {"t": "full"})
                        continue
                peers = [{"id": k, "role": r} for k, (_, r) in members.items()]
                rooms.setdefault(room, {})[cid] = (ws, role)
                meta[cid] = (room, role)
                await post(ws, {"t": "joined", "id": cid, "peers": peers})
                for k, (w, _) in members.items():
                    await post(w, {"t": "peer", "ev": "join", "id": cid, "role": role})
            elif body.get("a") == "send" and cid in meta and isinstance(body.get("data"), dict):
                room, _ = meta[cid]
                for k, (w, _) in rooms.get(room, {}).items():
                    if k != cid:
                        await post(w, {"t": "msg", "from": cid, "data": body["data"]})
    finally:
        if cid in meta:
            room, role = meta.pop(cid)
            members = rooms.get(room, {})
            members.pop(cid, None)
            for w, _ in list(members.values()):
                await post(w, {"t": "peer", "ev": "leave", "id": cid, "role": role})
            if not members:
                rooms.pop(room, None)


async def main():
    async with websockets.serve(handle, "0.0.0.0", 8765):
        print("Push Notification relay on ws://0.0.0.0:8765")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
