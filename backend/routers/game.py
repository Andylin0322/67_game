import os
import shutil
import uuid
import mimetypes
from datetime import date, datetime
from fastapi import APIRouter, UploadFile, File, Request, HTTPException
from config import UPLOAD_DIR, RESULTS_DIR
from database import load_data, save_data
from services import scanner
# Wrap import in try/except in case moviepy failed to install
try:
    from utils import get_image_coordinates, convert_mov_to_mp4
except ImportError:
    from utils import get_image_coordinates
    convert_mov_to_mp4 = None # Fallback

router = APIRouter()

@router.post("/submit")
async def submit_media(request: Request, file: UploadFile = File(...)):
    username = request.cookies.get("user_session")
    if not username: raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    filename = file.filename.lower()
    file_ext = os.path.splitext(filename)[1]
    
    # 1. DEFINE CATEGORIES
    VIDEO_EXTS = {'.mp4', '.mov', '.webm', '.avi', '.mkv'}
    IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.heic', '.webp'}

    if file_ext not in VIDEO_EXTS and file_ext not in IMAGE_EXTS:
         raise HTTPException(400, f"UNSUPPORTED_FORMAT: {file_ext}")

    # 2. SAVE TO DISK (Fixed: Removed the duplicate block!)
    new_filename = f"{uuid.uuid4()}{file_ext}"
    temp_path = os.path.join(UPLOAD_DIR, new_filename)
    
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # SAFETY CHECK: Ensure file is not empty
    if os.path.getsize(temp_path) == 0:
        raise HTTPException(500, "UPLOAD_FAILED: File saved as 0 bytes.")

    # 3. PREPARE FOR PROCESSING
    processing_path = temp_path
    final_mime = file.content_type or "application/octet-stream"
    
    # Force MIME for known extensions if generic
    if final_mime == "application/octet-stream":
        if file_ext == ".mp4": final_mime = "video/mp4"
        if file_ext == ".mov": final_mime = "video/quicktime"

    # 4. CONVERT VIDEO (Only if moviepy is working)
    if file_ext == ".mov" and convert_mov_to_mp4:
        print("DETECTED .MOV FILE. CONVERTING TO MP4...")
        converted_path = convert_mov_to_mp4(temp_path)
        
        if converted_path and os.path.exists(converted_path) and os.path.getsize(converted_path) > 0:
            processing_path = converted_path
            final_mime = "video/mp4" 
            
            # Use converted file for public display
            new_public_filename = os.path.basename(converted_path)
            public_path = os.path.join(RESULTS_DIR, new_public_filename)
            shutil.copy(converted_path, public_path)
            new_filename = new_public_filename 
        else:
            print("Conversion failed/skipped. Sending raw .mov...")
            public_path = os.path.join(RESULTS_DIR, new_filename)
            shutil.copy(temp_path, public_path)
    else:
        # Copy original to public
        public_path = os.path.join(RESULTS_DIR, new_filename)
        shutil.copy(temp_path, public_path)

    # 5. GPS (Images only)
    final_lat, final_lon = None, None
    if file_ext in IMAGE_EXTS:
        coords = get_image_coordinates(temp_path)
        if coords: final_lat, final_lon = coords

    # 6. SEND TO GEMINI
    # Critical: If conversion failed, we lie about mime type to force Gemini to try anyway
    if file_ext == ".mov" and final_mime == "video/quicktime":
        final_mime = "video/mp4"

    verdict = scanner.analyze_media(processing_path, final_mime)

    # 7. DB UPDATE
    db = load_data()
    # Ensure stats keys exist
    for key in ["find_history", "daily_finds", "weekly_finds", "total_score"]:
        if key not in db[username]:
             db[username][key] = [] if key == "find_history" else 0

    score = 0
    if verdict["valid"]:
        score = verdict["score"]
        
        db[username]["find_history"].append({
            "timestamp": str(datetime.now()),
            "score": score,
            "rarity": verdict["rarity_label"],
            "reason": verdict["reason"],
            "lat": final_lat,
            "lon": final_lon,
            "media_url": f"/static/results/{new_filename}",
            "type": "video" if file_ext in VIDEO_EXTS else "image"
        })

        db[username]["lifetime_finds"] += 1
        db[username]["daily_finds"] += score
        db[username]["weekly_finds"] += score
        db[username]["total_score"] += score
        db[username]["last_find_date"] = str(date.today())
        
        save_data(db)

    return {
        "valid": verdict["valid"],
        "score": score,
        "rarity": verdict["rarity_label"] if verdict["valid"] else "REJECTED",
        "ai_log": verdict["reason"],
        "media_url": f"/static/results/{new_filename}",
        "is_video": file_ext in VIDEO_EXTS,
        "total_score": db[username]["total_score"]
    }

@router.get("/map-data")
async def get_map_data():
    db = load_data()
    markers = []
    
    for username, user_data in db.items():
        if username == "_system_settings": continue
        
        history = user_data.get("find_history", [])
        for find in history:
            if find.get("lat") is not None and find.get("lon") is not None:
                markers.append({
                    "lat": find["lat"],
                    "lon": find["lon"],
                    "username": username,
                    "score": find.get("score", 0),
                    "rarity": find.get("rarity", "COMMON"),
                    "media_url": find.get("media_url"),
                    "timestamp": find.get("timestamp")
                })
    return markers