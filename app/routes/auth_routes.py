from fastapi import APIRouter, HTTPException
from app.auth import create_token
from app.db import get_users_collection
from app.models.user import User, UserLogin
from passlib.context import CryptContext

router = APIRouter(prefix="/api/auth")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@router.post("/register")
async def register(user: User):
    users_col = get_users_collection()
    existing = await users_col.find_one({"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    if user.role not in ("admin", "operator", "viewer"):
        raise HTTPException(status_code=400, detail="Invalid role")
    hashed_password = pwd_context.hash(user.password)
    user_data = {
        "email": user.email,
        "password": hashed_password,
        "role": user.role,
        "name": user.name,
    }
    await users_col.insert_one(user_data)
    return {"message": "User registered successfully", "email": user.email, "role": user.role}


@router.post("/login")
async def login(credentials: UserLogin):
    users_col = get_users_collection()
    user = await users_col.find_one({"email": credentials.email})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not pwd_context.verify(credentials.password, user["password"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_token(sub=user["email"], role=user["role"])
    return {"access_token": token, "token_type": "bearer", "role": user["role"]}
