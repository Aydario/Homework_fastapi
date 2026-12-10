# FastAPI Ads API

REST API для сайта объявлений на FastAPI.

## Запуск без Docker
1. `python -m venv venv`
2. `venv\Scripts\activate` (Windows)
3. `pip install -r requirements.txt`
4. `python app.py`
Документация: `http://localhost:8000/docs`

## Запуск в Docker
1. `docker build -t fastapi-ads .`
2. `docker run -d -p 8000:8000 --name fastapi-container fastapi-ads`

## Эндпоинты
- `POST /advertisement` — создание
- `GET /advertisement/{id}` — получение по ID
- `PATCH /advertisement/{id}` — обновление
- `DELETE /advertisement/{id}` — удаление
- `GET /advertisement?title=...&author=...&min_price=...` — поиск по полям
