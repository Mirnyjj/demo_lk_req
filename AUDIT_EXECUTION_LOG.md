# Исторический журнал реализации аудита

Ветка: `audit/roadmap-findings`
Базовый коммит плана: `6e48dc508f11b13dfa46306fe377f9c1a3b52e81`
Обновлено: 26.11.2026

Записи ниже описывают состояние на момент их создания и не являются текущим списком задач. Актуальная оставшаяся работа — в [ROADMAP.md](ROADMAP.md), результаты последней проверки — в [отчёте аудита](docs/audit-2026-11-26.md).

## Правила работы

- Все изменения вносить только в `audit/roadmap-findings`; `main` не изменять.
- Следовать `AGENTS.md`, документации `docs/`, OpenSpec и установленным навыкам проекта.
- Для кода соблюдать TDD: RED → GREEN → REFACTOR. Не считать тест пройденным без запуска.
- После каждого изменения фиксировать файлы, поведение, тесты/команды, результаты и остаточные риски.
- Не заявлять запуск pytest, Docker, браузера или CI, если он фактически не выполнялся.

## Карта аудита

| ID | Задача | Статус | Что сделано | Что необходимо проверить |
|---|---|---|---|---|
| A-03 | Защита staff/resident login от перебора; парольная политика | Реализовано и проверено CI; остаются proxy/fail-open риски | Оба login endpoint используют Redis cache limiter: 5 failed attempts на IP+нормализованный username за 900 с; успешный вход сбрасывает счётчик. `AUTH_PASSWORD_VALIDATORS` включает similarity/min-length/common/numeric; регистрация вызывает `validate_password`. `test_login_rate_limit.py`, `test_password_policy.py`; run 57 backend 88 passed. | Уточнить fail-open при RedisError и корректность REMOTE_ADDR за nginx (связано с A-01); затем закрыть остаточный риск. |
| A-01 | Реальный IP клиента за Nginx для лимита обращений | Ожидает | Подтверждено наличие `REPORT_TRUSTED_PROXIES` в settings; требуется сопоставить с Compose/Nginx и intake. | Тест цепочки доверенных proxy, spoofing X-Forwarded-For, лимит через Nginx и изоляция клиентов. |
| A-02 | Rate limit и защита внешнего DaData поиска/resolve | Анализ завершён, реализация не начата | Подтверждены публичные GET поиска и POST resolve; ограничителей в этих views не видно. DaData вызывается синхронно, повторяет запрос при временной ошибке; явного кэша/общего rate-limit backend в просмотренных файлах нет. См. раздел ниже. | Согласовать лимиты и ключи (IP + сессия), защитить resolve от повторного расхода квоты и массового создания Building; тесты на границы, CSRF, валидный сценарий регистрации, Redis/PostgreSQL и Nginx. |
| A-05 | Смешанная классификация нескольких услуг | Тест добавлен, RED не запущен | В `backend/tests/test_public_contract.py` добавлен кейс «нет горячей и холодной воды» с ожидаемым неоднозначным результатом `None`. По статическому чтению regex вероятно срабатывает только COLD_WATER, но это ещё не подтверждено запуском. | Запустить точечный pytest и подтвердить RED; затем исправить classifier и добиться GREEN на полном наборе примеров. |
| A-08 | Глобальная advisory lock и задержки | Узкое место подтверждено нагрузочным замером; redesign ожидает | 20 пользователей, 500 домов, 10k отчётов: POST p95 864.348 мс при цели ≤800 мс; в pg_stat_activity до 16 ожидателей advisory lock, max query age 550.7 мс, other lock waiters 0. Search p95 261.194 мс, processing p95 0.873 с, 100% обработано за 5 с. | Не менять production lock без отдельного проекта: определить безопасную декомпозицию по bucket, IP-rate и repair scope; сначала PostgreSQL concurrency/deadlock tests и сравнимый benchmark. |
| A-07 | Уникальность маршрута открытого инцидента на дом+услугу | Проверено полным CI | Частичный UNIQUE на Incident(building, service, OPEN) не подходит: Incident может охватывать несколько домов. Маршрут защищён IncidentBucket UNIQUE(building, service) и transaction-scoped `lock_dispatch()`. Проверки concurrency, merge, resolve, reopen и миграции прошли на PostgreSQL. | Production schema/code не менять; следить за инвариантом в acceptance tests. |
| A-12 | Очистка старых SENT outbox events | Проверено полным CI | SENT-события старше 30 дней удаляются ежедневной Celery-задачей. Уникальные event_key перенесены в компактный OutboxEventKey и сохраняются бессрочно; старые ключи заполнены data migration. Повторный enqueue архивного ключа не создаёт новое событие. PENDING, LEASED и свежие SENT сохраняются. | Не удалять ключи дедупликации без отдельно установленного безопасного горизонта повторной постановки; контролировать рост компактного реестра. |
| A-13 | N+1 при выдаче инцидентов | Причина подтверждена статически | `incident_results` делает select_related для building/district/assignee, но не prefetch memberships. `IncidentRecord` сериализует active_buildings и historical_buildings через две отдельные выборки memberships на каждый инцидент; потенциально до 2N дополнительных запросов. | Добавить сценарный query-count тест на несколько инцидентов и сохранить JSON-контракт; оптимизировать prefetch/материализацию связей; проверить запросы на пустой/непустой истории и активных/закрытых membership. |
| A-06 | Устойчивость live-обновлений | Исправлено и проверено CI | WebSocket — основной канал; REST fallback только при потере соединения. Исправлен race/churn обработчика `online`: активный сокет не пересоздаётся, повторные `online` при CONNECTING не создают дубли. Добавлены тесты восстановления, heartbeat, старых сокетов и online. | Открытым остаётся архитектурный риск единичного пропуска Channels-события при живом соединении без sequence/ack cursor; оценить cursor reconciliation отдельно. Не добавлять 30-секундный polling без измерений и обоснования. |
| P-02 / A-16 | Матрица AC-01–AC-41 | Ожидает | Журнал создан; трассировка пока не построена. | Связать каждый AC с тестом, командой и фактическим результатом; отдельно отметить непокрытые критерии. |
| P-03 | Нагрузочные испытания | Ожидает | Не запускались в текущей среде. | Провести профили 20 пользователей, 500 домов, 10 000 сигналов; сохранить конфигурацию, результаты и пороги. |
| P-04 | Запуск Jenkins pipeline | Ожидает | Jenkinsfile ранее прочитан; запуск не подтверждён. | Запустить pipeline в Jenkins, приложить run URL/logs и устранить ошибки. |
| P-01 | Яндекс JS API key | Ожидает внешней конфигурации | Ранее зафиксирован ответ 403 Invalid api key; секреты не менялись. | Проверить актуальный ключ, ограничения доменов и доступность API в браузере. |
| UI | Визуальная сверка, Select, фильтры, адаптивность | Ожидает визуальной приёмки | В текущем сеансе браузерная проверка недоступна. | Сверить с сайтом Т+ на desktop/mobile; проверить клавиатуру, фильтры, состояния загрузки/ошибок и переполнение. |
| A-09 | Переносимость форматирования CRLF/LF | Ожидает | В аудите отмечено отсутствие `.gitattributes` и расхождение Windows CRLF. | Подготовить правила окончания строк, проверить git diff и Prettier на чистом checkout Windows/Linux. |
| P-05 | `tools/quality.py` с путями, содержащими пробелы | Ожидает | Скрипт прочитан; он формирует subprocess команды через аргументы, но причина прежнего сбоя ещё не воспроизведена. | Воспроизвести на checkout с пробелом в пути; добавить тест на ROOT/cwd и проверить все режимы. |

## Изменения в этой итерации

### 26.11.2026 — добавлен журнал аудита

- Файл: `AUDIT_EXECUTION_LOG.md` (этот документ).
- Поведение приложения: не меняется; документирует состояние задач и критерии проверки.
- Проверки: содержимое сверено с просмотренными исходниками и известными результатами предыдущего аудита. Автоматические тесты не запускались.
- Результат: создана единая карта фактического выполнения и обязательных проверок.
- Остаточные риски: журнал не заменяет тесты, нагрузочные измерения и визуальную приёмку.

### 26.11.2026 — A-05: добавлен регрессионный тест (только тестовый код)

- Файл: `backend/tests/test_public_contract.py`.
- Изменение: добавлен вход «нет горячей и холодной воды» с ожидаемым неоднозначным результатом `None`.
- Проверки: pytest не запускался; RED не подтверждён.
- Следующий шаг: выполнить точечный тест в backend окружении. Только после подтверждённого падения менять `backend/reports/classifier.py`.
- Остаточный риск: тест пока является непроверенной гипотезой, основанной на чтении регулярных выражений.

### 26.11.2026 — A-02: анализ публичных адресных endpoint и DaData (без изменения приложения)

- Изучены: `backend/reports/views.py`, `backend/catalog/address_api.py`, `backend/catalog/address_resolution.py`, `backend/catalog/dadata.py`, `backend/config/api.py`, `backend/config/settings.py`, `backend/config/urls.py`, `backend/tests/test_address_resolution.py`, `compose.yaml`, `infra/nginx.conf`.
- Подтверждено: `GET /api/v1/public/addresses` доступен без аутентификации; при `include_external=1` он вызывает DaData после локального поиска. `POST /api/v1/public/addresses/resolve` также публичен и требует CSRF, но CSRF не является лимитом частоты. Каждый resolve повторно обращается к DaData с `count=1`, проверяет подписанный токен с TTL 900 секунд и затем сохраняет дом.
- В `DaData.search` есть максимум две попытки с короткой задержкой при временной ошибке; это retry, не защита от частых запросов. В просмотренных настройках не обнаружен общий Django cache или rate-limit backend; Redis подключён для Channels/Celery.
- Nginx передаёт `X-Real-IP` и `X-Forwarded-For` как `$remote_addr`, то есть перезаписывает присланный клиентом X-Forwarded-For на этом ingress. Однако конфигурация не устраняет необходимость корректно определить доверенную proxy-цепочку и IP на всех окружениях.
- Уже существующие тесты проверяют CSRF для resolve, подпись токена, сохранение адреса без услуг и деградацию при недоступности DaData; тестов частоты запросов/ограничения квоты в изученном файле нет.
- Важное проектное решение до реализации: поиск адреса должен оставаться доступным при регистрации без профиля; поэтому блокировать весь публичный endpoint только по сессии нельзя. Нужны комбинированные ограничения по доверенному клиентскому IP и короткоживущей сессии/подписанному идентификатору, с отдельным более строгим лимитом на resolve. Следует не раскрывать API key и не считать CSRF защитой от автоматизированных клиентов.
- Проверки: только чтение исходников через GitHub. Pytest, Redis, PostgreSQL, Docker и Nginx интеграционные сценарии не запускались; RED/GREEN не подтверждены.
- Следующий шаг: определить согласованные значения лимитов и окно, проверить доступный механизм атомарных счётчиков и затем написать тесты на поиск, resolve, превышение лимита, изоляцию разных клиентов, повтор токена и корректную работу регистрации. Только после подтверждённого RED внедрять защиту.
- Остаточные риски: пока нет лимита, публичный поиск и resolve могут расходовать квоту DaData и создавать нагрузку/записи Building. IP-only лимит может затронуть пользователей за общим NAT; сессионный лимит без IP допускает массовое создание сессий.

## Ограничения текущей среды

В этой сессии доступен GitHub-коннектор для чтения/записи файлов и создания коммитов, но нет доступного терминала репозитория с установленными зависимостями и запущенными PostgreSQL/Redis/Docker/browser. Поэтому команды проекта нельзя честно объявить выполненными. Для задач, требующих TDD RED/GREEN или интеграционных измерений, код не следует менять вслепую. Можно продолжать документальный анализ, готовить безопасные тестовые изменения после проверки контракта и использовать доступные GitHub CI runs, если они существуют.


### 26.11.2026 — A-03: анализ login и парольной политики (без изменения приложения)

- Изучены: `backend/config/session.py`, `backend/residents/views.py`, `backend/residents/serializers.py`, `backend/residents/service.py`, `backend/config/settings.py`, `backend/config/urls.py`, `backend/tests/test_resident_portal.py`, `backend/config/errors.py`, `backend/pyproject.toml`.
- Подтверждено: staff login `/api/v1/session/login` и resident login `/api/v1/resident/login` принимают CSRF-protected POST и вызывают `authenticate`; явного ограничения частоты/неудачных попыток в этих view и общих middleware не найдено.
- Resident login нормализует username через `username_key(...).casefold()` до аутентификации. Это важно учесть в ключе счётчика, иначе варианты регистра могут обходить user-scoped лимит. Staff login в просмотренном коде передаёт username без такой нормализации.
- В `settings.py` не задан `AUTH_PASSWORD_VALIDATORS`. Регистрационный serializer требует пароль длиной 8–128 символов; дополнительные проверки сложности/компрометации через Django validators в просмотренной цепочке регистрации не вызываются. `create_user` корректно хеширует пароль, но сам по себе не применяет password validators.
- Зависимости включают Django, Redis через Celery/Channels, но отдельная библиотека rate limit не заявлена. Использование кэша/Redis как общего счётчика потребует явной настройки backend и атомарной операции; in-memory счётчик не подходит для нескольких web workers.
- Проверки: статическое чтение исходников через GitHub. Pytest, Redis, PostgreSQL и интеграция через Nginx не запускались; RED/GREEN не подтверждены.
- Следующий шаг: согласовать политику блокировки (комбинация IP и нормализованного username, короткое окно, постепенное замедление/временный 429, не допустить постоянной блокировки пользователя злоумышленником), определить Redis atomic increment/expiry и добавить тесты staff/resident login и password validation. Только после подтверждённого RED внедрять механизм.
- Остаточный риск: неограниченный перебор паролей остаётся возможен. CSRF не является защитой от перебора; парольная длина 8 символов не гарантирует достаточную стойкость.


### 26.11.2026 — A-12 и A-13: уточнён анализ Outbox и диспетчерского N+1 (без изменения приложения)

- A-12: просмотрены `backend/events/models.py`, `backend/events/delivery.py`, `backend/events/service.py`, `backend/events/tasks.py`, `backend/config/settings.py`, `backend/tests/test_outbox.py`, `backend/tests/test_live_outbox.py`. В расписании Celery Beat есть delivery, reconcile, evaluate windows и purge report text; отдельной очистки Outbox не обнаружено. `OutboxEvent.event_key` имеет глобальное уникальное ограничение и `enqueue()` использует `get_or_create(event_key=...)`. Простое удаление SENT может удалить историю дедупликации и позволить повторно создать событие с тем же ключом. Поэтому purge нельзя реализовывать, пока не выбран механизм сохранения idempotency key (например, отдельная компактная таблица ключей с обоснованным сроком хранения) и не установлен безопасный горизонт повторной постановки. Существующие тесты проверяют retry/reconcile, поздние сбои и fast delivery, но не retention.
- A-13: просмотрены `backend/dispatch/selectors.py`, `backend/dispatch/views.py`, `backend/dispatch/incident_records.py`, `backend/dispatch/representation.py`. `incident_results()` загружает building/district и assignee через `select_related`, но не memberships. Сериализатор списка инцидентов вычисляет `active_buildings` и `historical_buildings`; обе ветки вызывают `houses()`, где выполняется запрос по memberships и join к original_building/district. Это создаёт до двух дополнительных запросов на каждый сериализуемый инцидент; верхняя граница для страницы из 25 строк — до 50 запросов сверх базового списка/пагинации. Это статическая оценка, не измерение SQL.
- Возможное направление A-13: единый `Prefetch` memberships с `select_related(original_building__district)` и фильтрация/дедупликация уже загруженных объектов в Python, но сперва нужен query-count тест, который также проверит идентичность JSON-полей, порядок и active/historical semantics.
- GitHub Actions: проверен endpoint списка workflow runs; для репозитория возвращено `total_count=0`. Следовательно, автоматического Actions run для запуска тестов сейчас не обнаружено; это не подтверждает отсутствие Jenkins.
- Проверки: чтение файлов и метаданных GitHub. Pytest, SQL query capture, Redis, PostgreSQL и нагрузка не запускались.
- Следующий шаг: для A-13 подготовить сценарный query-count тест; для A-12 согласовать retention/idempotency архитектуру до кода. Никаких production изменений не внесено.
- Остаточные риски: N+1 остаётся в выдаче инцидентов; Outbox таблица может расти без ограничений, но наивный purge способен нарушить дедупликацию.


### 26.11.2026 — A-07: уточнён инвариант IncidentBucket

- Изучены `backend/dispatch/models.py`, `backend/dispatch/clustering.py`, `backend/dispatch/incident_lifecycle.py`, `backend/dispatch/merge.py`, миграции `0001_initial.py`–`0005_remove_incident_zones.py`.
- В начальной миграции действительно был частичный UNIQUE для OPEN/INVESTIGATING incident по зоне+услуге. Миграция `0003_address_buckets.py` его удаляет и вводит `IncidentBucket` с UNIQUE(building, service), потому что инцидент теперь может включать несколько домов. Миграция `0004` строит маршруты по дому+услуге и явно помечает конфликты исторических открытых инцидентов через `ADDRESS_ROUTING_CONFLICT`.
- Текущая модель хранит уникальную строку bucket на дом+услугу, указывающую на инцидент. При resolve bucket освобождается (incident=NULL); при merge bucket источника переадресуется на целевой инцидент. Поэтому простое восстановление partial unique constraint на Incident по его основному building/service не соответствует многодомовой семантике.
- Оставшаяся проверяемая угроза: FK/UNIQUE bucket не гарантируют на уровне БД, что bucket ссылается именно на OPEN/INVESTIGATING incident с той же service; также нужно исключить orphan OPEN incidents, не адресуемые через bucket. Транзакции сейчас используют общий advisory lock `lock_dispatch()`, но конкурентная корректность требует PostgreSQL тестов.
- Проверки: только статический анализ кода и миграций. Транзакционные/конкурентные тесты не запускались.
- Следующий шаг: сформулировать invariant для routing buckets, затем тестировать параллельные группировки, merge и resolve на PostgreSQL. Решение о DB constraint/trigger или сервисном invariant принимать по результатам тестов и возможностям PostgreSQL.
- Остаточный риск: A-07 нельзя корректно исправить простым добавлением частичного unique constraint к Incident; требуется защита соответствия bucket ↔ active incident и проверка исторических конфликтов.


### 26.11.2026 — A-08: подтверждён широкий охват глобальной advisory lock

- Просмотрены `backend/dispatch/locking.py`, `backend/reports/submission.py`, `backend/reports/processing.py`, `backend/repairs/service.py`, `backend/repairs/processing.py`, `backend/dispatch/window.py`, `backend/dispatch/actions.py`, `backend/dispatch/manual_group.py`, `backend/dispatch/merge.py`.
- `lock_dispatch()` выполняет `pg_advisory_xact_lock` с одним фиксированным ключом на всю диспетчерскую область. Он вызывается в транзакциях отправки обращения, обработки обращения, создания/изменения и обработки ремонта, оценки окон, действий с инцидентом, ручной группировки и слияния. Следовательно, эти транзакции сериализуются друг с другом даже при работе с независимыми домами.
- Вызов в начале транзакции защищает согласованность, поскольку операции могут менять связи нескольких домов и услуг; простая замена на lock по одному адресу небезопасна для merge и repair processing, затрагивающих наборы адресов.
- Нагрузочный профиль теперь выполнен через отдельный workflow `.github/workflows/performance-profile.yml` на GitHub-hosted runner: 20 пользователей, 500 домов, 10 000 архивных отчётов, 100 поисков адреса и 20 новых обращений. Генератор обновлён для регистрации resident accounts, CSRF refresh и Idempotency-Key; замер начинается после готовности всех виртуальных пользователей.

Результаты повторных запусков:
- run 2: POST p95 988.244 мс, search p95 377.936 мс, processing p95 1.24 с, 100% за 5 с;
- run 3: POST p95 995.921 мс, search p95 349.632 мс, processing p95 0.975 с, 100% за 5 с;
- run 4: POST p95 919.300 мс, search p95 316.287 мс, processing p95 1.038 с, 100% за 5 с;
- run 5 с PostgreSQL lock observer: POST p95 864.348 мс, search p95 261.194 мс, processing p95 0.873 с, 100% за 5 с. При цели POST ≤800 мс профиль не прошёл; поиск и обработка проходят.
- В run 5 observer sampled `pg_stat_activity` каждые 50 мс: до 16 сессий ожидали advisory lock, max age запроса `pg_advisory_xact_lock` — 550.7 мс; других lock waiters не наблюдалось. Это подтверждает, что глобальный advisory lock является существенным источником contention в данном профиле.

Ссылки: [run 2](https://github.com/Mirnyjj/demo_lk_req/actions/runs/45780226027), [run 3](https://github.com/Mirnyjj/demo_lk_req/actions/runs/45780639545), [run 4](https://github.com/Mirnyjj/demo_lk_req/actions/runs/45780673772), [run 5](https://github.com/Mirnyjj/demo_lk_req/actions/runs/45781210500).

Ограничения измерения: GitHub-hosted runner, один клиентский host/IP, 10 000 seeded reports архивные, а не одновременно активные; p95 относится к HTTP roundtrip в этом CI окружении. Результат нельзя напрямую считать production SLO. Тем не менее, повторяемое превышение POST p95 и advisory waiters дают основание планировать декомпозицию lock.

Следующий шаг: отдельно спроектировать per-bucket locking с детерминированным порядком блокировок для merge/repair, оценить конфликт с per-IP rate lock и repair matching. До этого production lock не менять: текущая глобальная блокировка защищает multi-building атомарность, а механическая замена на один bucket может привести к дублям/deadlock.
- Остаточный риск: POST p95 превышает цель примерно на 64 мс в наиболее изолированном измерении; advisory wait до 550.7 мс наблюдался. Нужны design review и PostgreSQL concurrency/deadlock tests до реализации.


## GitHub Actions — полная автоматическая проверка (26.11.2026)

- Добавлен workflow `.github/workflows/full-ci.yml` в ветку `audit/roadmap-findings`. Триггеры: push в ветки, pull request и ручной запуск.
- Workflow воспроизводит этапы Jenkinsfile в GitHub Actions: создание изолированных случайных CI-секретов через `tools/bootstrap.py`; запуск PostgreSQL/Redis через Compose; backend и frontend quality checks через `tools/quality.py check`; проверка OpenAPI schema; сборка Docker-образов; запуск web/worker/beat/nginx; seed синтетических данных; HTTP smoke; Playwright Chromium E2E.
- При ошибке сохраняются Docker logs; результаты Playwright и диагностические файлы загружаются как artifact на 14 дней. Compose stack останавливается в always-шаге.
- Сервисы PostgreSQL/Redis запускаются через Compose после bootstrap, чтобы пароль БД совпадал с DATABASE_URL и переменными .env. Внешние API-ключи DaData/Yandex для базового CI не требуются.
- Коммиты workflow: `768011ec16b8f1fe4f1faa74ec6842249f93869a` (первичная версия), `48c9c1a17531b73b322f2ab00fcd6aa46d3a3ed8` (согласование сервисных credentials), `1aca275509768951e69b1c24edd01fa6f28a8359` (исправлена конфигурация job).
- Верификация: workflow-файл повторно прочитан из ветки; содержимое структурно просмотрено. Локальный YAML parser и GitHub Actions run не выполнялись в этой среде на момент записи. Успешность полного CI пока не подтверждена; первый автоматический запуск должен дать фактический результат.
- Ограничения покрытия: нагрузка 20 пользователей/500 домов/10 000 сигналов, Jenkins target environment, реальные ключи внешних карт/DaData и ручная визуальная приёмка не входят в этот workflow. Для них требуются отдельные credentials/стенд/критерии.
- Следующий шаг: проверить run, запущенный push-событием, изучить failed job logs и исправить pipeline/test failures в TDD-порядке; не помечать CI как зелёный до успешного завершения всех шагов.


## CI run 5: подтверждён и исправлен A-05 (26.11.2026)

- Workflow run: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45772558143 — завершился failure на backend pytest.
- Успешные шаги до отказа: bootstrap unit tests 14/14, commit-gate tests 4/4, Ruff format/check, Django system check, makemigrations --check. PostgreSQL и Redis стали healthy.
- Pytest: **79 passed, 1 failed**. Единственный failure — A-05: «нет горячей и холодной воды» вернул `COLD_WATER`, ожидалось `None`. Это подтвердило ранее добавленный RED-сценарий.
- Добавлен второй регрессионный случай с обратным порядком слов: «нет холодной и горячей воды». Исправление `backend/reports/classifier.py`: обе комбинации распознаются как смешанное упоминание горячей/холодной воды и не классифицируются автоматически.
- CI artifact upload падал отдельно из-за исчерпанной GitHub storage quota. Для шага upload включён `continue-on-error: true`, чтобы проблема хранения артефактов не превращала успешные проверки кода в failure. Логи всё равно доступны в GitHub Actions job.
- Коммиты: `205135e53d7bab08a3100128a0cbe2653b0798b8` (artifact quota), `2957a3d3ec33b7dd636ccfbc4a7fb9e9f002114c` (обратный порядок в тесте), `27ec047117367a12955b9e2c143bac682080383f` (classifier fix).
- Новый полный CI запущен на HEAD `27ec047117367a12955b9e2c143bac682080383f`: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45773313620. На момент записи ожидает выполнения; GREEN пока не подтверждён.
- Тесты запускаются на GitHub runner, не локально. До завершения нового CI не утверждать, что исправление прошло весь backend/frontend/E2E набор.
- Следующий шаг: разобрать run 8, затем продолжить A-06 (WebSocket/polling) по карте.


## CI run 9–11: полный зелёный прогон и стабилизация WebSocket (26.11.2026)

### CI verification

- Run 9 / commit `e11733a62979bfcf36fe17e6c84fdd6f859cd95d`: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45774090980 — **success**. Пройдены quality checks, OpenAPI validation, Docker image build, запуск Compose stack, seed demo data, HTTP smoke и Playwright E2E. В E2E: 17 passed.
- OpenAPI issue из предыдущего run устранён в workflow: команда теперь использует `uv run --frozen --env-file ../.env`, тот же bootstrap env, что и backend quality checks.
- Run 10 / commit `e27aeec8e09c325e31b0e8ae51b466c4fa3bb636`: TDD RED для A-06. Prettier прошёл; backend pytest 81 passed; новые frontend regression tests обнаружили два дефекта online handler: повторное создание сокета при событии online на активном соединении и повторное создание сокетов при нескольких online-событиях во время подключения.
- Run 11 / commit `e5fab7cbcc003026cc8edb6244e9e1ac3704dfd8`: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45774945622 — **success**. Backend pytest 81 passed; Prettier прошёл; Vitest 38/38 (16 files); frontend build прошёл; OpenAPI validation прошла; Docker build и запуск прошли; HTTP smoke прошёл; Playwright 17/17; artifact upload и Compose cleanup завершились успешно.
- Ранее подтверждённое исправление A-05 также проходит в backend suite: 81 passed.
- Workflow run 10 завершился ожидаемым failure из-за Prettier formatting до исполнения Vitest; после форматирования тесты дошли до RED. Это не дефект приложения и не скрывалось отключением форматтера.
- CI теперь полностью зелёный на HEAD `e5fab7cbcc003026cc8edb6244e9e1ac3704dfd8`. Проверки выполнены на GitHub Actions runner; локальный запуск в этой среде отсутствует.

### A-06 — устойчивость WebSocket без принудительного 30-секундного polling

- Не вводить REST polling каждые 30 секунд при живом WebSocket: это не требуется для выбранного поведения и создаёт дополнительную нагрузку.
- Существующая схема сохранена: heartbeat ping/pong, reconnect с exponential backoff до 30 секунд, REST fallback раз в 15 секунд только при недоступном сокете, resync при успешном reconnect и при возвращении вкладки в видимую область.
- Найдено реальное race/churn поведение: обработчик `online` напрямую вызывал `connect()` даже при активном WebSocket; несколько `online` событий во время CONNECTING могли закрыть ещё подключающийся сокет и создать дополнительные соединения.
- RED подтверждён в CI двумя тестами в `frontend/tests/live-refresh.test.ts`.
- Исправление в `frontend/src/widgets/dispatch-workspace/model/useLive.ts`: отдельный `online()` делает resync на уже подключённом сокете, а флаг `connecting` предотвращает параллельные подключения. На потерю соединения флаг сбрасывается; обычный reconnect/backoff и резервный REST остаются.
- Оба новых теста прошли в run 11; весь Vitest suite 38/38 и Playwright 17/17.
- Остаточный архитектурный риск: если Redis Channels потеряет отдельное сообщение при переполнении очереди, но соединение не закроется, клиент не имеет server-side sequence/ack cursor, чтобы немедленно обнаружить именно такой пропуск. Текущее восстановление произойдёт при следующем reconnect, online/visibility resync или пользовательском обновлении. Не добавлять периодический REST опрос без измерений и решения по пропущенным событиям; возможное отдельное улучшение — sequence/cursor reconciliation с тестами.


## A-06 — итоговая фиксация после полного CI (26.11.2026)

Уточнение: обязательный REST polling каждые 30 секунд при активном WebSocket не вводить. Стабильность обеспечивается heartbeat, REST fallback при недоступном сокете, exponential reconnect backoff и resync при reconnect/online/visibility.

Реальный подтверждённый дефект, исправленный в `useLive.ts`: событие `online` могло инициировать лишнее подключение при уже активном WebSocket, а повторные события во время CONNECTING — создавать лишние сокеты. Исправление и регрессионные тесты зафиксированы в предыдущей записи A-06. Текущий `live-connection.test.ts` по-прежнему проверяет отсутствие периодического REST опроса в течение 60 секунд активного соединения.

Полный CI run 11: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45774945622 — **success**:
- backend pytest: 81 passed;
- frontend Vitest: 38 passed (16 files);
- API schema validation: success;
- Docker images build и application stack startup: success;
- demo seed и HTTP smoke: success;
- Playwright browser E2E: 17 passed;
- artifact upload и cleanup: success.

Таким образом, временная тестовая проверка обязательного 30-секундного polling, которая вызвала failure в предыдущем run, не является требуемым поведением и не должна возвращаться. A-06 закрыт в части устойчивости online/reconnect; sequence/ack cursor для обнаружения единичного пропуска события без разрыва соединения остаётся отдельным архитектурным улучшением, не текущим дефектом.


## A-07 — проверка уникальности маршрута bucket (26.11.2026)

Частичный уникальный индекс непосредственно на `Incident(building, service)` не является корректным решением: один Incident может объединять несколько домов, а поле `Incident.building` не представляет полный набор его адресов. Миграция `0003_address_buckets` намеренно удалила прежнее ограничение и ввела `IncidentBucket` с DB constraint UNIQUE(building, service). Bucket может быть пустым после resolve; при merge все bucket источника переадресуются на целевой инцидент.

Проверены все основные транзакционные пути:
- `reports.processing.process_report` — `transaction.atomic` + `lock_dispatch()`, затем `attach_or_cluster`;
- `dispatch.manual_group.manual_group` — атомарная операция + общая блокировка;
- `dispatch.merge.merge_incidents` — атомарная операция + общая блокировка;
- `dispatch.actions.apply_action` — атомарная операция + общая блокировка; resolve вызывает `resolve_incident`, который обнуляет ссылки bucket;
- `dispatch.window.evaluate_windows` — атомарная операция + общая блокировка.
Запись bucket выполняется в clustering/create, merge и resolve. Согласованность этих переходов защищена общей транзакционной advisory lock; DB unique constraint защищает от дублирующей пары адрес/услуга.

Усилены PostgreSQL acceptance tests без изменения production code:
- `backend/tests/test_acceptance_races.py`: после параллельной обработки порога проверяется, что bucket для дома/услуги существует, указывает на единственный созданный OPEN/INVESTIGATING incident и совпадает по service.
- `backend/tests/test_acceptance_merge.py`: проверяется, что merge переадресует оба адресных bucket на target, resolve очищает обе ссылки, а повторное открытие маршрута создаёт новую ссылку на новый incident.
- `backend/tests/test_address_migration.py` уже проверяет итоговую маршрутизацию bucket при миграции старых многодомовых/конфликтующих инцидентов.

Изменены только тесты; production schema и бизнес-логика не менялись. Новые assertions требуют PostgreSQL, поскольку acceptance suite использует transaction/concurrency и migration database. Полный CI run 50 подтвердил новые assertions: backend 88 passed, frontend 38 passed, Playwright 17 passed.


## A-07 — проверено полным CI (26.11.2026)

Актуальный полный CI run 50: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45779062876 — **success**.
- Backend pytest: **88 passed**, включая новые PostgreSQL assertions на bucket routing при конкурентной группировке и при merge → resolve → повторном открытии.
- Frontend Vitest: **38 passed**.
- OpenAPI validation, Docker build, Compose startup, demo seed, HTTP smoke, Playwright **17 passed**, artifact upload и cleanup — success.

Вывод: отдельный partial unique index на Incident не нужен и опасен для многодомовой модели. DB UNIQUE(building, service) на IncidentBucket вместе с общей транзакционной advisory lock обеспечивает корректную маршрутизацию во всех проверенных application paths. A-07 закрыт без изменения production schema и бизнес-логики.


## Full CI после обновления нагрузочного генератора (26.11.2026)

Commit `9d300cc425bca50f9fae6e51f04a7772b2e3f49a` проверен полным workflow run 57: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45781210490 — **success**. Backend pytest **88 passed**, frontend Vitest **38 passed**, OpenAPI validation, Docker build/Compose, demo seed, HTTP smoke, Playwright **17 passed**, artifacts и cleanup успешны.

Отдельный Performance Profile run 5 на том же commit завершился `failure` только из-за целевого порога POST p95 (864.348 мс при цели ≤800 мс); сам генератор, регистрация resident users, создание датасета 500/10k и сбор lock wait metrics отработали. Это измерительный результат, не общий CI failure.


## A-03 — проверка существующей защиты входа (26.11.2026)

Перепроверены `backend/config/session.py`, `backend/residents/views.py`, `backend/config/login_rate_limit.py`, `backend/config/auth_settings.py` и тесты.
- `/api/v1/session/login` и `/api/v1/resident/login` вызывают `reserve_login_attempt` до `authenticate`, а успешный вход вызывает `clear_login_attempts`.
- Redis cache key включает `REMOTE_ADDR` и `AbstractUser.normalize_username(...).casefold()`. Порог — 5 попыток, окно — 900 секунд; шестая попытка получает 429/Retry-After.
- `AUTH_PASSWORD_VALIDATORS` содержит UserAttributeSimilarity, MinimumLength, CommonPassword и NumericPassword; `Registration.validate` вызывает `validate_password`.
- `backend/tests/test_login_rate_limit.py` покрывает оба login endpoint, 6-ю неудачную попытку, case-normalization, разные IP/username и reset после успешного входа. `test_password_policy.py` проверяет common/numeric password rejection.
- Полный CI run 57: backend pytest 88 passed.

Остаточные риски: при `RedisError` rate limiter логирует warning и fail-open пропускает попытку; login key использует `REMOTE_ADDR`, который за nginx может быть адресом прокси. Связать с A-01, исправить доверенную proxy chain и отдельно принять fail-open/fail-closed политику. Production code не менялся в рамках этой перепроверки.


## A-01 / A-03 — единая идентификация клиента за reverse proxy (26.11.2026)

- RED-сценарий для login limiter добавлен отдельно: пять ошибочных попыток с REMOTE_ADDR=172.30.0.10 и X-Real-IP=192.0.2.10 должны блокировать только этот реальный IP; запрос с X-Real-IP=192.0.2.11 обязан оставаться независимым. До production-фикса код игнорировал X-Real-IP, поэтому оба пользователя делили один счётчик proxy.
- Реализован backend/config/client_ip.py: X-Real-IP принимается только от peer, входящего в REPORT_TRUSTED_PROXIES; невалидный/отсутствующий заголовок откатывается к REMOTE_ADDR; недоверенный peer не может подменить IP заголовком.
- reports.intake.client_ip и config.login_rate_limit используют один helper. Исправление закрывает как общий лимит 60 обращений/10 минут за nginx, так и общую proxy-идентичность в login limiter.
- Compose закрепляет nginx за 172.30.0.10 в отдельной сети 172.30.0.0/24, передаёт backend REPORT_TRUSTED_PROXIES=172.30.0.10/32. Параметры добавлены в .env.example и tools/bootstrap.py. В другой среде адрес nginx и trusted CIDR должны совпадать; нельзя доверять всему частному диапазону без контроля состава сети.
- Регрессионные тесты: реальный IP за доверенным proxy формирует отдельный login counter; повтор шестой попытки с исходного IP получает 429; заголовок от недоверенного peer игнорируется.
- Проверки на момент записи: исходники и Compose повторно прочитаны; полный GitHub Actions run после изменений ещё не подтверждён. Не помечать A-01 как проверенный до зелёного CI и проверки Compose.
- Остаточный риск A-03: RedisError в login limiter по-прежнему fail-open; решение fail-open/fail-closed требует отдельной оценки доступности и риска блокировки входа.


## A-01 / A-03 — проверка trusted proxy limiter полным CI (26.11.2026)

Полный GitHub Actions run 76: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45784372458 — success на commit `a0ed6efcef9fcfc4384fa3ee7b3c428616dc5a10`.
- Backend pytest: 91 passed; Ruff format/check и Django checks — success.
- Frontend: 38 passed, lint/typecheck/build — success.
- API schema, Docker build, Compose startup, seed, HTTP smoke и Playwright 17 passed — success.
- Подтверждены trusted `X-Real-IP` для nginx peer и изоляция rate counters; прямой untrusted peer не может подменить IP.
- A-01 отмечен проверенным. Остаточный риск A-03 — login limiter остаётся fail-open при RedisError.

## A-02 — защита анонимных DaData операций (26.11.2026)

Внешний поиск `/api/v1/public/addresses?include_external=1` и `POST /api/v1/public/addresses/resolve` защищены раздельными Redis rate limits:
- Search: 30 запросов/IP и 20/CSRF-cookie за 60 секунд.
- Resolve: 10/IP и 5/CSRF-cookie за 600 секунд.
- Счётчики хранят HMAC-ключи, не исходный IP/CSRF cookie. IP извлекается общим trusted-proxy helper.
- Local-only поиск не расходует лимит DaData. Resolve остаётся CSRF-protected; повторы подписанного токена допустимы до достижения лимита и не создают повторный Building.
- Недоступность Redis закрывает внешнюю операцию с 503; превышение лимита возвращает 429 и Retry-After. Это fail-closed для DaData, отдельно от незакрытого login limiter A-03.
- Конфигурация вынесена в `config/dadata_settings.py`, значения по умолчанию и параметры окружения отражены в `.env.example` и `tools/bootstrap.py`.
- Регрессионные сценарии проверяют session/IP isolation, 429/Retry-After, fail-closed и idempotent resolve retry.
- Полный GitHub Actions run 90: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45787826657 — success на commit `a614875fe6644864df6e5cf3889eb2357b0b25a3`. Backend pytest 96 passed; frontend 38 passed; Playwright 17 passed; API schema, Docker/Compose, seed, HTTP smoke, artifact step и cleanup — success.
- A-02 ограничен и проверен; бизнес-вопрос создания адресов без подключённых услуг остаётся в A-10.

## Обязательный процесс изменений и CI

Закреплено в `AGENTS.md`, `CLAUDE.md`, `dm_skills/global/AGENTS.md`, тематических правилах `reliability.md`, `commits.md`, `communication.md` и навыке `verify-before-commit`:
1. Все рабочие изменения только в `audit/roadmap-findings`; `main` не трогать.
2. GitHub Actions запускать в фоне.
3. Проверять полный итоговый статус на актуальном SHA, все jobs и логи.
4. При failure исправлять причину и повторять полный CI.
5. Пользователю сообщать о завершении только после подтверждённого success; при объективном блокере честно сообщать о нём.
6. В финальном отчёте давать ссылку на успешный run и SHA.


## A-03 — Redis fail-closed для входа (26.11.2026)

- RED подтверждён: при недоступном Redis оба login endpoint продолжали аутентификацию и отвечали 401/200, то есть обходили обязательный rate limiter.
- `reserve_login_attempt` теперь возвращает явный 503 `LOGIN_RATE_LIMIT_UNAVAILABLE` при `RedisError`; аутентификация не запускается без доступного хранилища счётчиков.
- Регрессионный тест параметризован для `/api/v1/session/login` и `/api/v1/resident/login`, проверяет HTTP 503 и код отказа.
- Успешный вход по-прежнему очищает счётчик. Если Redis отказывает только на этапе очистки, warning сохраняется, старый счётчик истечёт по TTL; это может временно ограничить пользователя, но не создаёт fail-open обхода.
- Полный GitHub Actions run 93: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45789742427 — success на commit `30616529b7b31e5d4f7e0382fdf20d839ce59945`. Backend pytest 98 passed; frontend 38 passed; Playwright 17 passed; Ruff, OpenAPI, Docker/Compose, seed, HTTP smoke, artifacts и cleanup — success.


## A-04 — отключение DEBUG и защита от clickjacking (26.11.2026)

- RED подтверждён: Django API response не содержал `X-Frame-Options`; браузерный UI мог быть встроен во frame.
- `.env.example` и `tools/bootstrap.py` устанавливают `DJANGO_DEBUG=0`; для локального HTTP явно задан `DJANGO_COOKIE_SECURE=0`. В production secure-cookie можно включить независимо от DEBUG.
- В Django добавлен `XFrameOptionsMiddleware`; значение по умолчанию Django `X_FRAME_OPTIONS=DENY` применяется к API/Admin.
- Nginx выдаёт `X-Frame-Options: DENY`; в `location /report/` повторены `X-Content-Type-Options`, `Referrer-Policy` и frame policy, поскольку локальные `add_header` заменяют наследование родительского уровня.
- `tools/smoke.py` проверяет обязательные security headers на корневом UI и report SPA; unit test проверяет саму проверку заголовков. Backend test проверяет anti-framing на Django endpoint и runtime debug/cookie policy.
- Полный GitHub Actions run 98: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45791974998 — success на commit `8f99de2678ab54568f4c129784def559ac66c23a`. Backend pytest 100 passed; frontend 38 passed; Playwright 17 passed; Ruff, OpenAPI, Docker/Compose, seed, HTTP smoke/security headers, artifacts и cleanup — success.


## A-12 — безопасная очистка Outbox (26.11.2026)

- Добавлена таблица OutboxEventKey с уникальным event_key и временем создания. Data migration переносит ключи всех существующих OutboxEvent; реестр не имеет TTL и сохраняется при удалении тяжёлой записи события.
- enqueue() атомарно регистрирует ключ и создаёт событие только при первом появлении ключа. Если событие уже удалено retention-задачей, повторный enqueue возвращает None и не воскрешает старую задачу.
- events.purge_outbox ежедневно удаляет только SENT с sent_at старше 30 дней. PENDING, LEASED, свежие SENT и SENT без sent_at не затрагиваются.
- Регрессионный PostgreSQL-тест проверяет границу retention, сохранение состояний и дедупликацию после purge.
- Полный GitHub Actions run 107: https://github.com/Mirnyjj/demo_lk_req/actions/runs/45807621646 — success на commit fc1fb2e5ca97f25d42069db440c827deee092804. Backend pytest 102 passed; frontend 38 passed; Playwright 17 passed; Ruff, Django checks, migration check, OpenAPI, Docker/Compose, seed, HTTP smoke, artifact upload и cleanup — success.
- A-12 проверена. Реестр ключей намеренно хранится бессрочно: безопасный срок повторного enqueue не определён, поэтому удаление этих ключей могло бы нарушить дедупликацию. Это оставляет небольшой линейный рост таблицы ключей вместо роста полных OutboxEvent.


## P-02 — первичная трассировка AC-01–AC-41 (26.11.2026)

- Прочитаны §11 `Heat_Dispatcher_TZ.md`, OpenSpec dispatcher spec и основные backend acceptance/race/recovery tests.
- Создана `docs/acceptance-matrix.md`: для каждого AC записаны релевантные тест-кандидаты и недоказанные части.
- Не заявлено 41/41 pass: наличие теста не доказывает полноту сценария. AC-41 устарел после отмены зон; AC-14 изменён решением о fallback только при недоступном WebSocket.
- Полный CI для документационного изменения будет подтверждением сборки/регрессии, но не заменит индивидуальную приёмку каждого AC.


## A-08 — проект декомпозиции advisory locks (26.11.2026)

- Повторно изучены `dispatch.locking.lock_dispatch`, `reports.processing.process_report`, `dispatch.merge.merge_incidents`, `repairs.processing.process_repair`, `dispatch.actions.apply_action` и rate-limit row locking.
- Создан `docs/advisory-lock-decomposition.md`: описан целевой ключ (building, service), детерминированный порядок multi-bucket locks, совместная сериализация repair-vs-submit, merge-vs-resolve, изоляция per-IP lock и PostgreSQL TDD plan.
- Зафиксировано, что текущие метрики CI профиля не являются production SLO и что глобальный guard нельзя удалять до полного набора конкурентных тестов.
- Production code не менялся; это design proposal, не закрытие A-08/P-03.
