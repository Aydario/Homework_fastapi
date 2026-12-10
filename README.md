# FastAPI Ads API

REST API для сайта объявлений с JWT-авторизацией и ролевой моделью (user/admin).

## Запуск без Docker
1. `python -m venv venv`
2. `venv\Scripts\activate` (Windows)
3. `pip install -r requirements.txt`
4. `python app.py`

Документация (Swagger UI): `http://localhost:8000/docs`

## Запуск в Docker
1. `docker build -t fastapi-ads-v2 .`
2. `docker run -d -p 8000:8000 --name fastapi-container-v2 fastapi-ads-v2`

## Основные эндпоинты
- `POST /login` — получение JWT-токена (срок действия 48 часов).
- `POST /user` — создание пользователя (доступно всем).
- `GET /user/{id}` — получение пользователя (доступно всем).
- `PATCH /user/{id}` — обновление (свой профиль или админ).
- `DELETE /user/{id}` — удаление (свой профиль или админ).
- `POST /advertisement` — создание объявления (только авторизованные).
- `GET /advertisement/{id}` — получение (доступно всем).
- `GET /advertisement?...` — поиск по полям (доступно всем).
- `PATCH /advertisement/{id}` — обновление (владелец или админ).
- `DELETE /advertisement/{id}` — удаление (владелец или админ).

## Права доступа
- **Неавторизованный:** создание/получение юзера, получение/поиск объявлений.
- **User:** всё выше + редактирование/удаление себя, создание объявлений, редактирование/удаление **своих** объявлений.
- **Admin:** любые действия с любыми сущностями.
