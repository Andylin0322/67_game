import os
import json
import shutil
import uvicorn
from fastapi import FastAPI, UploadFile, File, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from find_67 import Find_67  # Ensure find_67.py is in the same folder

app = FastAPI()

# 1. Initialize OCR Engine Once (Saves memory)
scanner = Find_67(use_gpu=False)

# 2. Setup Directories
UPLOAD_DIR = "uploads"
DB_FILE = "players.json"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize JSON DB if it doesn't exist
if not os.path.exists(DB_FILE):
    with open(DB_FILE, "w") as f:
        json.dump({"NEON_STALKER": {"lifetime_finds": 0, "streak": 0}}, f)

# 3. API ENDPOINTS (Logic First)

@app.get("/api/stats")
async def get_stats():
    with open(DB_FILE, "r") as f:
        return json.load(f)

@app.post("/api/submit")
async def submit_image(file: UploadFile = File(...)):
    # Save file
    temp_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Run OCR
    count = scanner.get_67_count(temp_path)
    
    # Update JSON Data
    with open(DB_FILE, "r+") as f:
        data = json.load(f)
        data["NEON_STALKER"]["lifetime_finds"] += count
        f.seek(0)
        json.dump(data, f, indent=4)
        f.truncate()

    return {
        "found": count,
        "total": data["NEON_STALKER"]["lifetime_finds"],
        "message": "SCAN_SUCCESSFUL"
    }

# 4. STATIC FILES & ROUTING (Last)
# Mount the /static folder so style.css/script.js are reachable
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    # Make sure index.html is in the root or /static folder
    # If it's inside /static, change to 'static/index.html'
    return FileResponse('index.html')

# Silence Favicon Errors
@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)

if __name__ == "__main__":
    # 0.0.0.0 is crucial for allowing ngrok to tunnel to your local server
    uvicorn.run(app, host="0.0.0.0", port=8000)