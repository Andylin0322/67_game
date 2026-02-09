from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import JSONResponse
from database import load_data, save_data, check_global_resets

router = APIRouter()

@router.get("/leaderboard")
async def get_leaderboard(request: Request, scope: str = "global", timeframe: str = "all_time"):
    db = load_data()
    
    if check_global_resets(db):
        save_data(db)

    current_username = request.cookies.get("user_session")
    current_user_data = db.get(current_username) if current_username else None
    leaderboard = []

    score_key = "total_score"
    if timeframe == "daily": score_key = "daily_finds"
    elif timeframe == "weekly": score_key = "weekly_finds"

    for username, stats in db.items():
        if username == "_system_settings": continue
        
        include_user = True
        
        if scope == "regional":
            if not current_user_data or stats.get("region") != current_user_data.get("region"):
                include_user = False
        elif scope == "friends":
            if not current_user_data:
                include_user = False
            elif username != current_username and username not in current_user_data.get("friends", []):
                include_user = False

        if include_user:
            leaderboard.append({
                "username": username,
                "score": stats.get(score_key, 0),
                "region": stats.get("region", "UNKNOWN"),
                "rank": 0
            })

    leaderboard.sort(key=lambda x: x["score"], reverse=True)
    for i, entry in enumerate(leaderboard): entry["rank"] = i + 1
    
    return leaderboard[:50]

@router.get("/friends")
async def get_friends_data(request: Request):
    username = request.cookies.get("user_session")
    if not username: raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")
    
    db = load_data()
    user_data = db.get(username)
    if not user_data: raise HTTPException(status_code=404, detail="USER_NOT_FOUND")

    return {
        "friends": user_data.get("friends", []),
        "requests": user_data.get("friend_requests_received", [])
    }

@router.post("/friends/add")
async def send_friend_request(request: Request, target_username: str = Form(...)):
    sender = request.cookies.get("user_session")
    if not sender: raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    db = load_data()
    if target_username not in db: raise HTTPException(status_code=404, detail="USER_NOT_FOUND")
    if target_username == sender: raise HTTPException(status_code=400, detail="CANNOT_ADD_SELF")
    
    target_data = db[target_username]
    if sender in target_data.get("friends", []): return JSONResponse(content={"message": "ALREADY_ALLIES"})
    if "friend_requests_received" not in target_data: target_data["friend_requests_received"] = []
    if sender in target_data["friend_requests_received"]: return JSONResponse(content={"message": "REQUEST_ALREADY_SENT"})

    target_data["friend_requests_received"].append(sender)
    save_data(db)
    return JSONResponse(content={"message": "TRANSMISSION_SENT"})

@router.post("/friends/respond")
async def respond_friend_request(request: Request, requester: str = Form(...), action: str = Form(...)):
    receiver = request.cookies.get("user_session")
    if not receiver: raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    db = load_data()
    receiver_data = db[receiver]
    requester_data = db.get(requester)

    if requester not in receiver_data.get("friend_requests_received", []):
        raise HTTPException(status_code=400, detail="NO_PENDING_REQUEST")

    receiver_data["friend_requests_received"].remove(requester)

    if action == "accept" and requester_data:
        if "friends" not in receiver_data: receiver_data["friends"] = []
        if "friends" not in requester_data: requester_data["friends"] = []

        if requester not in receiver_data["friends"]: receiver_data["friends"].append(requester)
        if receiver not in requester_data["friends"]: requester_data["friends"].append(receiver)
        msg = "ALLIANCE_FORMED"
    else:
        msg = "CONNECTION_TERMINATED"

    save_data(db)
    return JSONResponse(content={"message": msg})