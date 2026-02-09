from fastapi import APIRouter, Form, Request, HTTPException
from fastapi.responses import JSONResponse
from datetime import date
from database import load_data, save_data, check_global_resets

router = APIRouter()

@router.post("/signup")
async def signup(username: str = Form(...), password: str = Form(...)):
    db = load_data()
    if username in db:
        raise HTTPException(status_code=400, detail="USERNAME_TAKEN")
    
    db[username] = {
        "password": password, 
        "region": "GLOBAL",
        "friends": [],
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

@router.post("/login")
async def login(username: str = Form(...), password: str = Form(...)):
    db = load_data()
    if username not in db or db[username]["password"] != password:
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    
    response = JSONResponse(content={"message": "LOGIN_SUCCESS", "username": username})
    response.set_cookie(key="user_session", value=username)
    return response

@router.post("/logout")
async def logout():
    response = JSONResponse(content={"message": "LOGGED_OUT"})
    response.delete_cookie("user_session")
    return response

@router.get("/me")
async def get_current_user(request: Request):
    username = request.cookies.get("user_session")
    if not username:
        raise HTTPException(status_code=401, detail="NOT_AUTHENTICATED")
    
    db = load_data()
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