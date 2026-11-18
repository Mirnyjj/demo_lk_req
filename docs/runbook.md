# Запуск стенда

Обновлено: 18.11.2026. Текущие результаты запуска фиксируются в [роадмапе](../ROADMAP.md); команды ниже описывают целевой воспроизводимый процесс.

## Подготовка

Нужны Docker Desktop/Engine с Compose, Python 3.11+, uv и Node 22. Для актуального OpenSpec CLI нужен Node не ниже 22.20; для новых версий его зависимостей — 22.22.2+. Системный Node в ходе разработки не обновлялся.

Из корня:

```powershell
python tools/bootstrap.py
docker compose up -d --wait postgres redis
```

Bootstrap создаёт `.env` со случайными секретами и не перезаписывает существующий файл. Пользователи диспетчера — значения `DEMO_DISPATCHER1_USERNAME` и `DEMO_DISPATCHER2_USERNAME`; пароли находятся только в `.env`. Не прикладывать этот файл к отчётам и не коммитить.

Порты по умолчанию: PostgreSQL 55432, Redis 16379, backend 8000, портал 8080. Redis 56379 оказался зарезервирован Windows на текущем компьютере. Для изменения портов согласованно обновить значения и локальные DATABASE_URL/REDIS_URL в `.env`; внешние сервисы к сети не публикуются.

## Полный контейнерный стенд

```powershell
docker compose --profile app build web nginx
docker compose --profile app up -d --wait --wait-timeout 180 web worker beat nginx
docker compose --profile app run --rm --no-deps web python manage.py seed_demo
python tools/smoke.py
```

Портал: http://127.0.0.1:8080. Панель: http://127.0.0.1:8080/dispatch. Django Admin: http://127.0.0.1:8080/admin/. Миграции и collectstatic выполняет отдельный одноразовый сервис migrate; приложение стартует после его успешного завершения. Для Django Admin нужна учётная запись с соответствующими правами; обычный диспетчер не становится суперпользователем автоматически.

При повторном изменении схемы сначала выполнить миграцию нового образа, затем обновлять web/worker/beat; совместимость миграций проверяется до отката образа. Подробный сценарий демо и изоляции браузерных сессий — ТЗ §12.

## Локальная разработка

```powershell
cd backend
uv sync --frozen
uv run --frozen --env-file ../.env python manage.py migrate
uv run --frozen --env-file ../.env python manage.py seed_demo
uv run --frozen --env-file ../.env uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --no-access-log
```

В отдельных терминалах с тем же окружением запустить Celery worker и beat. Для Windows worker применяется `--pool=solo`; контейнерный Linux worker использует штатный pool.

```powershell
uv run --frozen --env-file ../.env celery -A config worker --pool=solo -l info
uv run --frozen --env-file ../.env celery -A config beat -l info
```

Frontend из папки `frontend`: `npm ci`, затем `npm run dev`. Vite проксирует `/api` и `/ws` к backend; браузер работает через один origin. Для рабочего публичного POST локальные origin должны входить в DJANGO_CSRF_TRUSTED_ORIGINS.

## Проверки

```powershell
python tools/quality.py check
cd tools/e2e
npm ci
npx playwright install chromium
npm test
```

`quality.py` не подменяет недоступные инструменты успешным статусом. Отдельные режимы — instructions, backend и frontend. Тесты backend используют настоящий PostgreSQL и создают отдельную тестовую БД; пользователь БД должен иметь право её создавать.

Перед коммитом можно вызвать `python dm_skills/global/hooks/commit-gate.py --root .`; обычный Git hook автоматически не установлен. Отдельно проводится ревью авторизации, CSRF, токенов и секретов.

## Jenkins

Jenkinsfile рассчитан на выделенный Linux agent с label `linux-docker`, Docker Engine/Compose, Python, uv и Node в PATH. Он запускает проверки, образы с тегом коммита, локальный staging, smoke и браузерные сценарии. Сам Jenkins в проекте не развёрнут; запуск pipeline подтверждается только отдельным фактическим прогоном. Production-окружение и внешняя публикация не настроены.

## Остановка

`docker compose --profile app stop` останавливает приложения, сохраняя данные. Не удалять postgres volume для обычного перезапуска. Логи nginx маскируют публичные токены; ASGI запускается без стандартного access log, который мог бы вывести URL целиком.
