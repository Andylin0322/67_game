import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Import Routers
from routers import auth, social, game

app = FastAPI()

# 1. Mount Routers
app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(social.router, prefix="/api", tags=["Social"])
app.include_router(game.router, prefix="/api", tags=["Game"])

# 2. Mount Static Files
app.mount("/static", StaticFiles(directory="static"), name="static")

# 3. Root Endpoint
@app.get("/")
async def read_index():
    return FileResponse('index.html')

# 4. Run Server
if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)