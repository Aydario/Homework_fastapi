from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, or_
from sqlalchemy.orm import declarative_base, sessionmaker

# --- Настройка БД (SQLite) ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./app.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- Модель БД (SQLAlchemy) ---
class AdvertisementDB(Base):
    __tablename__ = "advertisements"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(String)
    price = Column(Float)
    author = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

# --- Схемы Pydantic (для валидации данных) ---
class AdvertisementCreate(BaseModel):
    title: str
    description: str
    price: float
    author: str

class AdvertisementUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    author: Optional[str] = None

class AdvertisementResponse(BaseModel):
    id: int
    title: str
    description: str
    price: float
    author: str
    created_at: datetime

    class Config:
        from_attributes = True # Позволяет FastAPI читать данные из SQLAlchemy моделей

app = FastAPI(title="Ads API")

# --- Эндпоинты ---

# 1. Создание (POST)
@app.post("/advertisement", response_model=AdvertisementResponse, status_code=201)
def create_ad(ad: AdvertisementCreate):
    db = SessionLocal()
    new_ad = AdvertisementDB(**ad.dict())
    db.add(new_ad)
    db.commit()
    db.refresh(new_ad)
    db.close()
    return new_ad

# 2. Получение по ID (GET)
@app.get("/advertisement/{advertisement_id}", response_model=AdvertisementResponse)
def get_ad(advertisement_id: int):
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    db.close()
    if not ad:
        raise HTTPException(status_code=404, detail="Advertisement not found")
    return ad

# 3. Обновление (PATCH)
@app.patch("/advertisement/{advertisement_id}", response_model=AdvertisementResponse)
def update_ad(advertisement_id: int, ad_update: AdvertisementUpdate):
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    if not ad:
        db.close()
        raise HTTPException(status_code=404, detail="Advertisement not found")
    
    # Обновляем только те поля, которые переданы
    update_data = ad_update.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(ad, key, value)
        
    db.commit()
    db.refresh(ad)
    db.close()
    return ad

# 4. Удаление (DELETE)
@app.delete("/advertisement/{advertisement_id}", status_code=204)
def delete_ad(advertisement_id: int):
    db = SessionLocal()
    ad = db.query(AdvertisementDB).filter(AdvertisementDB.id == advertisement_id).first()
    if not ad:
        db.close()
        raise HTTPException(status_code=404, detail="Advertisement not found")
    
    db.delete(ad)
    db.commit()
    db.close()
    return None # 204 No Content

# 5. Поиск по полям (GET /advertisement?query_string)
@app.get("/advertisement", response_model=List[AdvertisementResponse])
def search_ads(
    title: Optional[str] = Query(None, description="Поиск по заголовку"),
    description: Optional[str] = Query(None, description="Поиск по описанию"),
    author: Optional[str] = Query(None, description="Поиск по автору"),
    min_price: Optional[float] = Query(None, description="Минимальная цена"),
    max_price: Optional[float] = Query(None, description="Максимальная цена")
):
    db = SessionLocal()
    query = db.query(AdvertisementDB)

    # Собираем фильтры (логическое И)
    if title:
        query = query.filter(AdvertisementDB.title.ilike(f"%{title}%"))
    if description:
        query = query.filter(AdvertisementDB.description.ilike(f"%{description}%"))
    if author:
        query = query.filter(AdvertisementDB.author.ilike(f"%{author}%"))
    if min_price is not None:
        query = query.filter(AdvertisementDB.price >= min_price)
    if max_price is not None:
        query = query.filter(AdvertisementDB.price <= max_price)

    results = query.all()
    db.close()
    return results

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
    