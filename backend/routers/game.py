import os
import shutil
import uuid
import cv2
from datetime import date, datetime
from fastapi import APIRouter, UploadFile, File, Request, HTTPException
from config import UPLOAD_DIR, RESULTS_DIR
from database import load_data, save_data
from utils import normalize_image, get_image_coordinates, calculate_score
from services import scanner

router = APIRouter()

@router.post("/submit")
async def submit_image(request: Request, file: UploadFile = File(...)):
    username = request.cookies.get("user_session")
    if not username: raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    # Save & GPS Extract
    temp_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    coords = get_image_coordinates(temp_path) 
    final_lat = coords[0] if coords else None
    final_lon = coords[1] if coords else None

    # Processing
    try:
        proc_path = normalize_image(temp_path)
        count, processed_img = scanner.get_67_count(proc_path)
    except Exception as e:
        count = 0
        processed_img = cv2.imread(proc_path) if os.path.exists(proc_path) else None

    # Result Saving
    result_filename = f"output_{uuid.uuid4().hex[:8]}.jpg"
    result_path = os.path.join(RESULTS_DIR, result_filename)
    if processed_img is not None:
        cv2.imwrite(result_path, processed_img)
    
    score = calculate_score(count)
    
    # DB Update
    db = load_data()
    if "find_history" not in db[username]: db[username]["find_history"] = []

    if count > 0:
        db[username]["find_history"].append({
            "timestamp": str(datetime.now()),
            "count": count,
            "lat": final_lat,
            "lon": final_lon,
            "image": result_filename
        })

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

@router.get("/map-data")
async def get_map_data():
    db = load_data()
    all_pins = []
    
    for user, data in db.items():
        if user == "_system_settings": continue
        
        history = data.get("find_history", [])
        for record in history:
            if record.get("lat") and record.get("lon"):
                all_pins.append({
                    "user": user,
                    "lat": record["lat"],
                    "lon": record["lon"],
                    "count": record["count"],
                    "time": record["timestamp"]
                })
    return all_pins