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
from PIL import Image
from pillow_heif import register_heif_opener

# Enable HEIC support
register_heif_opener()

app = FastAPI()

# --- CONFIG ---
scanner = Find_67(use_gpu=False)
UPLOAD_DIR = "uploads"
RESULTS_DIR = "static/results" # Folder to store processed images
DB_FILE = "players.json"

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# --- DATABASE HELPER ---
def get_db():
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, "w") as f:
            json.dump({}, f)
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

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
    db = get_db()
    if username in db:
        raise HTTPException(status_code=400, detail="USERNAME_TAKEN")
    
    # Create new user entry
    db[username] = {
        "password": password, # In production, hash this!
        "lifetime_finds": 0,
        "total_score": 0
    }
    save_db(db)
    
    response = JSONResponse(content={"message": "USER_CREATED", "username": username})
    response.set_cookie(key="user_session", value=username) # Log them in immediately
    return response

@app.post("/api/login")
async def login(username: str = Form(...), password: str = Form(...)):
    db = get_db()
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
    
    db = get_db()
    if username not in db:
        response = JSONResponse(content={"error": "User not found"}, status_code=401)
        response.delete_cookie("user_session")
        return response

    user_data = db[username]
    return {
        "username": username,
        "lifetime_finds": user_data["lifetime_finds"],
        "total_score": user_data["total_score"]
    }

# --- GAME ENDPOINTS ---

@app.post("/api/submit")
async def submit_image(request: Request, file: UploadFile = File(...)):
    # 1. Check Auth
    username = request.cookies.get("user_session")
    if not username:
        raise HTTPException(status_code=401, detail="LOGIN_REQUIRED")

    # 2. Save & Normalize
    temp_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    try:
        proc_path = normalize_image(temp_path)
    except Exception as e:
        return {"error": str(e)}

    # 3. Run OCR
    # NOTE: Modified find_67 logic needed here to return image with boxes. 
    # For now, I will simulate the box drawing here or assume find_67 saves it.
    # Let's assume scanner.get_67_count now returns (count, processed_image_bgr)
    # OR we just reload the logic here for visual feedback.
    
    count, processed_img = scanner.get_67_count(proc_path) # You need to modify find_67 to draw boxes on the file!
    
    # 3a. Draw boxes (Quick implementation here if find_67 doesn't save file)
    # Ideally, modify Find_67 to save the file to a specific path. 
    # For this example, let's assume `find_67.py` saves the debug image to `static/results/latest.jpg` 
    # or we handle the box drawing visualization inside `find_67.py`.
    # TO KEEP IT SIMPLE: I will rely on Find_67 saving a debug image, then we move it.
    
    # Move the debug output from find_67 (assuming it saves to a known path or overwrites the input)
    # If your Find_67 doesn't save, we rely on the input.
    # Let's generate a unique filename for the result
    result_filename = f"output_{file.filename.split('.')[0]}.jpg"
    result_path = os.path.join(RESULTS_DIR, result_filename)
    
    # If find_67 modifies the image in place or saves a debug file, copy THAT.
    # For now, let's just copy the input to the result folder so we can show it back.c a 
    cv2.imwrite(result_path, processed_img)
    
    # 4. Calculate Score
    score = calculate_score(count)
    
    # 5. Update DB
    db = get_db()
    db[username]["lifetime_finds"] += count
    db[username]["total_score"] += score
    save_db(db)

    # 6. Return Data
    return {
        "found": count,
        "new_points": score,
        "total_lifetime": db[username]["lifetime_finds"],
        "total_score": db[username]["total_score"],
        "image_url": f"/static/results/{result_filename}"
    }

# --- STATIC & ROUTES ---
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    return FileResponse('index.html')

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)