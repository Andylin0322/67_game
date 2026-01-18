import os
import time
import asyncio
from uuid import uuid4
from typing import Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from PIL import Image
import imagehash
from find_67 import Find_67

detector = Find_67(use_gpu=False)
app = FastAPI()

# allow cross origin for prototype
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# serve static frontend at /app
app.mount("/app", StaticFiles(directory="static", html=True), name="frontend")

# persistent in-memory store (prototype)
rooms: Dict[str, Dict[str, Any]] = {}

RECONNECT_GRACE_SECONDS = 60
GAME_DURATION_SECONDS = 5 * 60  # 5 minutes game
PHASH_DUP_THRESHOLD = 6  # Hamming distance threshold for duplicate detection

UPLOAD_ROOT = os.path.join(os.path.dirname(__file__), "static", "uploads")
os.makedirs(UPLOAD_ROOT, exist_ok=True)

PERMANENT_SAVES_ROOT = os.path.join(os.path.dirname(__file__), "permanent_saves")
os.makedirs(PERMANENT_SAVES_ROOT, exist_ok=True)


def new_room():
    return {"host": None, "players": {}, "counter": 0, "game": None}
    # players: user_id -> {name, ready, ws, remove_task, score}


async def _safe_send(ws: WebSocket, payload: dict):
    try:
        await ws.send_json(payload)
    except Exception:
        pass


async def broadcast_state(room_id: str):
    """Send authoritative state (players array, game info) to all connected players."""
    room = rooms.get(room_id)
    if not room:
        return

    players_array = []
    for uid, pdata in room["players"].items():
        players_array.append({
            "id": uid,
            "name": pdata.get("name") or "Anonymous",
            "ready": bool(pdata.get("ready")),
            "isHost": uid == room.get("host"),
            "score": int(pdata.get("score", 0))
        })

    game_info = {"active": False}
    if room.get("game") and room["game"].get("active"):
        game_info = {
            "active": True,
            "end_ts": room["game"]["end_ts"],
            "accepted": [
                {"id": a["id"], "user_id": a["user_id"], "filename": a["filename"], "time": a["time"]}
                for a in room["game"].get("accepted", [])
            ]
        }

    payload = {
        "type": "state",
        "room_id": room_id,
        "counter": room["counter"],
        "players": players_array,
        "host": room.get("host"),
        "game": game_info
    }

    for uid, pdata in list(room["players"].items()):
        ws = pdata.get("ws")
        if ws is not None:
            await _safe_send(ws, payload)


async def _schedule_remove_player(room_id: str, user_id: str):
    """If a player disconnects unexpectedly, wait a grace period then remove them."""
    await asyncio.sleep(RECONNECT_GRACE_SECONDS)
    room = rooms.get(room_id)
    if not room:
        return
    player = room["players"].get(user_id)
    if not player:
        return
    if player.get("ws") is not None:
        return
    room["players"].pop(user_id, None)
    if room.get("host") == user_id:
        room["host"] = next(iter(room["players"].keys()), None)
    if not room["players"]:
        rooms.pop(room_id, None)
        return
    await broadcast_state(room_id)


def ensure_room_upload_dir(room_id: str) -> str:
    d = os.path.join(UPLOAD_ROOT, room_id)
    os.makedirs(d, exist_ok=True)
    return d


def compute_phash(path: str):
    with Image.open(path) as img:
        return imagehash.phash(img)


# -------------------------
# HTTP endpoints: create/join/leave
# -------------------------
@app.post("/create_room")
def create_room():
    room_id = str(uuid4())[:6].upper()
    rooms[room_id] = new_room()
    user_id = str(uuid4())
    rooms[room_id]["players"][user_id] = {"name": "", "ready": False, "ws": None, "remove_task": None, "score": 0}
    rooms[room_id]["host"] = user_id
    return {"room_id": room_id, "user_id": user_id}


@app.post("/join_room/{room_id}")
def join_room(room_id: str):
    if room_id not in rooms:
        raise HTTPException(status_code=404, detail="Room not found")
    user_id = str(uuid4())
    rooms[room_id]["players"][user_id] = {"name": "", "ready": False, "ws": None, "remove_task": None, "score": 0}
    return {"user_id": user_id}


@app.post("/leave_room/{room_id}/{user_id}")
def leave_room(room_id: str, user_id: str):
    if room_id not in rooms:
        raise HTTPException(status_code=404, detail="Room not found")
    room = rooms[room_id]
    player = room["players"].get(user_id)
    if player:
        task = player.get("remove_task")
        if task and not task.done():
            try:
                task.cancel()
            except Exception:
                pass
        if player.get("ws"):
            try:
                asyncio.create_task(player["ws"].close())
            except Exception:
                pass
    room["players"].pop(user_id, None)
    if room.get("host") == user_id:
        room["host"] = next(iter(room["players"].keys()), None)
    if not room["players"]:
        rooms.pop(room_id, None)
    else:
        asyncio.create_task(broadcast_state(room_id))
    return {"left": True}


# -------------------------
# Upload endpoint: client posts captured image; server runs OCR + duplicate check
# -------------------------
def calculate_score(count: int) -> int:
    """Quadratic scaling: 1=100, 2=400, 3=900, 4=1600"""
    if count <= 0: return 0
    return (count ** 2) * 100

@app.post("/upload/{room_id}/{user_id}")
async def upload_image(room_id: str, user_id: str, file: UploadFile = File(...)):
    # 1. Validation
    if room_id not in rooms:
        raise HTTPException(status_code=404, detail="Room not found")
    room = rooms[room_id]
    
    if user_id not in room["players"]:
        raise HTTPException(status_code=404, detail="Player not in room")

    if not room.get("game") or not room["game"].get("active"):
        return {"accepted": False, "reason": "Game not active"}

    # 2. Save File
    upload_dir = ensure_room_upload_dir(room_id)
    # Force .jpg extension for consistency in your directory
    fname = f"{int(time.time()*1000)}_{uuid4().hex[:8]}.jpg"
    dest = os.path.join(upload_dir, fname)
    
    contents = await file.read()
    with open(dest, "wb") as f:
        f.write(contents)

    # 3. Duplicate Check
    try:
        ph = compute_phash(dest)
        accepted_list = room["game"].get("accepted", [])
        for ex in accepted_list:
            ex_hash = imagehash.hex_to_hash(ex["phash_hex"])
            if (ph - ex_hash) <= PHASH_DUP_THRESHOLD:
                os.remove(dest) # Delete the duplicate immediately
                return {"accepted": False, "reason": "duplicate", "distance": int(ph - ex_hash)}
    except Exception as e:
        if os.path.exists(dest): os.remove(dest)
        return {"accepted": False, "reason": f"Invalid image: {str(e)}"}

    # 4. OCR Detection (Heavy Lifting)
    # This calls your Find_67 class which now returns an integer count
    count_found = detector.get_67_count(dest)

    if count_found > 0:
        points = calculate_score(count_found)
        
        # Save record for the 'accepted' history
        rec = {
            "id": str(uuid4()),
            "user_id": user_id,
            "filename": fname,
            "time": int(time.time()),
            "phash_hex": str(ph),
            "count": count_found,
            "points_awarded": points
        }
        room["game"].setdefault("accepted", []).append(rec)
        
        # Update player total score
        current_score = room["players"][user_id].get("score", 0)
        room["players"][user_id]["score"] = current_score + points

        # Inform everyone of the new score
        await broadcast_state(room_id)
        
        return {
            "accepted": True, 
            "count": count_found, 
            "points": points,
            "url": f"/app/uploads/{room_id}/{fname}"
        }
    else:
        # Failure: No 67 found. Delete to save space.
        if os.path.exists(dest):
            os.remove(dest)
        return {"accepted": False, "reason": "No '67' detected"}


# -------------------------
# WebSocket endpoint (lobby + game state messages)
# -------------------------
@app.websocket("/ws/{room_id}/{user_id}")
async def websocket_endpoint(ws: WebSocket, room_id: str, user_id: str):
    await ws.accept()

    # validate presence
    if room_id not in rooms or user_id not in rooms[room_id]["players"]:
        try:
            await ws.send_json({"type": "force_exit", "reason": "not_in_room"})
        except Exception:
            pass
        await ws.close()
        return

    room = rooms[room_id]
    player = room["players"][user_id]

    # cancel scheduled removal if any
    task = player.get("remove_task")
    if task and not task.done():
        try:
            task.cancel()
        except Exception:
            pass
        player["remove_task"] = None

    player["ws"] = ws

    # send current state immediately
    await broadcast_state(room_id)

    try:
        while True:
            data = await ws.receive_json()
            typ = data.get("type")

            if typ == "name_update":
                if player.get("ready"):
                    await _safe_send(ws, {"type": "error", "message": "Cannot change name while ready"})
                    continue
                new_name = (data.get("name") or "").strip()
                norm = new_name.lower()
                conflict = False
                for uid, pl in room["players"].items():
                    if uid == user_id:
                        continue
                    if (pl.get("name") or "").lower() == norm and norm != "":
                        conflict = True
                        break
                if conflict:
                    await _safe_send(ws, {"type": "error", "message": "Name already taken"})
                else:
                    player["name"] = new_name
                    await broadcast_state(room_id)

            elif typ == "ready":
                val = bool(data.get("value"))
                player["ready"] = val
                await broadcast_state(room_id)

            elif typ == "increment":
                room["counter"] += 1
                await broadcast_state(room_id)

            elif typ == "kick":
                if room.get("host") != user_id:
                    await _safe_send(ws, {"type": "error", "message": "Only host can kick"})
                    continue
                target_id = data.get("target")
                if not target_id or target_id not in room["players"]:
                    await _safe_send(ws, {"type": "error", "message": "Player not found"})
                    continue
                target = room["players"][target_id]
                ttask = target.get("remove_task")
                if ttask and not ttask.done():
                    try:
                        ttask.cancel()
                    except Exception:
                        pass
                tws = target.get("ws")
                if tws is not None:
                    try:
                        await tws.send_json({"type": "force_exit", "reason": "kicked"})
                    except Exception:
                        pass
                    try:
                        await tws.close()
                    except Exception:
                        pass
                room["players"].pop(target_id, None)
                if room.get("host") == target_id:
                    room["host"] = next(iter(room["players"].keys()), None)
                if not room["players"]:
                    rooms.pop(room_id, None)
                    return
                await broadcast_state(room_id)

            elif typ == "start":
                # only host can start; require all players ready
                if room.get("host") != user_id:
                    await _safe_send(ws, {"type": "error", "message": "Only host can start"})
                    continue
                if not room["players"]:
                    await _safe_send(ws, {"type": "error", "message": "No players in room"})
                    continue
                all_ready = all(pl.get("ready") for pl in room["players"].values())
                if not all_ready:
                    await _safe_send(ws, {"type": "error", "message": "All players must be ready"})
                    continue

                # initialize game state
                now_ts = int(time.time())
                end_ts = now_ts + GAME_DURATION_SECONDS
                room["game"] = {"active": True, "end_ts": end_ts, "accepted": []}

                # reset player scores
                for uid, pl in room["players"].items():
                    pl["score"] = 0

                await broadcast_state(room_id)

                # schedule game end
                async def end_game(rid, end_ts_local):
                    await asyncio.sleep(max(0, end_ts_local - time.time()))
                    r = rooms.get(rid)
                    if not r:
                        return
                    r["game"]["active"] = False
                    await broadcast_state(rid)

                asyncio.create_task(end_game(room_id, end_ts))

            else:
                # ignore unknown types
                pass

    except WebSocketDisconnect:
        # schedule removal after a grace period
        player["ws"] = None
        old = player.get("remove_task")
        if old and not old.done():
            try:
                old.cancel()
            except Exception:
                pass
        player["remove_task"] = asyncio.create_task(_schedule_remove_player(room_id, user_id))


@app.get("/health")
def health():
    return {"ok": True}
