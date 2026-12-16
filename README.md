# To-Do App API

Асинхронный REST-бэкенд для управления задачами на **FastAPI**, **Pydantic v2**, **SQLAlchemy 2.0 (async)** и **Alembic**. Поддерживает регистрацию/авторизацию, CRUD задач и категорий, фильтрацию, сортировку, пагинацию и смену статуса.

## Стек

- Python 3.12
- FastAPI, Pydantic, SQLAlchemy (async), Alembic
- PostgreSQL (в Docker Compose)
- JWT (python-jose) + bcrypt (passlib)
- Pytest, Docker, Docker Compose

## Структура проекта

```
app/
  api/          # Роутеры и зависимости (auth, текущий пользователь)
  core/         # Настройки и безопасность (JWT, хеширование паролей)
  db/           # Base, async engine/session
  models/       # SQLAlchemy ORM-модели: User, Category, Task
  schemas/      # Pydantic-схемы запросов/ответов
  main.py       # FastAPI app, lifespan, CORS
alembic/        # Миграции (0001_initial)
tests/          # Pytest-тесты эндпоинтов
examples/       # E2E-сценарий
Dockerfile
docker-compose.yml
requirements.txt
```

## Запуск

### 1. Подготовка

```bash
cd todo_list
cp .env.example .env
```

Сгенерируйте секретный ключ и укажите его в `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

В `.env`:

```env
SECRET_KEY=ваш_сгенерированный_ключ
```

### 2. Запуск

```bash
docker compose up --build -d
```

При старте контейнера `api` автоматически выполняются миграции (`alembic upgrade head`), затем запускается Uvicorn.

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- Health-check: http://localhost:8000/health

PostgreSQL доступен на `localhost:5432` (`todo` / `todo` / `todo`). Данные хранятся в Docker volume `postgres_data`.

### 3. Остановка

```bash
docker compose down
```

С удалением данных БД:

```bash
docker compose down -v
```

## Тесты (в Docker)

```bash
docker compose run --rm api pytest -v
```

## Основные эндпоинты

### Авторизация (`/api/v1/auth`)
- `POST /register` — регистрация
- `POST /login` — вход (access + refresh токены)
- `POST /refresh` — обновление access-токена
- `POST /change-password` — смена пароля (требует авторизации)
- `GET /me` — профиль текущего пользователя

### Категории (`/api/v1/categories`)
- `POST /` — создать
- `GET /` — список
- `GET /{id}` — получить
- `PUT /{id}` — обновить
- `DELETE /{id}` — удалить

### Задачи (`/api/v1/tasks`)
- `POST /` — создать
- `GET /` — список (фильтры, сортировка, пагинация)
- `GET /{id}` — получить
- `PUT /{id}` — обновить
- `PATCH /{id}/status` — изменить статус
- `DELETE /{id}` — удалить

Параметры списка задач: `status`, `category_id`, `priority`, `search`, `due_before`, `due_after`, `sort_by` (`created_at|due_date|priority|status|title`), `order` (`asc|desc`), `page`, `page_size`.

## Пример (curl)

```bash
# Регистрация
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"first_name":"Ivan","last_name":"Petrov","login":"ivan","password":"secret123"}'

# Вход
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"login":"ivan","password":"secret123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# Создание категории
curl -X POST http://localhost:8000/api/v1/categories \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Work"}'

# Создание задачи
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Prepare report","category_id":1,"priority":"high","due_date":"2026-12-31T18:00:00Z"}'

# Список задач
curl "http://localhost:8000/api/v1/tasks?status=pending&sort_by=due_date&order=asc&page=1&page_size=10" \
  -H "Authorization: Bearer $TOKEN"
```

## Модель данных (3НФ)

- `users(id, first_name, last_name, login UNIQUE, hashed_password, created_at)`
- `categories(id, name, user_id FK→users, UNIQUE(name, user_id))`
- `tasks(id, title, description, status, priority, due_date, actual_minutes, completed_at, created_at, updated_at, category_id FK→categories, user_id FK→users)`

Данные изолированы по `user_id`. Запросы выполняются через SQLAlchemy ORM (параметризованные запросы, защита от SQL-инъекций).
