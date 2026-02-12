import uvicorn
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Import Routers
from routers import auth, social, game
from config import STATIC_DIR # Import absolute path

app = FastAPI()

# 1. Mount Routers
app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(social.router, prefix="/api", tags=["Social"])
app.include_router(game.router, prefix="/api", tags=["Game"])

# 2. Mount Static Files (ABSOLUTE PATH FIX)
# This ensures http://localhost:8000/static/... maps correctly to backend/static/...
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 3. Root Endpoint
@app.get("/")
async def read_index():
    file_path = os.path.join(os.path.dirname(__file__), "index.html")
    return FileResponse(file_path)

if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)