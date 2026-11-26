# Heat Dispatcher — инструкции Claude Code

Демо-MVP «Тепловой справочной службы»: житель (ЛК, обращения, статус работ) и диспетчер (очереди, инциденты, ремонты, тепловая карта, live-обновления). [AGENTS.md](AGENTS.md) — те же правила для Codex; при расхождении в предметных правилах источник — AGENTS.md, ТЗ и роадмап. Раздел AGENTS.md «Модели и делегирование» (Luna/Sol, `gpt-6.2-sol`) относится только к Codex.

## Источники

- Требования: [Heat_Dispatcher_TZ.md](Heat_Dispatcher_TZ.md) 1.1 + дельты пользователя от 19.11: [resident-account](openspec/changes/resident-account/proposal.md) (обязательный ЛК, 5 услуг), [address-coverage-heatmap](openspec/changes/address-coverage-heatmap/proposal.md) (зоны отменены, инцидент = дом + услуга, 3 жителя за 60 мин, тепловая карта). Дельты переопределяют текст ТЗ про зоны, анонимную отправку и две услуги.
- План, факты проверок и открытые замечания: [ROADMAP.md](ROADMAP.md). Раздел «Аудит 25.11.2026» — сводный список открытых замечаний.
- Решения: [docs/decisions.md](docs/decisions.md); FSD фронтенда: [docs/frontend-architecture.md](docs/frontend-architecture.md); запуск: [docs/runbook.md](docs/runbook.md).
- `dm_skills/workspace-template/` — образцы другого проекта, не зависимости.

## Обязательные правила

@dm_skills/global/rules/communication.md
@dm_skills/global/rules/code-changes.md
@dm_skills/global/rules/commits.md
@dm_skills/global/rules/reliability.md
@dm_skills/global/rules/loose-coupling.md

- Перед кодом и тестами читать `dm_skills/global/skills/tdd-testing/SKILL.md` и нужные references: RED → GREEN → REFACTOR, проверять поведение, границы и доступ, не текст интерфейса и не исходный код.
- Конфигурацию и генерируемые файлы проверять парсером, сборкой, запуском — без тестов на совпадение текста.
- Фичи и изменения требований — через `openspec/changes/<name>/` (proposal/design/specs/tasks на русском, WHEN/THEN). Конфликт с ТЗ не разрешать молча: описать и предложить варианты.
- Не коммитить, не пушить и не публиковать без отдельного запроса. Сообщение коммита — на английском, `<prefix>: ...`, **без** `Co-Authored-By` (правило пользователя из commits.md важнее стандартной атрибуции). Секреты только в `.env`.
- Субагенты — только по просьбе пользователя, не больше двух одновременно, с непересекающимися путями.



## Работа с веткой и CI

- Все изменения проекта выполнять только в рабочей ветке `audit/roadmap-findings`; `main` не изменять и не использовать как целевую ветку для рабочих коммитов.
- После изменений запускать GitHub Actions и не блокировать пользователя ожиданием промежуточных этапов: отслеживать выполнение в фоне.
- Не объявлять задачу завершённой по факту отправки коммита или старта workflow. Проверить итоговый conclusion полного CI run для актуального SHA ветки, все jobs и логи; успехом считать только `success` без пропущенных обязательных проверок.
- При неуспешном CI самостоятельно установить первопричину, исправить её в рабочей ветке и запустить новый полный CI. Не отправлять промежуточный отчёт о неудачном прогоне как итог; сообщать пользователю о завершении только после подтверждённого успеха. Если продолжение объективно заблокировано, честно сообщить о блокере, не выдавая его за успех.
- Финальный отчёт должен содержать ссылку на успешный run и SHA, на котором он прошёл.

## Архитектура

- `backend/` — Django 5.2 + DRF, приложения `catalog`, `residents`, `reports`, `dispatch`, `repairs`, `events`. Модели → selectors → services → тонкие API-views. Все мутации идут под глобальной `pg_advisory_xact_lock` ([dispatch/locking.py](backend/dispatch/locking.py)). Outbox + Celery/Beat, Channels (`/ws/dispatch/`). Только PostgreSQL: SQLite не подтверждает транзакционную корректность.
- `frontend/` — Vue 3 + TS + Pinia, FSD-слои `app/pages/widgets/features/entities/shared`; межсрезовые импорты только через `index.ts` (проверяет ESLint + `tools/check-import-cycles.mjs`). Бизнес-расчёты на сервере.
- Прикладные файлы `.py/.ts/.vue/.css` ≤ 150 строк (кроме миграций) — проверяет `tools/quality.py`.

## Команды (Windows, путь содержит пробел)

```powershell
python tools/bootstrap.py                      # создать .env, существующий не трогает
docker compose up -d --wait postgres redis     # нужен запущенный Docker Desktop
python tools/quality.py instructions           # тесты инструментов и commit gate
python tools/quality.py frontend               # prettier, eslint/FSD, vue-tsc, vitest, build
# backend: quality.py backend ломается на пути с пробелом — запускать из backend/:
cd backend; uv sync --frozen
uv run --no-sync --frozen ruff format --check .; uv run --no-sync --frozen ruff check .
uv run --no-sync --frozen --env-file ../.env python manage.py check
uv run --no-sync --frozen --env-file ../.env python manage.py makemigrations --check --dry-run
$env:DJANGO_TEST_DATABASE_NAME='heat_claude'; uv run --no-sync --frozen --env-file ../.env pytest -q -p no:cacheprovider
docker compose --profile app build web nginx; docker compose --profile app up -d --wait --wait-timeout 180 web worker beat nginx
python tools/smoke.py; cd tools/e2e; npm test  # стенд http://127.0.0.1:8080
```

- При `core.autocrlf=true` и без `.gitattributes` Prettier помечает CRLF-файлы; до исправления проверять с `npx prettier --check --end-of-line auto .` и указывать это в отчёте.
- OpenSpec: `npx --yes --package node@22.22.2 --package @fission-ai/openspec -- openspec validate <change> --strict`.

## Отчётность

После каждого этапа — коротко по-русски: что работает, какие проверки прошли (команда → результат), что осталось. Сразу обновлять ROADMAP.md. Различать «реализовано», «проверено локально», «развёрнуто». Недоступные проверки (Docker выключен, нет ключа Яндекс, Jenkins не запускался) называть явно.
