import os
import json
import shutil
import uvicorn
import cv2
import base64
from fastapi import FastAPI, UploadFile, File, Response, Form, Request, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from find_67 import Find_67
from PIL import Image, ExifTags
from pillow_heif import register_heif_opener
import uuid
from datetime import date, datetime

# Enable HEIC support
register_heif_opener()

app = FastAPI()

# --- CONFIG ---
scanner = Find_67(use_gpu=False)
UPLOAD_DIR = "uploads"
RESULTS_DIR = "static/results" 
DB_FILE = "players.json"

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# --- DATABASE & LEADERBOARD HELPERS ---

def load_data():
    """Loads the DB and initializes system settings if missing."""
    if not os.path.exists(DB_FILE):
        # Initialize with system settings if file doesn't exist
        init_data = {
            "_system_settings": {
                "last_daily_reset": str(date.today()),
                "last_weekly_reset_week": date.today().isocalendar()[1]
            }
        }
        with open(DB_FILE, "w") as f:
            json.dump(init_data, f)
    
    with open(DB_FILE, "r") as f:
        data = json.load(f)
        
    # Ensure system settings exist (in case of old DB file)
    if "_system_settings" not in data:
        data["_system_settings"] = {
            "last_daily_reset": str(date.today()),
            "last_weekly_reset_week": date.today().isocalendar()[1]
        }
    
    return data

def save_data(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

def check_global_resets(data):
    """
    Checks if we need to wipe daily or weekly scores based on the current date.
    Returns True if data was modified (needs saving).
    """
    today = date.today()
    current_week = today.isocalendar()[1]
    modified = False
    
    settings = data["_system_settings"]

    # 1. Daily Reset Check
    if settings.get("last_daily_reset") != str(today):
        print(f"[SYSTEM] Performing DAILY reset...")
        for user, stats in data.items():
            if user == "_system_settings": continue
            if isinstance(stats, dict): # Safety check
                stats["daily_finds"] = 0
        settings["last_daily_reset"] = str(today)
        modified = True

    # 2. Weekly Reset Check
    if settings.get("last_weekly_reset_week") != current_week:
        print(f"[SYSTEM] Performing WEEKLY reset...")
        for user, stats in data.items():
            if user == "_system_settings": continue
            if isinstance(stats, dict):
                stats["weekly_finds"] = 0
        settings["last_weekly_reset_week"] = current_week
        modified = True

    return modified

def calculate_score(count):
    if count == 0: return 0
    if count == 1: return 100
    return 400 * (2 ** (count - 2))

def normalize_image(filepath):
    filename, ext = os.path.splitext(filepath)
    if ext.lower() in ['.heic', '.heif']:
        img = Image.open(filepath)
        new_path = f"{filename}.jpg"
        img = img.convert("RGB")
        img.save(new_path, "JPEG")
        os.remove(filepath)
        return new_path
    return filepath

# --- AUTH ENDPOINTS ---

@app.post("/api/signup")
async def signup(username: str = Form(...), password: str = Form(...)):
    db = load_data()
    if username in db:
        raise HTTPException(status_code=400, detail="USERNAME_TAKEN")
    
    # Create new user entry with ALL required fields for leaderboard
    db[username] = {
        "password": password, 
        "region": "GLOBAL", # Default region
        "friends": [],      # Empty friends list
        "lifetime_finds": 0,
        "total_score": 0,
        "daily_finds": 0,
        "weekly_finds": 0,
        "last_find_date": str(date.today())
    }
    save_data(db)
    
    response = JSONResponse(content={"message": "USER_CREATED", "username": username})
    response.set_cookie(key="user_session", value=username) 
    return response

@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    db = load_data()
    if username not in db or db[username]["password"] != password:
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    
    response = JSONResponse(content={"message": "LOGIN_SUCCESS", "username": username})
    response.set_cookie(key="user_session", value=username)
    return response

@app.post("/api/logout")
async def logout():
    response = JSONResponse(content={"message": "LOGGED_OUT"})
    response.delete_cookie("user_session")
    return response

@app.get("/api/me")
async def get_current_user(request: Request):
    username = request.cookies.get("user_session")
    if not username:
        raise HTTPException(status_code=401, detail="NOT_AUTHENTICATED")
    
    db = load_data()
    # Perform reset check here too so user sees fresh stats
    if check_global_resets(db):
        save_data(db)

    if username not in db:
        response = JSONResponse(content={"error": "User not found"}, status_code=401)
        response.delete_cookie("user_session")
        return response

    user_data = db[username]
    return {
        "username": username,
        "lifetime_finds": user_data.get("lifetime_finds", 0),
        "total_score": user_data.get("total_score", 0),
        "daily_finds": user_data.get("daily_finds", 0),
        "region": user_data.get("region", "GLOBAL")
    }

# --- LEADERBOARD ENDPOINT ---

@app.get("/api/leaderboard")
async def get_leaderboard(request: Request, scope: str = "global", timeframe: str = "all_time"):
    """
    Returns sorted leaderboard data.
    scope: 'global', 'regional', 'friends'
    timeframe: 'all_time', 'weekly', 'daily'
    """
    db = load_data()
    
    # 1. Perform Lazy Reset Check (Heartbeat)
    if check_global_resets(db):
        save_data(db) # Save if we reset anything

    # 2. Identify Current User (for Friends/Region filtering)
    current_username = request.cookies.get("user_session")
    current_user_data = db.get(current_username) if current_username else None

    leaderboard = []

    # 3. Determine Scoring Key
    score_key = "total_score" # Default
    if timeframe == "daily":
        score_key = "daily_finds"
    elif timeframe == "weekly":
        score_key = "weekly_finds"
    elif timeframe == "all_time":
        score_key = "total_score" # Or lifetime_finds

    # 4. Filter and Build List
    for username, stats in db.items():
        if username == "_system_settings": continue
        
        # Determine if we should include this user based on SCOPE
        include_user = True
        
        if scope == "regional":
            if not current_user_data:
                include_user = False # Can't show regional if not logged in
            elif stats.get("region") != current_user_data.get("region"):
                include_user = False
            
        elif scope == "friends":
            if not current_user_data:
                include_user = False
            # Show self + friends
            elif username != current_username and username not in current_user_data.get("friends", []):
                include_user = False

        if include_user:
            leaderboard.append({
                "username": username,
                "score": stats.get(score_key, 0),
                "region": stats.get("region", "UNKNOWN"),
                "rank": 0 # Placeholder
            })

    # 5. Sort Descending
    leaderboard.sort(key=lambda x: x["score"], reverse=True)

    # 6. Assign Ranks and Slice (Top 50)
    for i, entry in enumerate(leaderboard):
        entry["rank"] = i + 1
    
    return leaderboard[:50]

# --- FRIEND ENDPOINTS ---

@app.get("/api/friends")
async def get_friends_data(request: Request):
    username = request.cookies.get("user_session")
    if not username:
        raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")
    
    db = load_data()
    user_data = db.get(username)
    
    if not user_data:
        raise HTTPException(status_code=404, detail="USER_NOT_FOUND")

    return {
        "friends": user_data.get("friends", []),
        "requests": user_data.get("friend_requests_received", [])
    }

@app.post("/api/friends/add")
async def send_friend_request(request: Request, target_username: str = Form(...)):
    sender = request.cookies.get("user_session")
    if not sender:
        raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    db = load_data()
    
    # Validation
    if target_username not in db:
        raise HTTPException(status_code=404, detail="USER_NOT_FOUND")
    if target_username == sender:
        raise HTTPException(status_code=400, detail="CANNOT_ADD_SELF")
    
    target_data = db[target_username]
    sender_data = db[sender]

    # Check if already friends
    if target_username in sender_data.get("friends", []):
         return JSONResponse(content={"message": "ALREADY_ALLIES"})

    # Check if request already pending
    if "friend_requests_received" not in target_data:
        target_data["friend_requests_received"] = []
    
    if sender in target_data["friend_requests_received"]:
        return JSONResponse(content={"message": "REQUEST_ALREADY_SENT"})

    # Send Request
    target_data["friend_requests_received"].append(sender)
    save_data(db)
    
    return JSONResponse(content={"message": "TRANSMISSION_SENT"})

@app.post("/api/friends/respond")
async def respond_friend_request(request: Request, requester: str = Form(...), action: str = Form(...)):
    """ action: 'accept' or 'decline' """
    receiver = request.cookies.get("user_session")
    if not receiver:
        raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    db = load_data()
    receiver_data = db[receiver]
    requester_data = db.get(requester)

    # Validation
    if requester not in receiver_data.get("friend_requests_received", []):
        raise HTTPException(status_code=400, detail="NO_PENDING_REQUEST")

    # Remove from pending list regardless of action
    receiver_data["friend_requests_received"].remove(requester)

    if action == "accept" and requester_data:
        # Add to both friends lists
        if "friends" not in receiver_data: receiver_data["friends"] = []
        if "friends" not in requester_data: requester_data["friends"] = []

        if requester not in receiver_data["friends"]:
            receiver_data["friends"].append(requester)
        if receiver not in requester_data["friends"]:
            requester_data["friends"].append(receiver)
        
        msg = "ALLIANCE_FORMED"
    else:
        msg = "CONNECTION_TERMINATED"

    save_data(db)
    return JSONResponse(content={"message": msg})

# --- GAME ENDPOINTS ---

@app.post("/api/submit")
async def submit_image(request: Request, file: UploadFile = File(...)):
    # 1. Check Auth
    username = request.cookies.get("user_session")
    if not username:
        raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    # 2. Save Temporarily
    temp_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # 3. STRICT GEO-TAGGING (No browser fallback)
    # We try to extract GPS from the image itself.
    # If it fails, coords remain None.
    coords = get_image_coordinates(temp_path) 
    final_lat = coords[0] if coords else None
    final_lon = coords[1] if coords else None

    # 4. Normalize & Process
    try:
        proc_path = normalize_image(temp_path)
    except Exception as e:
        return {"error": str(e)}

    # OCR Logic
    try:
        count, processed_img = scanner.get_67_count(proc_path)
    except Exception as e:
        count = 0
        processed_img = cv2.imread(proc_path)

    # Save Result
    result_filename = f"output_{uuid.uuid4().hex[:8]}.jpg"
    result_path = os.path.join(RESULTS_DIR, result_filename)
    cv2.imwrite(result_path, processed_img)
    
    score = calculate_score(count)
    
    # 5. Update DB
    db = load_data()
    
    # Ensure history list exists
    if "find_history" not in db[username]:
        db[username]["find_history"] = []

    # Record Find (Only if count > 0)
    if count > 0:
        find_record = {
            "timestamp": str(datetime.now()),
            "count": count,
            "lat": final_lat, # Will be None if no EXIF
            "lon": final_lon, # Will be None if no EXIF
            "image": result_filename
        }
        db[username]["find_history"].append(find_record)

    # Update Stats
    if "daily_finds" not in db[username]: db[username]["daily_finds"] = 0
    if "weekly_finds" not in db[username]: db[username]["weekly_finds"] = 0

    db[username]["lifetime_finds"] += count
    db[username]["daily_finds"] += count
    db[username]["weekly_finds"] += count
    db[username]["total_score"] += score
    db[username]["last_find_date"] = str(date.today())
    
    save_data(db)

    return {
        "found": count,
        "new_points": score,
        "total_lifetime": db[username]["lifetime_finds"],
        "total_score": db[username]["total_score"],
        "image_url": f"/static/results/{result_filename}",
        "location_locked": (final_lat is not None)
    }

# --- GPS HELPERS ---
def get_decimal_from_dms(dms, ref):
    degrees = dms[0]
    minutes = dms[1]
    seconds = dms[2]
    
    decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
    
    if ref in ['S', 'W']:
        decimal = -decimal
    return decimal

def get_image_coordinates(filepath):
    """
    Extracts GPS coordinates from an image file.
    Returns (lat, lon) or None.
    """
    try:
        img = Image.open(filepath)
        exif_data = img._getexif()
        
        if not exif_data:
            return None

        # Find the GPSInfo tag ID
        gps_info = {}
        for tag, value in exif_data.items():
            decoded = ExifTags.TAGS.get(tag, tag)
            if decoded == 'GPSInfo':
                gps_info = value
                break
        
        if not gps_info:
            return None

        # GPSInfo keys: 1=N/S, 2=Lat, 3=E/W, 4=Lon
        lat_ref = gps_info.get(1)
        lat_dms = gps_info.get(2)
        lon_ref = gps_info.get(3)
        lon_dms = gps_info.get(4)

        if lat_ref and lat_dms and lon_ref and lon_dms:
            lat = get_decimal_from_dms(lat_dms, lat_ref)
            lon = get_decimal_from_dms(lon_dms, lon_ref)
            return (lat, lon)
            
    except Exception as e:
        print(f"GPS Extract Error: {e}")
        return None
    
    return None

@app.get("/api/map-data")
async def get_map_data():
    db = load_data()
    all_pins = []
    
    for user, data in db.items():
        if user == "_system_settings": continue
        
        history = data.get("find_history", [])
        for record in history:
            # Only return records that have coordinates
            if record.get("lat") and record.get("lon"):
                all_pins.append({
                    "user": user,
                    "lat": record["lat"],
                    "lon": record["lon"],
                    "count": record["count"],
                    "time": record["timestamp"]
                })
    return all_pins

# --- STATIC & ROUTES ---
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    return FileResponse('index.html')

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)