# Booking Service

## Engineering overview (English)

Technical assignment: an asynchronous booking REST API with PostgreSQL, SQLAlchemy, Alembic and TaskIQ/Redis. The repository includes API tests and a Docker Compose development stack. It is not intended as a ready-made production booking platform.

**Review:** [booking service](app/services/booking.py), [background tasks](app/tasks/booking.py), [API tests](tests/test_bookings.py).

```mermaid
flowchart LR
    Client --> API[FastAPI]
    API --> Service[Booking service]
    Service --> DB[(PostgreSQL)]
    Service --> Queue[(Redis / TaskIQ)]
    Queue --> Worker[TaskIQ worker]
    Worker --> DB
```

---

REST API-сервис для записи на встречи с асинхронной фоновой обработкой броней.

## Стек

| | |
|---|---|
| **FastAPI** | async REST API |
| **PostgreSQL** | основная БД, миграции через Alembic |
| **Redis** | брокер очереди задач |
| **TaskIQ** | асинхронная очередь задач (вместо Celery) |
| **SQLAlchemy 2.0** | async ORM |
| **Docker Compose** | оркестрация всего стека |

## Быстрый старт

```bash
docker-compose up --build
```

Стек поднимается без дополнительных настроек — `.env.example` используется как дефолтные значения.

Для продакшна скопируйте и задайте свои пароли:

```bash
cp .env.example .env
# отредактируйте .env — замените все значения changeme
docker-compose up --build
```

API: `http://localhost/api/v1`  
Swagger UI: `http://localhost/docs`

## Структура проекта

```
app/
├── api/v1/        HTTP-слой (роутеры)
├── services/      бизнес-логика
├── models/        SQLAlchemy модели
├── schemas/       Pydantic схемы
├── tasks/         TaskIQ задачи
├── utils/         логгер, лимитер, пагинация
└── core/          конфиг, БД, исключения
migrations/        Alembic миграции
tests/             pytest тесты
```

## API

### POST /api/v1/bookings/

Создать бронь. Rate limit: 5 запросов в минуту с одного IP.

**Тело запроса:**

```json
{
  "name": "Иван Иванов",
  "scheduled_at": "2026-07-01T10:00:00Z",
  "service_type": "meeting"
}
```

Доступные `service_type`: `meeting`, `consultation`, `interview`

**Ответ `201`:**

```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "name": "Иван Иванов",
  "scheduled_at": "2026-07-01T10:00:00Z",
  "service_type": "meeting",
  "status": "pending",
  "created_at": "2026-06-16T10:00:00Z"
}
```

**Ошибки:** `422` — невалидные данные, `429` — превышен rate limit

---

### GET /api/v1/bookings/{id}

Получить бронь по ID.

**Ответы:**
- `200` — объект брони
- `404` — бронь не найдена

---

### GET /api/v1/bookings/

Список броней с фильтрацией и пагинацией.

**Query-параметры:**

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `status` | `pending` / `confirmed` / `failed` | — | Фильтр по статусу |
| `skip` | int | `0` | Пропустить N записей |
| `limit` | int | `10` | Максимум записей (до 1000) |

**Пример:**

```
GET /api/v1/bookings/?status=pending&skip=0&limit=20
```

---

### DELETE /api/v1/bookings/{id}

Отменить бронь. Работает только если статус `pending`.

**Ответы:**
- `204` — успешно отменена
- `400` — нельзя отменить (статус не `pending`)
- `404` — бронь не найдена

---

## Жизненный цикл брони

```
POST /bookings
      │
      ▼
  status: pending ─────────────────────── DELETE (отмена)
      │
      ▼
  TaskIQ воркер (2 процесса)
      │
      ├─ 85% успех ──► status: confirmed + лог уведомления
      │
      └─ 15% сбой  ──► status: failed
                            │
                            └─ SmartRetryMiddleware
                               exponential backoff + jitter
                               до 5 попыток: 2, 4, 8, 16, 32 сек
```

## Запуск тестов

Тесты используют SQLite in-memory и не требуют Docker:

```bash
pip install -r requirements-dev.txt
pytest
```

Или через Makefile:

```bash
make test     # запустить тесты
make lint     # проверка кода (ruff)
make format   # автоформатирование
make migrate  # применить миграции Alembic
```

## Технические решения

### TaskIQ вместо Celery

TaskIQ написан с нативной поддержкой `async/await` — задачи пишутся как обычные `async def` без оберток. Celery требует синхронных воркеров или дополнительных адаптеров для async. `SmartRetryMiddleware` даёт экспоненциальный backoff и jitter из коробки.

### Идемпотентность

Перед обработкой воркер проверяет текущий статус брони. Если уже `confirmed` — задача завершается без изменений. Это защищает от двойного подтверждения при повторном запуске с тем же `booking_id` — в том числе при ретраях.

### Разделение слоёв

Роутер отвечает только за HTTP — принять запрос, вернуть ответ с нужным статус-кодом. Вся логика в сервисе (`services/booking.py`). Сервис не знает про HTTP — это упрощает тестирование: сервис и задачи тестируются напрямую без HTTP-клиента.

### Миграции

Alembic с синхронным `psycopg2` для запуска миграций. Async-движок (`asyncpg`) используется только в рантайме приложения. При старте `docker-compose up` миграции применяются автоматически через lifespan FastAPI.

### Structured logging

Логи в формате JSON через `python-json-logger`. Каждая запись содержит `timestamp`, `level`, `name` модуля и `message` — готово для агрегации в ELK/Loki/Grafana. Кириллица выводится напрямую (`ensure_ascii=False`).

### Rate limiting

`slowapi` ограничивает `POST /bookings` до 5 запросов в минуту с одного IP. При превышении возвращает `429 Too Many Requests`.
