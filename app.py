from fastapi import FastAPI, HTTPException, Query, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from passlib.context import CryptContext
import jwt

# --- Настройки безопасности ---
SECRET_KEY = "super_secret_key_for_homework" # В реальности хранить в .env
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 48

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False) # auto_error=False позволяет неавторизованным запросам проходить

# --- Настройка БД ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./app.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- Модели БД ---
class UserDB(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="user") # 'user' или 'admin'

class AdvertisementDB(Base):
    __tablename__ = "advertisements"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(String)
    price = Column(Float)
    author_id = Column(Integer, ForeignKey("users.id")) # Теперь ссылаемся на ID пользователя
    created_at = Column(DateTime, default=datetime.utcnow)
    
    author = relationship("UserDB")

Base.metadata.create_all(bind=engine)

# --- Pydantic Схемы ---
class UserCreate(BaseModel):
    username: str
    password: str
    role: Optional[str] = "user" # По умолчанию обычный юзер

class UserUpdate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    username: str
    role: str
    class Config: from_attributes = True

class AdCreate(BaseModel):
    title: str
    description: str
    price: float

class AdResponse(BaseModel):
    id: int
    title: str
    description: str
    price: float
    author_id: int
    created_at: datetime
    class Config: from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

# --- Вспомогательные функции для JWT и паролей ---
def get_password_hash(password):
    return pwd_context.hash(password)

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# Получаем текущего пользователя (может быть None, если токена нет)
def get_current_user(token: str = Depends(oauth2_scheme)):
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            return None
        db = SessionLocal()
        user = db.query(UserDB).filter(UserDB.id == user_id).first()
        db.close()
        return user
    except jwt.PyJWTError:
        return None

# Проверка прав (Админ имеет доступ ко всему)
def check_admin(user: UserDB = Depends(get_current_user)):
    if not user or user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return user

app = FastAPI(title="FastAPI Ads & Users API")

# ================== РОУТЫ ==================

# 1. Логин (POST /login) -> возвращает токен
@app.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    db = SessionLocal()
    user = db.query(UserDB).filter(UserDB.username == form_data.username).first()
    db.close()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}

# --- УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ ---

# Создание пользователя (доступно ВСЕМ)
@app.post("/user", response_model=UserResponse, status_code=201)
def create_user(user: UserCreate):
    db = SessionLocal()
    hashed_pw = get_password_hash(user.password)
    new_user = UserDB(username=user.username, password_hash=hashed_pw, role=user.role)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    db.close()
    return new_user

# Получение пользователя по ID (доступно ВСЕМ)
@app.get("/user/{user_id}", response_model=UserResponse)
def get_user(user_id: int):
    db = SessionLocal()
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    db.close()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

# Обновление пользователя (свой профиль или админ)
@app.patch("/user/{user_id}", response_model=UserResponse)
def update_user(user_id: int, user_update: UserUpdate, current_user: UserDB = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Если это не админ и не сам пользователь -> 403
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Not enough rights")

    db = SessionLocal()
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        db.close()
        raise HTTPException(status_code=404, detail="User not found")
    
    update_data = user_update.dict(exclude_unset=True)
    if "password" in update_data:
        update_data["password_hash"] = get_password_hash(update_data.pop("password"))
        
    for key, value in update_data.items():
        setattr(user, key, value)
        
    db.commit()
    db.refresh(user)
    db.close()
    return user

# Удаление пользователя (свой профиль или админ)
@app.delete("/user/{user_id}", status_code=204)
def delete_user(user_id: int, current_user: UserDB = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Not enough rights")

    db = SessionLocal()
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if not user:
        db.close()
        raise HTTPException(status_code=404, detail="User not found")
    
    db.delete(user)
    db.commit()
    db.close()
    return None

# --- УПРАВЛЕНИЕ ОБЪЯВЛЕНИЯМИ ---

# Создание объявления (только авторизованные)
@app.post("/advertisement", response_model=AdResponse, status_code=201)
def create_ad(ad: AdCreate, current_user: UserDB = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    db = SessionLocal()
    new_ad = AdvertisementDB(**ad.dict(), author_id=current_user.id)
    db.add(new_ad)
    db.commit()
    db.refresh(new_ad)
    db.close()
    return new_ad

# Получение по ID (доступно ВСЕМ)
@app.get("/advertisement/{advertisement_id}", response_model=AdResponse)
def get_ad(advertisement_id: int):
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    db.close()
    if not ad:
        raise HTTPException(status_code=404, detail="Advertisement not found")
    return ad

# Обновление (только владелец или админ)
@app.patch("/advertisement/{advertisement_id}", response_model=AdResponse)
def update_ad(advertisement_id: int, ad_update: dict, current_user: UserDB = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    if not ad:
        db.close()
        raise HTTPException(status_code=404, detail="Advertisement not found")
    
    if current_user.role != "admin" and ad.author_id != current_user.id:
        db.close()
        raise HTTPException(status_code=403, detail="Not enough rights")
    
    for key, value in ad_update.items():
        if hasattr(ad, key) and key not in ["id", "author_id", "created_at"]:
            setattr(ad, key, value)
            
    db.commit()
    db.refresh(ad)
    db.close()
    return ad

# Удаление (только владелец или админ)
@app.delete("/advertisement/{advertisement_id}", status_code=204)
def delete_ad(advertisement_id: int, current_user: UserDB = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    if not ad:
        db.close()
        raise HTTPException(status_code=404, detail="Advertisement not found")
    
    if current_user.role != "admin" and ad.author_id != current_user.id:
        db.close()
        raise HTTPException(status_code=403, detail="Not enough rights")
    
    db.delete(ad)
    db.commit()
    db.close()
    return None

# Поиск (доступно ВСЕМ)
@app.get("/advertisement", response_model=List[AdResponse])
def search_ads(
    title: Optional[str] = Query(None),
    author_id: Optional[int] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None)
):
    db = SessionLocal()
    query = db.query(AdvertisementDB)
    if title: query = query.filter(AdvertisementDB.title.ilike(f"%{title}%"))
    if author_id: query = query.filter(AdvertisementDB.author_id == author_id)
    if min_price is not None: query = query.filter(AdvertisementDB.price >= min_price)
    if max_price is not None: query = query.filter(AdvertisementDB.price <= max_price)
    results = query.all()
    db.close()
    return results

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    