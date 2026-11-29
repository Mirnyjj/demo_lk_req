# Запуск стенда

Результаты запуска и проверок фиксируются в [отчёте аудита](audit-2026-11-26.md), оставшиеся задачи — в [роадмапе](../ROADMAP.md). Команды ниже описывают воспроизводимый процесс.

## Подготовка

Нужны Docker Desktop/Engine с Compose, Python 3.11+, uv и Node 22. Для актуального OpenSpec CLI нужен Node не ниже 22.20; для новых версий его зависимостей — 22.22.2+. Системный Node в ходе разработки не обновлялся.

Из корня:

```powershell
python tools/bootstrap.py
docker compose up -d --wait postgres redis
```

Bootstrap создаёт `.env` со случайными секретами и не перезаписывает существующий файл. Пользователи диспетчера — значения `DEMO_DISPATCHER1_USERNAME` и `DEMO_DISPATCHER2_USERNAME`; пароли находятся только в `.env`. Не прикладывать этот файл к отчётам и не коммитить.

Для внешних адресов задайте в `.env` `DADATA_API_KEY`, для карт — `YANDEX_MAPS_API_KEY`. `DADATA_SEARCH_CITY` ограничивает поиск городом (по умолчанию Самара). После изменения `.env` пересоздайте контейнеры web/worker/beat через `docker compose --profile app up -d --force-recreate web worker beat nginx`; локальный ASGI-процесс нужно перезапустить. Ключ DaData используется только сервером; браузерный ключ Яндекс выдаётся через `/api/v1/public/map-config`. Для него задаются разрешённые домены в кабинете Яндекс.

В подсказках сначала отображаются локальные дома, затем внешние. Внешний дом сохраняется после явного выбора с подтверждёнными координатами, без автоматического назначения услуг. Для приёма обращений по адресу диспетчер добавляет ему обслуживаемые услуги. Зон и полигонов нет; выбор услуги жителем не меняет справочник обслуживания.

Яндекс Карты используют `frontend/src/shared/lib/yandex-map/customization.json`. При недоступности провайдера показывается сообщение и локальная схема. Она не загружает внешнюю подложку; слои объектов и координаты остаются доступны. Работа Яндекс зависит от сети и разрешений ключа, локальная карта — от API приложения.

Порты по умолчанию: PostgreSQL 55432, Redis 16379, backend 8000, портал 8080. Redis 56379 оказался зарезервирован Windows на текущем компьютере. Для изменения портов согласованно обновить значения и локальные DATABASE_URL/REDIS_URL в `.env`; внешние сервисы к сети не публикуются.

## Полный контейнерный стенд

Изменение обязательного ЛК требует миграций `residents.0001` и новых миграций choices/owner в catalog/dispatch/repairs/reports. Сначала остановить старые web/worker/beat/nginx, пересобрать образы, затем выполнить приведённый ниже `up`: зависимость migrate применит схему перед запуском web. PostgreSQL-том не удалять. Повторный `seed_demo` дополняет демодома всеми пятью услугами и не удаляет обращения.

```powershell
docker compose --profile app build web nginx
docker compose --profile app up -d --wait --wait-timeout 180 web worker beat nginx
docker compose --profile app run --rm --no-deps web python manage.py seed_demo
python tools/smoke.py
```

Портал доступен на http://localhost:8080. Панель диспетчера открывается на http://localhost:8080/dispatch, Django Admin — на http://localhost:8080/admin/. Миграции и collectstatic выполняет одноразовый сервис migrate, после которого стартует приложение. Для Django Admin нужна учётная запись с соответствующими правами.

Готовность nginx проверяется через `/api/v1/health/live`. nginx обновляет IP сервиса `web` через DNS Docker после пересоздания контейнера. При диагностике сравните ответы `/api/v1/health/live` на портах 8080 и 8000 и проверьте `docker compose --profile app logs nginx web`.

## Публичный стенд по IPv4

На сервере в `/opt/heat-dispatcher` используйте `compose.yaml` вместе с `compose.server.yaml`. В серверном `.env` задайте `PUBLIC_IP`, `DEPLOY_STATE_DIR`, параметры PostgreSQL и отдельный `DJANGO_SECRET_KEY`. Для `.env` и архива базы используйте права `0600`. PostgreSQL, Redis и Django доступны только в сети Compose. Наружу опубликованы HTTP 80 и HTTPS 443. Compose включает `Secure` для сессионной и CSRF-cookie и доверяет заголовкам прокси только от nginx.

Соберите образы `web` и `nginx` до запуска. Полный архив снимайте через `pg_dump --format=custom --no-owner --no-acl`. При переносе запустите только PostgreSQL и Redis, восстановите архив в пустую базу с `pg_restore --exit-on-error --single-transaction --no-owner --no-acl`, затем запустите приложение. Сверьте контрольную сумму архива и число строк во всех таблицах перед запуском фоновых задач.

Получите сертификат Let's Encrypt на IP через Certbot 5.4+ в режиме `webroot` с профилем `shortlived`. Каталог `state/acme` должен обслуживать `/.well-known/acme-challenge/` на порту 80. Сгенерируйте конфигурацию `python3 infra/render-server-nginx.py "$PUBLIC_IP" > state/nginx.conf`. nginx загружает сертификат из `state/letsencrypt` и направляет остальной HTTP-трафик на HTTPS. [Выпуск сертификатов для IP в Certbot](https://letsencrypt.org/2026/03/11/shorter-certs-certbot).

После первого запуска установите `infra/heat-dispatcher-certbot.service` и `infra/heat-dispatcher-certbot.timer` в `/etc/systemd/system`, выполните `systemctl daemon-reload` и `systemctl enable --now heat-dispatcher-certbot.timer`. Проверьте продление и перезагрузку nginx командой `sh infra/renew-ip-certificate.sh --dry-run --run-deploy-hooks`. Портал возвращает `X-Robots-Tag: noindex, nofollow`. `robots.txt` разрешает поисковым роботам прочитать этот заголовок. [Правила noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing).

### Подключение домена

Направьте A-записи основного домена и `www` на публичный IPv4. Через действующий webroot выпустите отдельный сертификат Certbot `certonly --webroot -w /var/www/acme --cert-name "$PUBLIC_DOMAIN" -d "$PUBLIC_DOMAIN" -d "www.$PUBLIC_DOMAIN"`. Задайте основной домен в `PUBLIC_DOMAIN` серверного `.env` и сгенерируйте конфигурацию командой `python3 infra/render-server-nginx.py "$PUBLIC_IP" --domain "$PUBLIC_DOMAIN"`. После проверки `nginx -t` примените конфигурацию и пересоздайте `web`, чтобы Django принял новый Host и Origin. `www` перенаправляется на основной домен. У IP остаётся свой сертификат. Таймер Certbot проверяет продление обеих линий. [HTTP-01 в Let's Encrypt](https://letsencrypt.org/docs/challenge-types/#http-01-challenge).

### Автодеплой из main

Full CI передаёт Docker-образы напрямую по SSH с того же runner, который проверил их на SHA `main`. После успешных тестов job сверяет, что SHA ещё находится на вершине `main`. Хранилище артефактов GitHub для передачи релиза не используется. Окружение `production` допускает только `main`. В нём хранятся секрет `PRODUCTION_SSH_KEY` и переменная `PRODUCTION_SSH_KNOWN_HOSTS` с проверенным публичным ключом сервера. Для проверок других веток используется окружение `ci`.

На сервере отдельная учётная запись `heat-deploy` принимает ключ с `restrict` и принудительным запуском `infra/deploy-entrypoint.sh`. Установите `deploy-entrypoint.sh`, `deploy-release.sh` и `extract-release.py` с владельцем root в `/usr/local/lib/heat-dispatcher-deploy`. Разрешите `heat-deploy` выполнять через `sudo -n` только установленный `deploy-release.sh`. После ротации ключа проверьте, что подключение с командой `id` отклоняется.

Сервер проверяет архив и конфигурацию, сохраняет `.env`, настройки и PostgreSQL в `backup/ci.*` перед миграциями, затем обновляет контейнеры. Выпуск считается готовым, когда `/api/v1/health/ready` по HTTPS возвращает `status: ok`. Повторные запросы учитывают задержки на VPS. При неизменившейся схеме сбой автоматически возвращает предыдущую конфигурацию и образ. Если миграции применились, оператор сверяет схему и копию базы из журнала запуска. SHA успешного релиза хранится в `/opt/heat-dispatcher/state/current-release`. GitHub Actions дополнительно проверяет готовность и доступность диспетчерской по публичному HTTPS.

## Личный кабинет и адреса

Регистрация ищет адрес в локальном справочнике. При пустом результате она показывает контакты для уточнения обслуживания. Демо регистрация принимает только вымышленные данные. Публичные страницы `/privacy` и `/consent` содержат отдельные демодокументы. При изменении текста согласия обновите `REGISTRATION_CONSENT_VERSION` на сервере и `registrationConsentVersion` на фронтенде, а также запросы синтетических клиентов, которые подтверждают эту версию. Запись о согласии сохраняется только для новых регистраций.

Откройте портал → «Регистрация», введите ФИО, email, логин и пароль от 8 символов, выберите адрес и нужные обслуживаемые услуги. Для демо найдите «Солнечная»: дома поддерживают отопление, ГВС, электроэнергию, ХВС и водоотведение. После регистрации создаётся внутренний Л/С вида 12 цифр; это номер MVP, без связи с биллингом Т+. Подключённые услуги и адрес меняются в «Личный кабинет → Адрес и услуги». После нового выбора адреса отметьте услуги заново.

«Новое обращение» предлагает только выбранные услуги профиля. Вход обязателен; история, статусы и адресные работы проверяются сервером для текущего пользователя. После выхода войдите прежним логином, чтобы увидеть историю. Пароли в открытом виде и профиль в localStorage не сохраняются. Незавершённые попытки отправки изолированы по пользователю в sessionStorage.

В диспетчерской раскройте «Добавить адрес». Подсказка DaData заполняет улицу, номер, корпус и координаты; также доступен ручной ввод. Выберите район и услуги. Попадание в полигон не требуется. При повторном сохранении нормализованного дома дубль не создаётся. Для нового города или района администратор создаёт район в Django Admin. Инциденты автоматически формируются по трём разным жителям одного дома и одной услуги за 60 минут.

В разделе «Справочник адресов и услуг» найдите дом, чтобы посмотреть подключённые услуги. В новом ремонте сначала укажите затронутые дома, затем выберите услугу из доступных по всем указанным адресам. При редактировании ремонта адреса загружаются из сохранённой записи. Для старого черновика без адресов добавьте затронутый дом перед публикацией.

При повторном изменении схемы сначала выполнить миграцию нового образа, затем обновлять web/worker/beat; совместимость миграций проверяется до отката образа. Подробный сценарий демо и изоляции браузерных сессий — ТЗ §12.

### Переход с зон на адресное обслуживание

Перед миграцией сохраните резервную копию PostgreSQL вне Git и остановите `nginx web worker beat`. Старая версия использует удаляемые столбцы и несовместима с новой схемой. После сборки обоих образов выполните миграцию и запустите новых потребителей:

```powershell
docker compose --profile app stop nginx web worker beat
docker compose --progress plain --profile app build web nginx
docker compose --profile app run --rm migrate
docker compose --profile app up -d --wait --wait-timeout 180 web worker beat nginx
python tools/smoke.py
```

Не удаляйте postgres volume и не запускайте старые образы после удаления зон. Сравните наличие исходных домов, услуг, обращений, ремонтов и связей, затем выполните браузерные сценарии. Возврат старой версии требует согласованного восстановления схемы и данных из резервной копии, одного отката frontend недостаточно. Браузерные вкладки прежней версии нужно перезагрузить.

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

CI и Jenkins также проверяют runtime-зависимости: `uv audit --frozen --no-dev` из `backend` и `npm audit --prefix frontend --omit=dev` из корня. Полный scan (`uv audit --frozen`, `npm audit --prefix frontend`) включает инструменты разработки; его результаты и применимость записываются в отчёт аудита отдельно от runtime.

Перед коммитом можно вызвать `python dm_skills/global/hooks/commit-gate.py --root .`; обычный Git hook автоматически не установлен. Отдельно проводится ревью авторизации, CSRF, токенов и секретов.

## Jenkins

Jenkinsfile рассчитан на выделенный Linux agent с label `linux-docker`, Docker Engine/Compose, Python, uv и Node в PATH. Он запускает проверки, образы с тегом коммита, локальный staging, smoke и браузерные сценарии. Сам Jenkins в проекте не развёрнут; запуск pipeline подтверждается только отдельным фактическим прогоном. Production-окружение и внешняя публикация не настроены.

## Остановка

`docker compose --profile app stop` останавливает приложения, сохраняя данные. Не удалять postgres volume для обычного перезапуска. Логи nginx маскируют публичные токены; ASGI запускается без стандартного access log, который мог бы вывести URL целиком. На маршрутах с токеном error log nginx отключён, поскольку штатный формат ошибки upstream содержит исходный URI; обезличенный access log сохраняет код и время запроса. Ошибки приложения сопоставляются по request_id. Остальные маршруты сохраняют error log. Для Admin доверенный адрес передаёт nginx; напрямую опубликованный backend не должен становиться публичной точкой входа.
